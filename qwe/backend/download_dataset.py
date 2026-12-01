from datasets import load_dataset
import sqlite3
import json
import os

DB_NAME = "database.db"


def download_and_save():
    print("📥 Скачиваем датасет с HuggingFace (это может занять минуту)...")

    # Загружаем датасет
    ds = load_dataset("datahiveai/recipes-with-nutrition")

    # Обычно датасет разбит на train/test/validation. Берём train
    recipes_data = ds['train']  # или ds['test'], если нужно меньше

    print(f"✅ Загружено {len(recipes_data)} рецептов!")
    print(f"📋 Пример структуры первого рецепта:")
    print(recipes_data[0])  # Покажем, как выглядит один рецепт

    # Создаём базу данных
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Создаём таблицу (адаптируй под реальную структуру датасета!)
    cursor.execute('''
        CREATE TABLE recipes (
            id INTEGER PRIMARY KEY,
            title TEXT,
            ingredients TEXT,
            instructions TEXT,
            calories REAL,
            protein REAL,
            fat REAL,
            carbs REAL,
            tags TEXT
        )
    ''')

    # Заполняем базу
    print("\n🔄 Заполняем базу данных...")
    for i, recipe in enumerate(recipes_data):
        try:
            # ВАЖНО: здесь нужно адаптировать под реальные названия полей!
            # Посмотри вывод print(recipes_data[0]) и подставь правильные ключи
            cursor.execute('''
                INSERT INTO recipes (id, title, ingredients, instructions, 
                                     calories, protein, fat, carbs, tags)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                i,
                recipe.get('title', ''),
                json.dumps(recipe.get('ingredients', []), ensure_ascii=False),
                recipe.get('instructions', ''),
                recipe.get('calories', 0),
                recipe.get('protein', 0),
                recipe.get('fat', 0),
                recipe.get('carbs', 0),
                json.dumps(recipe.get('tags', []), ensure_ascii=False)
            ))
        except Exception as e:
            print(f"⚠️ Пропущен рецепт {i}: {e}")

    conn.commit()
    conn.close()
    print(f"\n🎉 Готово! {len(recipes_data)} рецептов сохранено в {DB_NAME}")


if __name__ == "__main__":
    download_and_save()
    # ... весь код функции ...

    conn.commit()
    conn.close()
    print(f"\n🎉 Готово! {len(recipes_data)} рецептов сохранено в {DB_NAME}")

    # 👇 ВОТ СЮДА перенести print
    print(f"\n🔍 Пример первого рецепта:")
    print(recipes_data[0])

if __name__ == "__main__":
    download_and_save()
    # ❌ ЭТУ СТРОКУ УДАЛИТЬ: print(recipes_data[0])
