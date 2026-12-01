# Кулинарный Алхимик

 Flask API + GigaChat + 39 447 рецептов.

## Запуск

```bash
git clone https://github.com/partemgen-afk/culinary-alchemist.git
cd culinary-alchemist/qwe/backend

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Создай `.env` в папке `qwe/backend`:
```
GIGACHAT_KEY=ключ_с_developers.sber.ru/studio
GIGACHAT_MODEL=GigaChat-2-Max
```

Собери базу (один раз, ~5 минут):
```bash
pip install datasets
python setup_db.py
```

Запусти:
```bash
python app.py
```
Сервер: http://127.0.0.1:5000

## API
- `GET /api/recipes` — список (`?max_cal=&min_protein=&tag=&limit=`)
- `GET /api/recipes/search?ingredients=курица,рис`
- `GET /api/recipes/<id>`
- `POST /api/chat` — `{"message": "..."}`
- `POST /api/meal`
- `GET /api/user/stats`