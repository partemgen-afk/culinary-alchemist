import os
import re
import json
import sqlite3
from flask import Flask, request, jsonify, send_file
try:
    from flask_cors import CORS
except ImportError:
    CORS = None
from dotenv import load_dotenv

load_dotenv(override=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH_OVERRIDE", os.path.join(BASE_DIR, "database.db"))

# фроненд ищем по нескольким возможным именам папки
FRONTEND_CANDIDATES = [
    os.path.join(BASE_DIR, "..", "frotend", "index.html"),
    os.path.join(BASE_DIR, "..", "frontend", "index.html"),
]
FRONTEND_INDEX = next((p for p in FRONTEND_CANDIDATES if os.path.exists(p)), None)

app = Flask(__name__)
app.json.ensure_ascii = False  # НЕ УБИРАТЬ
if CORS:
    CORS(app)

GIGACHAT_KEY = os.getenv("GIGACHAT_KEY", "").strip()
GIGACHAT_MODEL = os.getenv("GIGACHAT_MODEL", "").strip()
if not GIGACHAT_MODEL.startswith("GigaChat"):  # защита от мусорной системной переменной Windows
    GIGACHAT_MODEL = "GigaChat-2-Max"

giga_client = None
AI_STATUS = "no key"

def init_ai():
    global giga_client, AI_STATUS
    if not GIGACHAT_KEY:
        AI_STATUS = "GIGACHAT_KEY пуст в .env"
        return
    try:
        from gigachat import GigaChat
        giga_client = GigaChat(
            credentials=GIGACHAT_KEY,
            scope="GIGACHAT_API_PERS",
            verify_ssl_certs=False,
            model=GIGACHAT_MODEL,
            timeout=30,
        )
        AI_STATUS = "ok"
    except ModuleNotFoundError:
        AI_STATUS = "gigachat НЕ УСТАНОВЛЕН: python -m pip install gigachat"
    except Exception as e:
        AI_STATUS = f"ошибка инициализации: {e}"

init_ai()

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_recipes_for_ai(user_message, limit=25):
    conn = get_db_connection()

    # Извлекаем ключевые слова из запроса
    words = [w for w in re.split(r"[^а-яёa-z0-9]+", user_message.lower())
             if len(w) > 3 and w not in STOPWORDS]

    if words:
        conditions = []
        params = []
        for w in words:
            conditions.append("(title LIKE ? OR ingredients LIKE ? OR tags LIKE ?)")
            params += [f"%{w}%", f"%{w}%", f"%{w}%"]
        where_clause = " OR ".join(conditions)
        query = f"SELECT id, title, ingredients, instructions, calories, protein, fat, carbs, tags FROM recipes WHERE {where_clause} ORDER BY RANDOM() LIMIT ?"
        params.append(limit)
    else:
        query = "SELECT id, title, ingredients, instructions, calories, protein, fat, carbs, tags FROM recipes ORDER BY RANDOM() LIMIT ?"
        params = [limit]

    cursor = conn.execute(query, params)
    rows = cursor.fetchall()
    if not rows:
        rows = conn.execute(
            "SELECT id, title, ingredients, instructions, calories, protein, fat, carbs, tags FROM recipes ORDER BY RANDOM() LIMIT ?",
            (limit,)
        ).fetchall()
    conn.close()
    return [dict(zip(r.keys(), r)) for r in rows]

def db_count():
    try:
        conn = get_db_connection()
        n = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        conn.close()
        return n
    except Exception:
        return 0

STOPWORDS = set("""и в во не что он она они на с со как а то но да ты я мне у для от из к об если это этот эта так вот
хочу подобрать рецепт дай скинь покажи найди сделай готовлю ужин обед завтрак""".split())

def local_answer(message, goal, norms):
    m = (message or "").lower().strip()
    if any(w in m for w in ["привет", "здравств", "хай", "hello", "hi", "добрый", "доброе",
                            "как дела", "что умеешь", "кто ты", "помощь"]):
        return ("Привет! Я Кулинарный Алхимик 🧑‍🍳 — подбираю рецепты под цель "
                f"(«{goal or 'набор / поддержание / сброс'}») и нормы КБЖУ. "
                "Напиши, например: «хочу сбросить, ужин до 400 ккал» или «что-нибудь с курицей».")

    words = [w for w in re.split(r"[^а-яёa-z0-9]+", m) if len(w) > 3 and w not in STOPWORDS]
    conn = get_db_connection()
    rows = []
    if words:
        like = " OR ".join(["(title LIKE ? OR ingredients LIKE ?)"] * len(words))
        params = []
        for w in words:
            params += [f"%{w}%", f"%{w}%"]
        rows = conn.execute(
            f"SELECT id,title,ingredients,calories,protein,fat,carbs FROM recipes WHERE {like} "
            "ORDER BY calories LIMIT 5", params
        ).fetchall()
    if not rows:
        rows = conn.execute(
            "SELECT id,title,ingredients,calories,protein,fat,carbs FROM recipes ORDER BY calories LIMIT 3"
        ).fetchall()
    conn.close()

    if not rows:
        return "В базе пусто — скопируй database.db с рецептами в папку backend."

    lines = []
    for r in rows:
        d = dict(zip(r.keys(), r))  # НЕ dict(row)
        lines.append(f"• {d['title']} — {d['calories']} ккал (Б {d['protein']} / Ж {d['fat']} / У {d['carbs']})")
    return ("GigaChat сейчас недоступен, отвечаю по базе. "
            f"Под цель «{goal or 'не указана'}» вот что нашёл:\n" + "\n".join(lines) +
            "\nУточни запрос или напиши «привет» — разберёмся.")

@app.after_request
def add_cors_headers(resp):
    # Надёжный CORS на случай, если flask-cors не установлен
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp

@app.route("/")
def index():
    if FRONTEND_INDEX:
        return send_file(FRONTEND_INDEX)
    return jsonify({"error": "index.html не найден рядом с backend"}), 404

# Фронт при «проверке связи» обращается к "/" — для запросов не из браузера
# (curl и т.п.) оставим там JSON-заглушку с полями, которые ждёт фронт.
@app.route("/api/ping")
def api_ping():
    return jsonify({
        "status": "ok",
        "recipes_count": db_count(),
        "total": db_count(),
        "model": GIGACHAT_MODEL,
        "ai": AI_STATUS,
    })

@app.route("/health")
def health():
    return jsonify({"status": "ok", "ai": AI_STATUS})

@app.route("/api/info")
def api_info():
    return jsonify({
        "ai": "gigachat" if giga_client else "local",
        "model": GIGACHAT_MODEL,
        "recipes_count": db_count(),
        "key_loaded": bool(GIGACHAT_KEY),
    })

@app.route("/api/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    conn = get_db_connection()
    row = conn.execute(
        "SELECT id, title, ingredients, instructions, calories, protein, fat, carbs, tags "
        "FROM recipes WHERE id = ? LIMIT 1", (recipe_id,)
    ).fetchone()
    conn.close()
    if row:
        return jsonify(dict(zip(row.keys(), row)))
    return jsonify({"error": "Рецепт не найден"}), 404

@app.route("/api/recipes")
def api_recipes_list():
    try:
        limit = min(max(int(request.args.get("limit", 100)), 1), 500)
    except (TypeError, ValueError):
        limit = 100
    conn = get_db_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        rows = conn.execute(
            "SELECT id, title, ingredients, instructions, calories, protein, fat, carbs, tags "
            "FROM recipes ORDER BY id LIMIT ?", (limit,)
        ).fetchall()
    except sqlite3.OperationalError:
        total, rows = 0, []
    conn.close()
    return jsonify({"recipes": [dict(zip(r.keys(), r)) for r in rows], "total": total})

@app.route("/api/meal", methods=["POST", "OPTIONS"])
def api_meal():
    if request.method == "OPTIONS":
        return ("", 204)
    # Приём пищи из дневника: принимаем и молча подтверждаем,
    # чтобы фронт не уходил в ошибку при серверном режиме.
    return jsonify({"ok": True})

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    print("ПРИШЛО С ФРОНТА:", data)  # ← ДОБАВИТЬ ЭТУ СТРОКУ
    if "message" not in data:
        return jsonify({"error": "Сообщение обязательно"}), 400

    user_message = data["message"]
    goal = data.get("goal", "Не указана")
    norms = data.get("norms", {})

    m = user_message.lower()
    is_greeting = any(w in m for w in ["привет","прив","здравств","хай","hello","hi","добрый","доброе","как дела","кто ты","что умеешь"])
    has_request = any(w in m for w in ["рецепт","рцепт","блюд","приготов","ужин","обед","завтрак","калор","белк","сброс","набор","поддерж","похуд","поправ","подбери","найди","хочу","дай","скинь","покажи","посовет","мясо","куриц","рыб","овощ","паста","суп","салат","творог","сыр","десерт"])

    # Рецепты ищем ТОЛЬКО если в запросе есть явная просьба о еде.
    # При простом приветствии список рецептов вообще НЕ попадает в промпт GigaChat.
    recipes = []
    recipes_text = ""
    if has_request or not is_greeting:
        recipes = get_recipes_for_ai(user_message, 25)  # ровно 25 кандидатов, не вся база
        recipes_text = "\n".join(
            f"- {r['title']} (Ккал: {r['calories']}, Б: {r['protein']}, Ж: {r['fat']}, У: {r['carbs']}). "
            f"Ингредиенты: {r['ingredients']}" for r in recipes
        )

    print(f">>> ВХОД: '{user_message}' | goal='{goal}' | greeting={is_greeting} | request={has_request} | recipes_in_prompt={len(recipes)}")

    system_prompt = (
        "Ты — Кулинарный Алхимик, дружелюбный помощник.\n\n"
        "ПРАВИЛА ОТВЕТА:\n"
        "1. Сначала ОПРЕДЕЛИ НАМЕРЕНИЕ пользователя:\n"
        "   - Если это ПРИВЕТСТВИЕ (привет, здравствуй, хай, добрый день) → ОТВЕТЬ ПРИВЕТСТВИЕМ, представься и СПРОСИ цель (набрать/сбросить/поддерживать вес). НЕ давай рецепты.\n"
        "   - Если это ВОПРОС не о еде → ответь кратко и верни к теме рецептов.\n"
        "   - Если это ЗАПРОС РЕЦЕПТА → подбери 1-3 подходящих из списка.\n\n"
        "2. НЕ выдавай рецепты, пока пользователь явно не попросит их.\n"
        "3. Отвечай обычным текстом, без JSON и скриптов.\n"
        "4. Понимай опечатки (приве = привет, рцепты = рецепты).\n\n"
        f"ДАННЫЕ ПОЛЬЗОВАТЕЛЯ (используй ТОЛЬКО если он явно просит рецепты):\n"
        f"Цель: {goal}\n"
        f"Нормы КБЖУ: {norms}\n\n"
        f"СПИСОК РЕЦЕПТОВ ДЛЯ ПОДБОРА (используй только при запросе):\n"
        f"{recipes_text}"
    )

    if giga_client:
        try:
            response = giga_client.chat(
                messages=[{"role": "system", "content": system_prompt},
                          {"role": "user", "content": user_message}],
                temperature=0.7,
            )
            ai_text = (response.choices[0].message.content or "").strip()
            # ID рецептов из выдачи не показываем фронту — только текст ответа GigaChat
            return jsonify({"source": "gigachat",
                            "reply": ai_text, "text": ai_text,
                            "recipes": [],
                            "goal": goal, "norms": norms})
        except Exception as e:
            print(f"[ERROR] GigaChat: {e}")

    # fallback на месте — но живой, а не шаблонный
    fb_text = local_answer(user_message, goal, norms)
    return jsonify({"source": "local", "reply": fb_text, "text": fb_text,
                    "recipes": [],
                    "goal": goal, "norms": norms})

if __name__ == "__main__":
    print("Recipes in DB:", db_count())
    print(f"[AI] {AI_STATUS} | model: {GIGACHAT_MODEL}")
    print("AI sees only 25 recipes per request (RAG)")
    app.run(host="0.0.0.0", port=5000, debug=False)
