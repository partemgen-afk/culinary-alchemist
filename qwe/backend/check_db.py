import sqlite3
import os
import json

DB_NAME = "database.db"

if not os.path.exists(DB_NAME):
    print("Файл database.db не найден!")
else:
    print("Файл database.db найден!\n")
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Смотрим сколько всего рецептов
    cursor.execute("SELECT COUNT(*) FROM recipes")
    count = cursor.fetchone()[0]
    print(f"Всего рецептов в базе: {count}\n")
    
    # Берём первые 2 записи
    cursor.execute("SELECT * FROM recipes LIMIT 2")
    rows = cursor.fetchall()
    
    for i, row in enumerate(rows, 1):
        print(f"--- Запись {i} ---")
        print(f"  ID: {row[0]}")
        print(f"  Title: {row[1]}")
        print(f"  Calories: {row[4]}")
        print(f"  Protein: {row[5]}")
        print(f"  Fat: {row[6]}")
        print(f"  Carbs: {row[7]}")
        
        # Ингредиенты (колонка 2)
        try:
            ings = json.loads(row[2])
            print(f"  Ingredients: {ings[:3]}")
        except:
            print(f"  Ingredients: {row[2][:50]}")
        
        # Инструкции (колонка 3)
        try:
            instr = json.loads(row[3])
            print(f"  Instructions: {instr[:2]}")
        except:
            print(f"  Instructions: {row[3][:50]}")
        
        # Теги (колонка 8)
        try:
            tags = json.loads(row[8])
            print(f"  Tags: {tags}")
        except:
            print(f"  Tags: {row[8]}")
        print()
    
    conn.close()