import os
import json
from pathlib import Path
from datetime import datetime

# ====================== ПУТИ ======================
BASE_DIR = Path(__file__).parent
SETTINGS_FILE = BASE_DIR / 'settings.json'
UPLOAD_FOLDER = BASE_DIR / 'uploads'
LOG_FOLDER = BASE_DIR / 'logs'

# Создаем необходимые папки
for folder in [UPLOAD_FOLDER, LOG_FOLDER]:
    folder.mkdir(exist_ok=True, parents=True)


# ====================== ФУНКЦИИ НАСТРОЕК ======================

def load_settings():
    """Загружает настройки из файла (всегда свежие)"""
    default_settings = {
        'photos_folder': 'C:/Users/bakal/OneDrive/Documents/images',
        'last_updated': None,
        'theme': 'light',
        'items_per_page': 20
    }

    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                settings = json.load(f)
                # Объединяем с настройками по умолчанию
                return {**default_settings, **settings}
        except Exception as e:
            print(f"⚠️ Ошибка загрузки настроек: {e}")

    return default_settings


def save_settings(photos_folder):
    """Сохраняет настройки в файл"""
    settings = {
        'photos_folder': photos_folder,
        'last_updated': datetime.now().isoformat(),
        'theme': 'light',
        'items_per_page': 20
    }

    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
        print(f"✅ Настройки сохранены: {photos_folder}")
        return True
    except Exception as e:
        print(f"❌ Ошибка сохранения настроек: {e}")
        return False


# ====================== ДИНАМИЧЕСКИЕ ФУНКЦИИ ======================

def get_photos_folder():
    """Получает текущую папку с фото (динамически)"""
    settings = load_settings()
    folder_path = Path(settings['photos_folder'])

    # Создаем папку если её нет
    folder_path.mkdir(exist_ok=True, parents=True)

    return folder_path


def get_current_settings():
    """Получает текущие настройки (динамически)"""
    return load_settings()


# ====================== БАЗА ДАННЫХ ======================
DB_CONFIG = {
    'dbname': 'photo_db',
    'user': 'postgres',
    'password': 'root',  # ЗАМЕНИ НА СВОЙ ПАРОЛЬ!
    'host': 'localhost',
    'port': '5432'
}

# ====================== НАСТРОЙКИ ПРИЛОЖЕНИЯ ======================
SECRET_KEY = 'your-secret-key-change-this'
DEBUG = True
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB


# ====================== НАСТРОЙКИ ГАЛЕРЕИ ======================
def get_gallery_config():
    """Получает настройки галереи (динамически)"""
    settings = load_settings()
    items_per_page = settings.get('items_per_page', 20)

    return {
        'thumb_width': 400,
        'thumb_height': 300,
        'per_page': items_per_page,  # ← ИСПОЛЬЗУЕТ НАСТРОЙКУ
        'sort_by': 'date',
        'sort_order': 'desc'
    }