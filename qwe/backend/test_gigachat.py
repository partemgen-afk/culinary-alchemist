import os
from dotenv import load_dotenv
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

load_dotenv()
key = os.getenv("GIGACHAT_KEY")
print("Key found:", bool(key))

PREFERRED = [
    "GigaChat-2-Max", "GigaChat-2-Pro", "GigaChat-2",
    "GigaChat-Max", "GigaChat-Pro", "GigaChat",
]

try:
    with GigaChat(credentials=key, scope="GIGACHAT_API_PERS", verify_ssl_certs=False) as giga:
        models = giga.get_models()
        ids = []
        for m in models.data:
            mid = getattr(m, "id_", None) or getattr(m, "id", None)
            if mid:
                ids.append(mid)
                print("MODEL:", mid)

        if not ids:
            print("ERROR: список моделей пуст")
        else:
            chosen = next((p for p in PREFERRED if p in ids), ids[0])
            print("CHOSEN:", chosen)
            payload = Chat(
                messages=[Messages(role=MessagesRole.USER, content="Скажи привет в одно предложение")],
                model=chosen,
            )
            r = giga.chat(payload)
            print("OTVET:", r.choices[0].message.content)
            print("MODEL_OK:", chosen)
except Exception as e:
    print("ERROR:", type(e).__name__, str(e)[:500])