import os
import requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("OPENROUTER_API_KEY")
model = os.getenv("QWEN_MODEL", "qwen/qwen3-32b:free")

r = requests.post(
    "https://openrouter.ai/api/v1/chat/completions",
    headers={"Authorization": f"Bearer {key}"},
    json={"model": model, "messages": [{"role": "user", "content": "Скажи привет в одно предложение"}]},
    timeout=30,
)
print("HTTP:", r.status_code)
if r.status_code == 200:
    print("OTVET:", r.json()["choices"][0]["message"]["content"])
else:
    print("ERROR:", r.text[:500])