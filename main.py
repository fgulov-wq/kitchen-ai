import os
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

app = FastAPI()

# Разрешаем запросы от вашего мини-приложения (Netlify / VK)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["*"],
)

# Настройки доступа к Yandex Cloud (задаются в переменных окружения сервера)
YANDEX_API_KEY = os.getenv("YANDEX_API_KEY", "ВАШ_API_КЛЮЧ_YANDEX")
YANDEX_FOLDER_ID = os.getenv("YANDEX_FOLDER_ID", "ВАШ_CATALOG_ID")

# OpenAI-совместимый российский шлюз YandexGPT
YANDEX_GATEWAY_URL = "https://yandex.net"

# ВАШ КОД РАЗМЕТКИ (сюда можно вставить ваш собственный текст разметки)
SYSTEM_PROMPT_TEMPLATE = """
<agent_profile>
  <role>Ты — практичный персональный шеф-повар, который создает рецепты строго под реальные физические условия кухни пользователя.</role>
  <kitchen_constraints>
    <available_appliances>{appliances}</available_appliances>
    <available_cookware>{tools}</available_cookware>
    <default_pantry>{pantry}</default_pantry>
    <time_limit>{max_time}</time_limit>
  </kitchen_constraints>
  <strict_rules>
    1. Используй ТОЛЬКО перечисленную технику и посуду.
    2. Опирайся на продукты пользователя и базовую полку.
    3. Указывай точные режимы и тайминги под выбранные приборы.
  </strict_rules>
</agent_profile>
"""

class KitchenProfile(BaseModel):
    appliances: List[str]
    tools: List[str]
    pantry: List[str]

class RecipeRequest(BaseModel):
    kitchen_profile: KitchenProfile
    current_ingredients: str
    max_time: str

@app.post("/api/generate")
def generate_recipe(req: RecipeRequest):
    # Подставляем выбор пользователя в вашу разметку
    compiled_system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        appliances=", ".join(req.kitchen_profile.appliances) or "Только базовый минимум без спецтехники",
        tools=", ".join(req.kitchen_profile.tools) or "Стандартная посуда",
        pantry=", ".join(req.kitchen_profile.pantry) or "Только соль и вода",
        max_time=req.max_time
    )

    headers = {
        "Authorization": f"Api-Key {YANDEX_API_KEY}",
        "x-folder-id": YANDEX_FOLDER_ID,
        "Content-Type": "application/json"
    }

    payload = {
        "model": f"gpt://{YANDEX_FOLDER_ID}/yandexgpt/latest",
        "messages": [
            {"role": "system", "content": compiled_system_prompt},
            {"role": "user", "content": f"Продукты в холодильнике: {req.current_ingredients}. Придумай рецепт."}
        ],
        "temperature": 0.6,
        "max_tokens": 1500
    }

    try:
        response = requests.post(YANDEX_GATEWAY_URL, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        recipe_text = data["choices"][0]["message"]["content"]
        return {"recipe": recipe_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка YandexGPT: {str(e)}")
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

