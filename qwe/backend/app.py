from flask import Flask, jsonify, request
from flask_cors import CORS
import sqlite3, json, os, re
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.json.ensure_ascii = False
CORS(app)

DB = "database.db"
KEY = os.getenv("GIGACHAT_KEY", "")
MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat-2-Max")
CANDIDATES = 25

_giga = None


def get_giga():
    global _giga
    if _giga is None and KEY:
        try:
            from gigachat import GigaChat
            _giga = GigaChat(credentials=KEY, scope="GIGACHAT_API_PERS",
                             verify_ssl_certs=False, model=MODEL, timeout=60)
            print("AI: GigaChat ready")
        except Exception as e:
            print("AI init error:", type(e).__name__, str(e)[:200])
    return _giga


def num(v):
    try:
        return int(float(v or 0))
    except Exception:
        return 0


def query(sql, params=()):
    if not os.path.exists(DB):
        return []
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    out = []
    for r in rows:
        d = dict(zip(r.keys(), r))
        for k in ("ingredients", "tags"):
            raw = d.get(k)
            if isinstance(raw, str):
                try:
                    d[k] = json.loads(raw)
                except Exception:
                    d[k] = [s.strip() for s in re.split(r"[\n;,]", raw) if s.strip()][:20]
            elif not isinstance(raw, list):
                d[k] = []
        out.append(d)
    return out


def count_recipes():
    r = query("SELECT COUNT(*) AS c FROM recipes")
    return r[0]["c"] if r else 0


MEAL_TAGS = {"завтрак": "завтрак", "утро": "завтрак", "breakfast": "breakfast",
             "обед": "обед", "lunch": "lunch", "ужин": "ужин", "вечер": "ужин",
             "dinner": "dinner", "перекус": "перекус", "snack": "snack"}

GOALS = {"набор": "gain", "масс": "gain", "набрать": "gain",
         "похуд": "lose", "сброс": "lose", "худе": "lose"}

STEMS = ["кур", "chicken", "рис", "rice", "творог", "cottage", "яйц", "egg",
         "овсян", "oat", "греч", "buckwheat", "лосос", "salmon", "тунец", "tuna",
         "индейк", "turkey", "говяж", "beef", "банан", "banana", "авокадо", "avocado",
         "сыр", "cheese", "молок", "milk", "брокколи", "broccoli", "кабачок", "zucchini",
         "помидор", "tomato", "огурец", "cucumber", "йогурт", "yogurt", "орех", "nut",
         "шпинат", "spinach", "фасоль", "bean", "картоф", "potato", "макарон", "pasta"]


def retrieve(msg, limit=CANDIDATES):
    """Достаём из 39к рецептов только подходящие — их и покажем ИИ."""
    where, params = [], []

    tag = next((v for k, v in MEAL_TAGS.items() if k in msg), None)
    if tag:
        where.append("LOWER(tags) LIKE ?")
        params.append("%" + tag + "%")

    goal = next((v for k, v in GOALS.items() if k in msg), None)
    if goal == "lose":
        where.append("calories > 0 AND calories <= 450")
    elif goal == "gain":
        where.append("calories >= 400 AND protein >= 20")

    found = [s for s in STEMS if s in msg][:4]
    if found:
        ors = []
        for s in found:
            ors.append("LOWER(ingredients) LIKE ?")
            params.append("%" + s + "%")
            ors.append("ingredients LIKE ?")
            params.append("%" + s.capitalize() + "%")
        where.append("(" + " OR ".join(ors) + ")")

    sql = "SELECT * FROM recipes"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " LIMIT ?"
    params.append(limit)

    rows = query(sql, tuple(params))
    if not rows:
        rows = query("SELECT * FROM recipes LIMIT ?", (limit,))
    return rows


def catalog(rs):
    lines = []
    for r in rs:
        ings = ", ".join(r.get("ingredients", [])[:8])
        tags = ", ".join(r.get("tags", [])[:5])
        lines.append(
            f"id={r['id']} | {r.get('title') or 'Без названия'} | {num(r.get('calories'))} ккал | "
            f"Б{num(r.get('protein'))} Ж{num(r.get('fat'))} У{num(r.get('carbs'))} | "
            f"теги: {tags} | продукты: {ings}")
    return "\n".join(lines)


def ask_ai(message, rs):
    g = get_giga()
    if g is None or not rs:
        return None
    from gigachat.models import Chat, Messages, MessagesRole
    system = (
        "Ты - Алхимик, ИИ-нутрициолог приложения 'Кулинарный Алхимик'. "
        "Ниже - подборка рецептов из нашей базы, найденная под запрос пользователя. "
        "Выбери 1-3 самых подходящих ТОЛЬКО из этого списка. Не выдумывай рецепты. "
        "Отвечай на русском. Если название блюда на английском - переведи его на русский. "
        "Ответь СТРОГО в JSON без markdown: "
        '{"reply": "краткий ответ 2-4 предложения с названиями блюд и КБЖУ", "recipe_ids": [1, 2]}. '
        "Если ничего не подходит - recipe_ids: [] и общий совет по питанию.\n\n"
        "ПОДБОРКА РЕЦЕПТОВ:\n" + catalog(rs))
    try:
        payload = Chat(
            messages=[Messages(role=MessagesRole.SYSTEM, content=system),
                      Messages(role=MessagesRole.USER, content=message)],
            temperature=0.3, max_tokens=600)
        text = g.chat(payload).choices[0].message.content.strip()
        text = re.sub(r"^```(?:json)?|```$", "", text).strip()
        s, e = text.find("{"), text.rfind("}")
        data = json.loads(text[s:e + 1])
        ids = [int(i) for i in (data.get("recipe_ids") or [])]
        return {"reply": str(data["reply"]), "ids": ids}
    except Exception as ex:
        print("AI error, fallback:", type(ex).__name__, str(ex)[:250])
        return None


