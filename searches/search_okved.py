import os

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

OFFDATA_KEY = os.getenv("OFFDATA", "")


def search(query: str, page: int = 1) -> dict:
    url = "https://api.ofdata.ru/v2/search"
    params = {
        "key": OFFDATA_KEY,
        "by": "okved",
        "obj": "org",
        "query": query,
        "page": page,
    }
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json()


def run():
    query = input("Введите код или название ОКВЭД: ").strip()

    if not query:
        print("Запрос не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    if not OFFDATA_KEY:
        print("OFFDATA ключ не задан в .env")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        data = search(query)
        records = data.get("data", {}).get("Записи", [])

        if not records:
            print("Данные не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        meta = data.get("data", {})
        show = records[:100]
        print(f"ОКВЭД '{query}': {len(show)} из {meta.get('ЗапВсего', 0)}")
        add_node("Компании", show)
        from Utils.html_report import save_result_data
        save_result_data(f"Поиск по ОКВЭД: {query}", {"результаты": show, "всего": meta.get("ЗапВсего", 0)})
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
