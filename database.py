import sqlite3
from datetime import datetime

def init_db():
    """Создаёт базу данных"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    # Таблица чатов
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS chats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER UNIQUE,
        title TEXT,
        added_date TIMESTAMP
    )
    ''')
    
    # Таблица NFT
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS nft_gifts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        sender_id INTEGER,
        sender_name TEXT,
        nft_url TEXT UNIQUE,
        added_date TIMESTAMP
    )
    ''')
    
    # Таблица владельцев NFT
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS nft_owners (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        nft_url TEXT,
        owner_name TEXT,
        owner_id TEXT,
        added_date TIMESTAMP
    )
    ''')
    
    # Таблица участников чата
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS chat_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        user_id INTEGER,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        updated_date TIMESTAMP,
        UNIQUE(chat_id, user_id)
    )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ База данных создана")

def add_nft(chat_id, sender_id, sender_name, nft_url):
    """Добавляет NFT в базу"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT OR IGNORE INTO nft_gifts 
        (chat_id, sender_id, sender_name, nft_url, added_date)
        VALUES (?, ?, ?, ?, ?)
        ''', (chat_id, sender_id, sender_name, nft_url, datetime.now()))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Ошибка при добавлении NFT: {e}")
        return False

def get_stats(chat_id=None):
    """Получает статистику"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    if chat_id:
        # Статистика для конкретного чата
        cursor.execute("SELECT COUNT(*) FROM nft_gifts WHERE chat_id = ?", (chat_id,))
    else:
        # Общая статистика
        cursor.execute("SELECT COUNT(*) FROM nft_gifts")
    
    count = cursor.fetchone()[0]
    
    # Уникальные отправители
    cursor.execute("SELECT COUNT(DISTINCT sender_id) FROM nft_gifts")
    unique_senders = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        'total_nft': count,
        'unique_senders': unique_senders
    }

def get_nft_list(chat_id):
    """Получает список NFT для чата"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT sender_name, nft_url, added_date 
    FROM nft_gifts 
    WHERE chat_id = ? 
    ORDER BY added_date DESC
    ''', (chat_id,))
    
    nfts = cursor.fetchall()
    conn.close()
    
    return nfts

def find_nft_by_url(nft_url, chat_id):
    """Ищет NFT по ссылке в конкретном чате"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT sender_name, sender_id, added_date 
    FROM nft_gifts 
    WHERE nft_url = ? AND chat_id = ?
    ''', (nft_url, chat_id))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            'sender_name': result[0],
            'sender_id': result[1],
            'added_date': result[2]
        }
    return None

def add_nft_owner(chat_id, nft_url, owner_info):
    """Сохраняет владельца NFT"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT OR IGNORE INTO nft_owners 
        (chat_id, nft_url, owner_name, owner_id, added_date)
        VALUES (?, ?, ?, ?, ?)
        ''', (chat_id, nft_url, 
              owner_info.get('name', 'Unknown'),
              owner_info.get('id', ''),
              datetime.now()))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Ошибка при сохранении владельца: {e}")
        return False

def get_nft_owners(chat_id, nft_url=None):
    """Получает владельцев NFT"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    if nft_url:
        cursor.execute('''
        SELECT owner_name, owner_id 
        FROM nft_owners 
        WHERE chat_id = ? AND nft_url = ?
        ''', (chat_id, nft_url))
    else:
        cursor.execute('''
        SELECT DISTINCT owner_name, owner_id 
        FROM nft_owners 
        WHERE chat_id = ?
        ''', (chat_id,))
    
    owners = cursor.fetchall()
    conn.close()
    
    return [{'name': name, 'id': id_} for name, id_ in owners]

def get_chat_members_from_db(chat_id):
    """Получает список участников чата"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    # Создаём таблицу если её нет
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS chat_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        user_id INTEGER,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        updated_date TIMESTAMP,
        UNIQUE(chat_id, user_id)
    )
    ''')
    cursor.execute('''
    SELECT user_id, username, first_name, last_name 
    FROM chat_members 
    WHERE chat_id = ?
    ''', (chat_id,))
    
    members = cursor.fetchall()
    conn.close()
    
    return [{
        'user_id': m[0],
        'username': m[1],
        'first_name': m[2],
        'last_name': m[3]
    } for m in members]