def local_reply(msg, rs):
    if rs:
        lines = [f"{i}. {r.get('title')} - {num(r.get('calories'))} ккал, белок {num(r.get('protein'))} г"
                 for i, r in enumerate(rs, 1)]
        return "Вот что я нашёл в базе рецептов:\n" + "\n".join(lines)
    if "привет" in msg or "здравств" in msg:
        return "Привет! Я Алхимик - помощник по питанию. Спроси, что приготовить на завтрак или ужин."
    return "Пока не нашёл подходящих рецептов. Попробуй: что на завтрак, перекус, как набрать массу."


@app.route("/")
def index():
    return jsonify({"status": "ok", "message": "Culinary Alchemist API",
                    "ai": "gigachat" if KEY else "local", "model": MODEL,
                    "recipes_count": count_recipes()})


@app.route("/health")
def health():
    return jsonify({"status": "alive"})


@app.route("/api/recipes")
def recipes():
    where, params = [], []
    max_cal = request.args.get("max_cal", type=int)
    min_prot = request.args.get("min_protein", type=int)
    tag = request.args.get("tag")
    limit = min(request.args.get("limit", default=20, type=int), 100)
    if max_cal:
        where.append("calories <= ?"); params.append(max_cal)
    if min_prot:
        where.append("protein >= ?"); params.append(min_prot)
    if tag:
        where.append("LOWER(tags) LIKE ?"); params.append("%" + tag.lower() + "%")
    sql = "SELECT * FROM recipes"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " LIMIT ?"; params.append(limit)
    rs = query(sql, tuple(params))
    return jsonify({"recipes": rs, "count": len(rs), "total": count_recipes()})


@app.route("/api/recipes/search")
def search():
    items = [i.strip().lower() for i in request.args.get("ingredients", "").split(",") if i.strip()]
    limit = min(request.args.get("limit", default=20, type=int), 100)
    if not items:
        rs = query("SELECT * FROM recipes LIMIT ?", (limit,))
        return jsonify({"recipes": rs, "count": len(rs)})
    ors, params = [], []
    for i in items[:6]:
        ors.append("LOWER(ingredients) LIKE ?"); params.append("%" + i + "%")
        ors.append("ingredients LIKE ?"); params.append("%" + i.capitalize() + "%")
    sql = "SELECT * FROM recipes WHERE " + " OR ".join(ors) + " LIMIT ?"
    params.append(limit)
    rs = query(sql, tuple(params))
    return jsonify({"recipes": rs, "count": len(rs)})


@app.route("/api/recipes/<int:rid>")
def one_recipe(rid):
    rs = query("SELECT * FROM recipes WHERE id = ?", (rid,))
    if not rs:
        return jsonify({"error": "Recipe not found"}), 404
    return jsonify({"recipe": rs[0]})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Field 'message' is required"}), 400
    msg = message.lower()
    cands = retrieve(msg)
    ai = ask_ai(message, cands)
    if ai:
        ids = set(ai["ids"])
        chosen = [r for r in cands if r["id"] in ids][:3]
        return jsonify({"reply": ai["reply"], "recipes": chosen,
                        "source": "gigachat", "status": "ok"})
    return jsonify({"reply": local_reply(msg, cands[:3]), "recipes": cands[:3],
                    "source": "local", "status": "ok"})


@app.route("/api/meal", methods=["POST"])
def add_meal():
    d = request.get_json(silent=True) or {}
    title = d.get("title", "Unknown")
    cal = d.get("calories", 0)
    prot = d.get("protein", 0)
    print(f"Meal logged: {title} ({cal} kcal, {prot} g protein)")
    return jsonify({"status": "ok", "meal": {"title": title, "calories": cal, "protein": prot}})


@app.route("/api/user/stats")
def stats():
    return jsonify({"current_weight": 68.5, "goal_weight": 73.0, "progress_percent": 65,
                    "calories_today": 1820, "calories_goal": 2600, "calories_left": 780,
                    "protein": 90, "fat": 60, "carbs": 220, "status": "ok"})


if __name__ == "__main__":
    print("=" * 50)
    print("SERVER STARTING")
    print("Recipes in DB:", count_recipes())
    print("AI key found:", bool(KEY), "| model:", MODEL)
    print("AI sees only", CANDIDATES, "recipes per request (RAG)")
    print("URL: http://127.0.0.1:5000")
    print("=" * 50)
    app.run(debug=False, port=5000, host="127.0.0.1")