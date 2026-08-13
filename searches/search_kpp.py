import os

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

DADATA_TOKEN = os.getenv("DADATA_API", "")
DADATA_SECRET = os.getenv("DADAT_SECRET", "")


def search(kpp: str) -> dict:
    url = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/party"
    headers = {
        "Authorization": f"Token {DADATA_TOKEN}",
        "X-Secret": DADATA_SECRET,
        "Content-Type": "application/json",
    }
    resp = requests.post(url, json={"query": kpp}, headers=headers, timeout=15)
    return resp.json()


def run():
    kpp = input("Введите КПП (9 цифр): ").strip()

    if not kpp.isdigit() or len(kpp) != 9:
        print("КПП должен содержать 9 цифр")
        input("\nНажмите Enter для продолжения...")
        return

    if not DADATA_TOKEN:
        print("DADATA_API ключ не задан в .env")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        data = search(kpp)
        suggestions = data.get('suggestions', [])

        if not suggestions:
            print("Данные не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        print(f"Компании по КПП {kpp}")
        add_node("Компании", [
            {"value": s.get("value"), **s.get("data", {})}
            for s in suggestions
        ])
        from Utils.html_report import save_result_data
        save_result_data(f"Поиск компании по КПП: {kpp}", suggestions)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
