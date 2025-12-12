from flask import Flask, render_template, send_from_directory, jsonify, request, redirect, url_for
from config import get_photos_folder, get_current_settings, save_settings, DEBUG, SECRET_KEY
from config import DB_CONFIG, ALLOWED_EXTENSIONS, get_gallery_config
from database import init_db, execute_query
from photo_scanner import scan_photos, get_photo_stats, cleanup_duplicates
import os
from datetime import datetime
from pathlib import Path

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['DEBUG'] = DEBUG


# ====================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ======================

def get_dynamic_photos_folder():
    """Получает текущую папку с фото (для использования в маршрутах)"""
    return get_photos_folder()


def rescan_current_folder():
    """Пересканирует текущую папку"""
    current_folder = get_photos_folder()
    print(f"🔍 Пересканирование папки: {current_folder}")
    return scan_photos()


# ====================== РОУТЫ ======================

@app.route('/')
@app.route('/page/<int:page>')
def index(page=1):
    """Главная страница с пагинацией"""
    # Получаем настройки
    settings = get_current_settings()
    items_per_page = settings.get('items_per_page', 20)

    # Защита от некорректных значений
    if page < 1:
        page = 1
    if items_per_page < 1:
        items_per_page = 20

    # Вычисляем offset для пагинации
    offset = (page - 1) * items_per_page

    # Получаем текущую папку
    photos_folder = get_photos_folder()

    # Получаем ОБЩЕЕ количество фотографий
    count_query = 'SELECT COUNT(*) FROM photos'
    count_result = execute_query(count_query, fetch=True)
    total_photos = count_result[0][0] if count_result else 0

    # Вычисляем общее количество страниц
    total_pages = max(1, (total_photos + items_per_page - 1) // items_per_page)

    # Корректируем номер страницы, если он превышает общее количество
    if page > total_pages:
        page = total_pages
        offset = (page - 1) * items_per_page

    # Получаем фотографии для текущей страницы
    query = '''
            SELECT id, filename, filepath, file_size, width, height, created_date
            FROM photos
            ORDER BY created_date DESC
                LIMIT %s \
            OFFSET %s \
            '''
    photos_data = execute_query(query, (items_per_page, offset), fetch=True) or []

    # Форматируем данные
    photos = []
    for row in photos_data:
        photos.append({
            'id': row[0],
            'filename': row[1],
            'path': row[2],
            'size_kb': round(row[3] / 1024, 1) if row[3] else 0,
            'width': row[4],
            'height': row[5],
            'date': row[6].strftime('%d.%m.%Y %H:%M') if row[6] else 'Неизвестно'
        })

    # Статистика
    stats = get_photo_stats()

    # Рассчитываем диапазон отображаемых фото
    start_item = offset + 1 if total_photos > 0 else 0
    end_item = min(offset + items_per_page, total_photos)

    return render_template(
        'index.html',
        photos=photos,
        stats=stats,
        photos_folder=str(photos_folder),
        now=datetime.now(),
        settings=settings,
        # Пагинация
        current_page=page,
        total_pages=total_pages,
        total_photos=total_photos,
        items_per_page=items_per_page,
        start_item=start_item,
        end_item=end_item,
        has_prev=page > 1,
        has_next=page < total_pages,
        page_numbers=get_page_numbers(page, total_pages)
    )


def get_page_numbers(current_page, total_pages, max_visible=7):
    """Генерирует список отображаемых номеров страниц"""
    if total_pages <= max_visible:
        return list(range(1, total_pages + 1))

    pages = []
    half = max_visible // 2

    # Всегда показываем первую страницу
    pages.append(1)

    # Рассчитываем диапазон вокруг текущей страницы
    start = max(2, current_page - half + 1)
    end = min(total_pages - 1, current_page + half - 1)

    # Корректируем, если выходим за границы
    if start > 2:
        pages.append(None)  # Многоточие

    # Добавляем средние страницы
    for i in range(start, end + 1):
        pages.append(i)

    # Добавляем многоточие перед последней, если нужно
    if end < total_pages - 1:
        pages.append(None)

    # Всегда показываем последнюю страницу
    if total_pages > 1:
        pages.append(total_pages)

    return pages


@app.route('/photo/<filename>')
def get_photo(filename):
    """Отдает фотографию из ТЕКУЩЕЙ папки"""
    photos_folder = get_photos_folder()
    return send_from_directory(str(photos_folder), filename)


@app.route('/api/stats')
def api_stats():
    """API для получения статистики"""
    stats = get_photo_stats()

    return jsonify({
        'total': stats.get('total', 0),
        'total_size_mb': stats.get('total_size_mb', 0),
        'oldest': stats.get('oldest').isoformat() if stats.get('oldest') else None,
        'newest': stats.get('newest').isoformat() if stats.get('newest') else None,
        'unique_files': stats.get('unique_files', 0),
        'duplicate_count': stats.get('duplicate_count', 0),
        'current_folder': str(get_photos_folder())
    })


@app.route('/api/photos/<int:photo_id>', methods=['DELETE'])
def delete_photo_api(photo_id):
    """API для удаления фотографии"""
    import os

    try:
        # 1. Получаем информацию о файле из БД
        query = "SELECT filename, filepath FROM photos WHERE id = %s"
        result = execute_query(query, (photo_id,), fetch=True)

        if not result or not result[0]:
            return jsonify({'error': 'Фото не найдено в базе данных'}), 404

        filename, filepath = result[0]

        # 2. Удаляем файл с диска (если существует)
        deleted_from_disk = False

        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                deleted_from_disk = True
                print(f"✅ Файл удалён с диска: {filename}")
            except Exception as e:
                print(f"⚠️ Не удалось удалить файл {filename}: {e}")
                return jsonify({
                    'success': False,
                    'error': f'Ошибка удаления файла: {str(e)}'
                }), 500
        else:
            print(f"⚠️ Файл не найден на диске: {filepath}")

        # 3. Удаляем запись из БД
        delete_query = "DELETE FROM photos WHERE id = %s"
        try:
            execute_query(delete_query, (photo_id,))
            print(f"✅ Запись удалена из БД: {filename} (ID: {photo_id})")
        except Exception as e:
            print(f"❌ Ошибка удаления из БД: {e}")
            return jsonify({
                'success': False,
                'error': 'Ошибка удаления из базы данных'
            }), 500

        # 4. Формируем ответ
        message = f'Фотография "{filename}" удалена'
        if deleted_from_disk:
            message += ' (файл удалён с диска)'
        else:
            message += ' (файл не найден на диске)'

        return jsonify({
            'success': True,
            'message': message,
            'photo_id': photo_id,
            'filename': filename
        })

    except Exception as e:
        print(f"❌ Критическая ошибка при удалении фото: {e}")
        return jsonify({
            'success': False,
            'error': f'Внутренняя ошибка сервера: {str(e)}'
        }), 500


@app.route('/settings', methods=['GET', 'POST'])
def settings_page():
    """Страница настроек"""
    message = None
    error = None

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'change_folder':
            new_path = request.form.get('folder_path', '').strip()

            if new_path:
                # Проверяем существование папки
                if os.path.exists(new_path) and os.path.isdir(new_path):
                    if save_settings(new_path):
                        message = f'Папка изменена на: {new_path}'
                        # Сканируем новую папку
                        added = scan_photos()
                        if added > 0:
                            message += f' | Добавлено {added} новых фото'
                        else:
                            message += ' | Новых фото не найдено'
                    else:
                        error = 'Ошибка сохранения настроек'
                else:
                    error = 'Папка не существует или это не папка'
            else:
                error = 'Введите путь к папке'

        elif action == 'rescan_current':
            added = rescan_current_folder()
            message = f'Пересканировано. Добавлено: {added} новых фото'

        elif action == 'cleanup_duplicates':
            cleaned = cleanup_duplicates()
            message = f'Очищено {cleaned} дубликатов'

    # Загружаем текущие настройки динамически
    settings = get_current_settings()
    current_path = settings['photos_folder']

    # Информация о текущей папке
    folder_info = {
        'path': current_path,
        'exists': os.path.exists(current_path),
        'is_dir': os.path.isdir(current_path) if os.path.exists(current_path) else False,
        'file_count': len([f for f in os.listdir(current_path) if os.path.isfile(os.path.join(current_path, f))])
        if os.path.exists(current_path) and os.path.isdir(current_path) else 0
    }

    # Статистика
    stats = get_photo_stats()

    return render_template(
        'settings.html',
        message=message,
        error=error,
        folder_info=folder_info,
        stats=stats,
        settings=settings,
        now=datetime.now()
    )


@app.route('/api/check_folder', methods=['POST'])
def check_folder():
    """API для проверки существования папки"""
    data = request.get_json()
    folder_path = data.get('path', '').strip()

    if not folder_path:
        return jsonify({'exists': False, 'error': 'Путь не указан'})

    exists = os.path.exists(folder_path)
    is_directory = os.path.isdir(folder_path) if exists else False

    if exists and is_directory:
        try:
            file_count = len([f for f in os.listdir(folder_path)
                              if os.path.isfile(os.path.join(folder_path, f))])
            image_count = len([f for f in os.listdir(folder_path)
                               if os.path.isfile(os.path.join(folder_path, f)) and
                               f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp'))])
        except:
            file_count = 0
            image_count = 0

        return jsonify({
            'exists': True,
            'is_directory': True,
            'path': folder_path,
            'file_count': file_count,
            'image_count': image_count,
            'message': f'Папка найдена. Файлов: {file_count}, Изображений: {image_count}'
        })

    return jsonify({
        'exists': exists,
        'is_directory': is_directory,
        'path': folder_path,
        'error': 'Папка не найдена' if not exists else 'Это не папка'
    })


@app.route('/api/change_folder', methods=['POST'])
def change_folder_api():
    """API для изменения папки с фото (с очисткой старых записей)"""
    data = request.get_json()
    new_path = data.get('path', '').strip()

    if not new_path:
        return jsonify({'success': False, 'error': 'Путь не указан'})

    if not os.path.exists(new_path):
        return jsonify({'success': False, 'error': 'Папка не существует'})

    if not os.path.isdir(new_path):
        return jsonify({'success': False, 'error': 'Это не папка'})

    # 1. Сохраняем настройки
    if not save_settings(new_path):
        return jsonify({'success': False, 'error': 'Ошибка сохранения настроек'})

    # 2. Очищаем базу данных от старых записей
    try:
        print(f"🧹 Очищаю БД перед сканированием новой папки...")
        cleanup_query = "DELETE FROM photos"
        execute_query(cleanup_query)
        print(f"✅ База данных очищена")
    except Exception as e:
        print(f"❌ Ошибка очистки БД: {e}")
        return jsonify({'success': False, 'error': f'Ошибка очистки БД: {str(e)}'})

    # 3. Сканируем новую папку
    added = scan_photos()

    return jsonify({
        'success': True,
        'message': f'Папка изменена. Очищена старая БД. Добавлено {added} новых фото.',
        'new_path': new_path,
        'added_count': added,
        'current_folder': str(get_photos_folder()),
        'redirect': '/'
    })


@app.route('/rescan')
def rescan():
    """Обновление списка фото с перенаправлением"""
    added = rescan_current_folder()
    # Перенаправляем обратно на главную страницу
    return redirect(url_for('index'))


# ====================== ЗАПУСК ======================

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 ЗАПУСК ФОТО-ГАЛЕРЕИ")

    # Инициализация
    init_db()

    # Проверяем текущую папку
    current_folder = get_photos_folder()
    print(f"📁 Текущая папка с фотографиями: {current_folder}")
    print("=" * 50)

    # Проверка и очистка дубликатов
    cleanup_duplicates()

    # Сканирование фотографий
    if current_folder.exists():
        print("🔍 Сканирую папку с фотографиями...")
        scan_photos()
    else:
        print(f"⚠️ Папка не найдена: {current_folder}")
        print("   Перейдите в настройки и укажите правильный путь")

    # Запуск сервера
    print("\n" + "=" * 50)
    print("🌐 ВЕБ-ИНТЕРФЕЙС ДОСТУПЕН ПО АДРЕСАМ:")
    print(f"   📊 Главная страница: http://localhost:5000")
    print(f"   ⚙️ Настройки: http://localhost:5000/settings")
    print(f"   🔄 Обновить список: http://localhost:5000/rescan")
    print("=" * 50 + "\n")

    app.run(host='0.0.0.0', port=5000, debug=DEBUG)