def save_chat_member(chat_id, user_id, username, first_name, last_name):
    """Сохраняет участника чата"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT OR REPLACE INTO chat_members 
        (chat_id, user_id, username, first_name, last_name, updated_date)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (chat_id, user_id, username, first_name, last_name, datetime.now()))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Ошибка при сохранении участника: {e}")
        return False

def get_owner_type(owner_name):
    """Определяет тип владельца"""
    if not owner_name:
        return "unknown"
    
    import re  # Импорт внутри функции
    
    # TON адрес
    if (owner_name.startswith(('EQB', 'UQC', 'EQD', '0:')) or 
        len(owner_name) >= 48 and re.match(r'^[A-Za-z0-9+/_-]+$', owner_name)):
        return "ton_address"
    
    # Telegram username
    elif owner_name.startswith('@'):
        return "telegram_username"
    
    # Возможно имя пользователя
    elif re.match(r'^[A-Za-zА-Яа-я0-9_ ]{3,50}$', owner_name):
        return "username"
    
    return "unknown"
def add_nft_owner(chat_id, nft_url, owner_info):
    """Сохраняет владельца NFT"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        # Создаём таблицу владельцев если нет
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS nft_owners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            nft_url TEXT,
            owner_name TEXT,
            owner_id TEXT,
            owner_type TEXT,  # <- добавили колонку типа
            added_date TIMESTAMP
        )
        ''')
        
        # Определяем тип владельца
        owner_name = owner_info.get('name', 'Unknown')
        owner_type = get_owner_type(owner_name)
        
        cursor.execute('''
        INSERT OR IGNORE INTO nft_owners 
        (chat_id, nft_url, owner_name, owner_id, owner_type, added_date)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (chat_id, nft_url, 
              owner_name,
              owner_info.get('id', ''),
              owner_type,  # <- добавляем тип
              datetime.now()))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Ошибка при сохранении владельца: {e}")
        return False
# Обнови остальные функции для работы с типами

def get_nft_owners(chat_id, nft_url=None):
    """Получает владельцев NFT (С ИСПРАВЛЕНИЕМ!)"""
    print(f"🔧 get_nft_owners ВЫЗЫВАЕТСЯ для chat_id: {chat_id}")
    
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    # 1. Проверяем таблицу
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nft_owners'")
    table_exists = cursor.fetchone()
    print(f"   • Таблица nft_owners существует: {'✅ Да' if table_exists else '❌ Нет'}")
    
    if not table_exists:
        conn.close()
        print(f"   • Возвращаю пустой список (таблицы нет)")
        return []
    
    # 2. Проверяем данные в таблице
    cursor.execute("SELECT COUNT(*) FROM nft_owners")
    total_records = cursor.fetchone()[0]
    print(f"   • Всего записей в таблице: {total_records}")
    
    cursor.execute("SELECT COUNT(*) FROM nft_owners WHERE chat_id = ?", (chat_id,))
    records_for_chat = cursor.fetchone()[0]
    print(f"   • Записей для chat_id {chat_id}: {records_for_chat}")
    
    # 3. Получаем данные
    try:
        if nft_url:
            cursor.execute('''
            SELECT owner_name, owner_id, owner_type 
            FROM nft_owners 
            WHERE chat_id = ? AND nft_url = ?
            ''', (chat_id, nft_url))
        else:
            cursor.execute('''
            SELECT owner_name, owner_id, owner_type 
            FROM nft_owners 
            WHERE chat_id = ?
            ''', (chat_id,))
        
        owners = cursor.fetchall()
        print(f"   • Получено строк из БД: {len(owners)}")
        
        result = []
        for name, id_, type_ in owners:
            result.append({'name': name, 'id': id_, 'type': type_})
            print(f"   • Найден: {name} (ID: {id_}, тип: {type_})")
        
        conn.close()
        print(f"   • Возвращаю {len(result)} записей")
        return result
        
    except Exception as e:
        print(f"   • ❌ Ошибка выполнения запроса: {e}")
        conn.close()
        return []
    
    finally:
        conn.close()
        
