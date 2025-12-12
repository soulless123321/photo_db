import psycopg2
from config import DB_CONFIG


def get_db_connection():
    """Создает подключение к PostgreSQL"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print(f"Ошибка подключения к БД: {e}")
        return None


def init_db():
    """Инициализация базы данных"""
    conn = get_db_connection()
    if not conn:
        return False

    cur = conn.cursor()

    # Создаем таблицу фото
    cur.execute('''
                CREATE TABLE IF NOT EXISTS photos
                (
                    id
                    SERIAL
                    PRIMARY
                    KEY,
                    filename
                    VARCHAR
                (
                    300
                ) NOT NULL,
                    filepath VARCHAR
                (
                    500
                ) NOT NULL,
                    file_size BIGINT,
                    width INTEGER,
                    height INTEGER,
                    mime_type VARCHAR
                (
                    50
                ),
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    tags TEXT[],
                    UNIQUE
                (
                    filename,
                    filepath
                )
                    )
                ''')

    # Создаем таблицу тегов
    cur.execute('''
                CREATE TABLE IF NOT EXISTS tags
                (
                    id
                    SERIAL
                    PRIMARY
                    KEY,
                    name
                    VARCHAR
                (
                    100
                ) UNIQUE NOT NULL,
                    color VARCHAR
                (
                    7
                ) DEFAULT '#6c757d'
                    )
                ''')

    conn.commit()
    cur.close()
    conn.close()

    print("✅ База данных инициализирована")
    return True


def execute_query(query, params=None, fetch=False):
    """Универсальная функция выполнения запроса"""
    conn = get_db_connection()
    if not conn:
        return None

    cur = conn.cursor()
    try:
        cur.execute(query, params or ())
        if fetch:
            result = cur.fetchall()
        else:
            conn.commit()
            result = None
    except Exception as e:
        conn.rollback()
        print(f"Ошибка запроса: {e}")
        result = None
    finally:
        cur.close()
        conn.close()

    return result