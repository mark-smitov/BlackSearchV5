import os

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

DADATA_TOKEN = os.getenv("DADATA_API", "")
DADATA_SECRET = os.getenv("DADAT_SECRET", "")


def search(ogrn: str) -> dict:
    url = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/findById/party"
    headers = {
        "Authorization": f"Token {DADATA_TOKEN}",
        "X-Secret": DADATA_SECRET,
        "Content-Type": "application/json",
    }
    resp = requests.post(url, json={"query": ogrn}, headers=headers, timeout=15)
    return resp.json()


def run():
    ogrn = input("Введите ОГРН (13 цифр) или ОГРНИП (15 цифр): ").strip()

    if not ogrn.isdigit() or len(ogrn) not in (13, 15):
        print("ОГРН должен содержать 13 цифр, ОГРНИП — 15")
        input("\nНажмите Enter для продолжения...")
        return

    if not DADATA_TOKEN:
        print("DADATA_API ключ не задан в .env")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        data = search(ogrn)
        suggestions = data.get('suggestions', [])

        if not suggestions:
            print("Данные не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        print(f"Компания по ОГРН {ogrn}")
        add_node("Компании", [
            {"value": s.get("value"), **s.get("data", {})}
            for s in suggestions
        ])
        from Utils.html_report import save_result_data
        save_result_data(f"Поиск компании по ОГРН: {ogrn}", suggestions)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
