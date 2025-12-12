import os
from PIL import Image
from pathlib import Path
from datetime import datetime
from database import execute_query, get_db_connection
from config import ALLOWED_EXTENSIONS, get_photos_folder


def is_image_file(filename):
    """Проверяет, является ли файл изображением"""
    if '.' not in filename:
        return False

    ext = filename.rsplit('.', 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def get_image_info(filepath):
    """Получает информацию об изображении"""
    try:
        with Image.open(filepath) as img:
            width, height = img.size
            mime_type = Image.MIME.get(img.format, '')
            return width, height, mime_type
    except Exception as e:
        print(f"⚠️  Не удалось получить информацию о {filepath.name}: {e}")
        return None, None, None


def scan_photos():
    """Сканирует папку с фотографиями и добавляет новые"""
    # Получаем текущую папку динамически
    PHOTOS_FOLDER = get_photos_folder()

    if not PHOTOS_FOLDER.exists():
        print(f"❌ Папка не найдена: {PHOTOS_FOLDER}")
        return 0

    conn = get_db_connection()
    if not conn:
        return 0

    cur = conn.cursor()

    # 1. Получаем ВСЕ уже добавленные файлы (только имена)
    cur.execute('SELECT filename FROM photos')
    existing_files = {row[0] for row in cur.fetchall()}  # Множество имен файлов

    added_count = 0
    skipped_count = 0
    error_count = 0

    # 2. Сканируем папку
    print(f"🔍 Сканирую папку: {PHOTOS_FOLDER}")

    for filepath in PHOTOS_FOLDER.glob('*'):
        if not filepath.is_file():
            continue

        filename = filepath.name

        # Проверяем расширение
        if not is_image_file(filename):
            continue

        # 3. Проверяем по ИМЕНИ файла (без пути)
        if filename in existing_files:
            skipped_count += 1
            if skipped_count <= 5:  # Показываем только первые 5 пропущенных
                print(f"   ⏭ Пропущено (уже в БД): {filename}")
            continue

        # 4. Получаем информацию о файле
        try:
            file_size = filepath.stat().st_size
        except Exception as e:
            print(f"❌ Ошибка чтения размера {filename}: {e}")
            file_size = 0

        width, height, mime_type = get_image_info(filepath)

        # 5. Добавляем в БД
        query = '''
                INSERT INTO photos
                    (filename, filepath, file_size, width, height, mime_type)
                VALUES (%s, %s, %s, %s, %s, %s) \
                '''
        params = (
            filename,  # Только имя файла
            str(filepath),  # Полный путь
            file_size,
            width if width else 0,
            height if height else 0,
            mime_type if mime_type else ''
        )

        try:
            cur.execute(query, params)
            added_count += 1
            print(f"   📁 Добавлено: {filename}")

            # Обновляем список существующих файлов
            existing_files.add(filename)

        except Exception as e:
            error_count += 1
            print(f"❌ Ошибка добавления {filename}: {e}")

    conn.commit()
    cur.close()
    conn.close()

    # 6. Вывод итогов
    print(f"\n{'=' * 50}")
    print(f"✅ СКАНИРОВАНИЕ ЗАВЕРШЕНО")
    print(f"{'=' * 50}")
    print(f"📁 Папка: {PHOTOS_FOLDER}")
    print(f"📊 Всего файлов в папке: {sum(1 for _ in PHOTOS_FOLDER.glob('*') if _.is_file())}")

    image_count = sum(1 for f in PHOTOS_FOLDER.glob('*') if f.is_file() and is_image_file(f.name))
    print(f"🖼️  Изображений найдено: {image_count}")
    print(f"📤 Добавлено новых: {added_count}")
    print(f"⏭ Пропущено (уже есть): {skipped_count}")

    if error_count > 0:
        print(f"❌ Ошибок: {error_count}")

    total_in_db = len(existing_files)
    print(f"💾 Всего уникальных в БД: {total_in_db}")
    print(f"{'=' * 50}\n")

    return added_count


def get_photo_stats():
    """Получает статистику по фотографиям"""
    query = '''
            SELECT COUNT(*)                    as total, \
                   COALESCE(SUM(file_size), 0) as total_size, \
                   MIN(created_date)           as oldest, \
                   MAX(created_date)           as newest, \
                   COUNT(DISTINCT filename)    as unique_files
            FROM photos \
            '''
    result = execute_query(query, fetch=True)

    if result and result[0]:
        total, total_size, oldest, newest, unique_files = result[0]

        # Проверяем на дубликаты
        duplicate_count = total - unique_files if total > unique_files else 0

        stats = {
            'total': total,
            'unique_files': unique_files,
            'duplicate_count': duplicate_count,
            'total_size_mb': round(total_size / (1024 * 1024), 2) if total_size else 0,
            'oldest': oldest,
            'newest': newest
        }

        if duplicate_count > 0:
            print(f"⚠️  ВНИМАНИЕ: Найдено {duplicate_count} дубликатов в БД!")
            print(f"   Для очистки выполните в pgAdmin:")
            print(f"   DELETE FROM photos WHERE id NOT IN (")
            print(f"       SELECT MIN(id) FROM photos GROUP BY filename")
            print(f"   )")

        return stats

    return {
        'total': 0,
        'unique_files': 0,
        'duplicate_count': 0,
        'total_size_mb': 0,
        'oldest': None,
        'newest': None
    }


def cleanup_duplicates():
    """Очищает дубликаты из базы данных"""
    print("🧹 Очистка дубликатов из базы данных...")

    # 1. Находим дубликаты
    find_duplicates_query = '''
                            SELECT filename, COUNT(*) as count
                            FROM photos
                            GROUP BY filename
                            HAVING COUNT (*) > 1
                            ORDER BY count DESC \
                            '''

    duplicates = execute_query(find_duplicates_query, fetch=True)

    if not duplicates:
        print("✅ Дубликатов не найдено")
        return 0

    print(f"🔍 Найдено {len(duplicates)} файлов с дубликатами:")
    for filename, count in duplicates:
        print(f"   {filename}: {count - 1} дубликат(ов)")

    # 2. Удаляем дубликаты
    cleanup_query = '''
                    DELETE \
                    FROM photos
                    WHERE id NOT IN (SELECT MIN(id) \
                                     FROM photos \
                                     GROUP BY filename) \
                    '''

    result = execute_query(cleanup_query)

    if result is not None:
        # Получаем количество удаленных записей
        check_query = "SELECT COUNT(*) FROM photos"
        new_count = execute_query(check_query, fetch=True)

        if new_count:
            deleted_count = duplicates[0][1] - new_count[0][0]  # Примерное количество
            print(f"✅ Удалено примерно {deleted_count} дубликатов")
            print(f"📊 Осталось {new_count[0][0]} уникальных записей")
            return deleted_count

    return 0


def check_database_state():
    """Проверяет состояние базы данных"""
    print(f"\n{'=' * 50}")
    print(f"🔍 ПРОВЕРКА СОСТОЯНИЯ БАЗЫ ДАННЫХ")
    print(f"{'=' * 50}")

    # Проверяем таблицу
    check_table_query = """
                        SELECT EXISTS (SELECT \
                                       FROM information_schema.tables \
                                       WHERE table_name = 'photos') \
                        """

    table_exists = execute_query(check_table_query, fetch=True)

    if table_exists and table_exists[0][0]:
        print("✅ Таблица 'photos' существует")

        # Получаем структуру таблицы
        structure_query = """
                          SELECT column_name, data_type, is_nullable
                          FROM information_schema.columns
                          WHERE table_name = 'photos'
                          ORDER BY ordinal_position \
                          """

        columns = execute_query(structure_query, fetch=True)

        print("📋 Структура таблицы:")
        for col_name, data_type, nullable in columns:
            print(f"   - {col_name}: {data_type} {'(NULL)' if nullable == 'YES' else '(NOT NULL)'}")

        # Получаем статистику
        stats = get_photo_stats()
        print(f"\n📊 Статистика:")
        print(f"   Всего записей: {stats['total']}")
        print(f"   Уникальных файлов: {stats['unique_files']}")
        if stats['duplicate_count'] > 0:
            print(f"   ⚠️  Дубликатов: {stats['duplicate_count']}")
        print(f"   Общий размер: {stats['total_size_mb']} MB")

    else:
        print("❌ Таблица 'photos' не существует!")
        print("   Запустите приложение для создания таблицы")

    print(f"{'=' * 50}\n")


def get_folder_stats(folder_path=None):
    """Получает статистику по папке"""
    if folder_path is None:
        folder_path = get_photos_folder()

    if not folder_path.exists():
        return {
            'exists': False,
            'path': str(folder_path),
            'file_count': 0,
            'image_count': 0
        }

    try:
        all_files = [f for f in folder_path.glob('*') if f.is_file()]
        image_files = [f for f in all_files if is_image_file(f.name)]

        return {
            'exists': True,
            'is_directory': True,
            'path': str(folder_path),
            'file_count': len(all_files),
            'image_count': len(image_files)
        }
    except Exception as e:
        return {
            'exists': False,
            'error': str(e),
            'path': str(folder_path),
            'file_count': 0,
            'image_count': 0
        }


def rescan_with_new_folder(new_folder_path):
    """Сканирует новую папку и обновляет БД"""
    from config import save_settings

    if not new_folder_path.exists():
        return {'success': False, 'error': 'Папка не существует'}

    if not new_folder_path.is_dir():
        return {'success': False, 'error': 'Это не папка'}

    # Сохраняем новый путь в настройках
    if save_settings(str(new_folder_path)):
        # Сканируем новую папку
        added = scan_photos()

        return {
            'success': True,
            'added': added,
            'new_path': str(new_folder_path),
            'message': f'Добавлено {added} новых фото из папки {new_folder_path.name}'
        }

    return {'success': False, 'error': 'Ошибка сохранения настроек'}