def get_owner_stats(chat_id):
    """Статистика по типам владельцев"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT owner_type, COUNT(*) 
    FROM nft_owners 
    WHERE chat_id = ?
    GROUP BY owner_type
    ''', (chat_id,))
    
    stats = cursor.fetchall()
    conn.close()
    
    return dict(stats)


def fix_database():
    """Исправляет структуру базы данных"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    # 1. Добавляем колонку owner_type если её нет
    try:
        cursor.execute('ALTER TABLE nft_owners ADD COLUMN owner_type TEXT')
        print("✅ Добавлена колонка owner_type")
    except sqlite3.OperationalError:
        pass  # Колонка уже есть
    
    # 2. Пересоздаём таблицу с правильной структурой (если нужно)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS nft_owners_new (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        nft_url TEXT UNIQUE,
        owner_name TEXT,
        owner_id TEXT,
        owner_type TEXT,
        added_date TIMESTAMP
    )
    ''')
    
    # Пробуем перенести данные из старой таблицы
    try:
        cursor.execute('''
        INSERT OR IGNORE INTO nft_owners_new 
        (chat_id, nft_url, owner_name, owner_id, added_date)
        SELECT chat_id, nft_url, owner_name, owner_id, added_date 
        FROM nft_owners
        ''')
        
        cursor.execute('DROP TABLE nft_owners')
        cursor.execute('ALTER TABLE nft_owners_new RENAME TO nft_owners')
        print("✅ Таблица пересоздана с правильной структурой")
    except:
        pass  # Новая таблица уже есть или старая не существует
    
    conn.commit()
    conn.close()

def clean_owner_name(name):
    """Очищает имя владельца от опасных символов"""
    if not name:
        return "Unknown"
    
    # Заменяем проблемные символы
    name = str(name)
    name = name.replace('#', '№')  # заменяем #
    name = name.replace(';', ',')  # заменяем точку с запятой
    name = name.replace('"', "'")  # заменяем двойные кавычки
    name = name.replace("'", "`")  # заменяем одинарные кавычки
    
    # Обрезаем слишком длинные имена
    if len(name) > 100:
        name = name[:100] + "..."
    
    return name

def add_nft_owner_safe(chat_id, nft_url, owner_info):
    """Безопасное сохранение владельца (обрабатывает спецсимволы)"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        owner_name = owner_info.get('name', 'Unknown')
        # Очищаем имя перед сохранением
        owner_name = clean_owner_name(owner_name)
        
        # Определяем тип
        owner_type = get_owner_type(owner_name)
        
        # Используем параметризованный запрос для безопасности
        cursor.execute('''
        INSERT OR IGNORE INTO nft_owners 
        (chat_id, nft_url, owner_name, owner_id, owner_type, added_date)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (chat_id, nft_url, 
              owner_name,
              str(owner_info.get('id', '')),
              owner_type,
              datetime.now()))
        
        conn.commit()
        conn.close()
        print(f"✅ Сохранён: {owner_name[:20]}... ({owner_type})")
        return True
    except Exception as e:
        print(f"❌ Ошибка сохранения: {e}")
        return False

# Обнови init_db чтобы вызывать fix_database
def init_db():
    """Создаёт базу данных"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    # Таблица владельцев NFT
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS nft_owners (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        nft_url TEXT UNIQUE,
        owner_name TEXT,
        owner_id TEXT,
        owner_type TEXT,
        added_date TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ База данных создана")
    
    # Исправляем структуру если нужно
    fix_database()

def clear_nft_owners(chat_id):
    """Очищает владельцев NFT для конкретного чата"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM nft_owners WHERE chat_id = ?', (chat_id,))
        
        conn.commit()
        conn.close()
        print(f"✅ Очищены владельцы NFT для чата {chat_id}")
        return True
    except Exception as e:
        print(f"❌ Ошибка при очистке владельцев: {e}")
        return False

def clear_old_chat_members(chat_id):
    """Очищает ВСЕХ участников чата перед обновлением"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        cursor.execute('DELETE FROM chat_members WHERE chat_id = ?', (chat_id,))
        conn.commit()
        deleted_count = cursor.rowcount
        conn.close()
        print(f"🧹 Очищено {deleted_count} старых участников чата {chat_id}")
        return deleted_count
    except Exception as e:
        print(f"Ошибка при очистке участников чата: {e}")
        return 0

def clear_nft_by_collection(chat_id, collection_name):
    """Очищает NFT только указанной коллекции для чата"""
    try:
        conn = sqlite3.connect('nft_bot.db')
        cursor = conn.cursor()
        
        # Удаляем только NFT указанной коллекции
        cursor.execute('''
            DELETE FROM nft_owners 
            WHERE chat_id = ? 
            AND nft_url LIKE ?
        ''', (chat_id, f'%{collection_name}%'))
        
        conn.commit()
        deleted_count = cursor.rowcount
        conn.close()
        
        return deleted_count
    except Exception as e:
        print(f"Ошибка при очистке коллекции {collection_name}: {e}")
        return 0
# Автоматически создаём базу при импорте
def init_db():
    """Создаёт базу данных"""
    conn = sqlite3.connect('nft_bot.db')
    cursor = conn.cursor()
    
    # Таблица владельцев NFT
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS nft_owners (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        nft_url TEXT UNIQUE,
        owner_name TEXT,
        owner_id TEXT,
        owner_type TEXT,
        added_date TIMESTAMP
    )
    ''')
    
    # ▼▼▼ ДОБАВЬ ЭТУ ТАБЛИЦУ ▼▼▼
    # Таблица участников чата
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS chat_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        user_id INTEGER,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        updated_date TIMESTAMP,
        UNIQUE(chat_id, user_id)
    )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ База данных создана")

init_db()