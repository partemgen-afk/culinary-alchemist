import sqlite3
import os

DB_NAME = "database.db"

if not os.path.exists(DB_NAME):
    print(f"❌ Файл {DB_NAME} не найден!")
else:
    print(f"✅ Файл {DB_NAME} найден.\n")
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # 1. Смотрим все таблицы
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print(f"📊 Найдено таблиц: {len(tables)}")
    for t in tables:
        print(f"  - {t[0]}")
    
    # 2. Смотрим структуру и данные первой попавшейся таблицы
    if tables:
        table_name = tables[0][0]
        print(f"\n🔍 Структура таблицы '{table_name}':")
        cursor.execute(f"PRAGMA table_info({table_name})")
        for col in cursor.fetchall():
            print(f"  • Колонка: {col[1]} (Тип: {col[2]})")
            
        print(f"\n📝 Первые 2 записи из '{table_name}':")
        cursor.execute(f"SELECT * FROM {table_name} LIMIT 2")
        rows = cursor.fetchall()
        if not rows:
            print("  ⚠️ Таблица АБСОЛЮТНО ПУСТАЯ!")
        else:
            for i, row in enumerate(rows, 1):
                print(f"  Запись {i}: {row}")
                
    conn.close()