import json
import sqlite3
import os

# 1. Настройка путей
DB_NAME = "database.db"
JSON_FILE = "recipes.json"


def setup_database():
    # Удаляем старую базу, если она есть (для чистоты эксперимента)
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
        print("🗑️ Старая база данных удалена.")

    # 2. Подключение к новой базе SQLite
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # 3. Создание таблицы рецептов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            ingredients TEXT,
            steps TEXT,
            calories INTEGER,
            protein REAL,
            fat REAL,
            carbs REAL,
            time_minutes INTEGER,
            tags TEXT
        )
    ''')
    print("✅ Таблица 'recipes' создана.")

    # 4. Чтение JSON и заполнение базы
    if not os.path.exists(JSON_FILE):
        print(f"❌ Ошибка: Файл {JSON_FILE} не найден!")
        return

    with open(JSON_FILE, 'r', encoding='utf-8') as f:
        recipes = json.load(f)

    for recipe in recipes:
        # Преобразуем списки в строки JSON для хранения в SQLite
        ingredients_json = json.dumps(
            recipe['ingredients'], ensure_ascii=False)
        steps_json = json.dumps(recipe['steps'], ensure_ascii=False)
        tags_json = json.dumps(recipe['tags'], ensure_ascii=False)

        cursor.execute('''
            INSERT INTO recipes (id, title, description, ingredients, steps, 
                                 calories, protein, fat, carbs, time_minutes, tags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            recipe['id'], recipe['title'], recipe['description'],
            ingredients_json, steps_json,
            recipe['nutrition']['calories'], recipe['nutrition']['protein'],
            recipe['nutrition']['fat'], recipe['nutrition']['carbs'],
            recipe['time_minutes'], tags_json
        ))

    conn.commit()
    conn.close()
    print(f"🎉 Успешно! {len(recipes)} рецептов загружено в {DB_NAME}")

    # 5. Тестовый запрос для проверки
    print("\n🔍 Тестовый запрос (рецепты до 300 ккал):")
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT title, calories FROM recipes WHERE calories <= 300")
    for row in cursor.fetchall():
        print(f"  - {row[0]} ({row[1]} ккал)")
    conn.close()


if __name__ == "__main__":
    setup_database()
