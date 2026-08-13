import os

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

API_KEY = os.getenv("OFFDATA", "")


def search_by_inn(inn: str) -> dict:
    url = "https://api.ofdata.ru/v2/company"
    resp = requests.get(url, params={"key": API_KEY, "inn": inn}, timeout=15)
    return resp.json()


def search_by_name(name: str) -> dict:
    url = "https://api.ofdata.ru/v2/search"
    resp = requests.get(url, params={"key": API_KEY, "by": "name", "obj": "org", "query": name}, timeout=15)
    return resp.json()


def run():
    query = input("Введите ИНН компании (10 цифр) или название: ").strip()
    if not query:
        print("Запрос не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        if query.isdigit() and len(query) == 10:
            data = search_by_inn(query)
            records = data.get('data', {})
            title = f"Компания по ИНН {query}"
        else:
            data = search_by_name(query)
            records = data.get('data', {}).get('Записи', data.get('data', {}))
            title = f"Компании по запросу: {query}"

        if data.get('meta', {}).get('status') != 'ok' or not records:
            print("Данные не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        print(title)
        if isinstance(records, list):
            add_node("Компании", records)
        else:
            add_node("Данные", records)

        from Utils.html_report import save_result_data
        save_result_data(title, records)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
