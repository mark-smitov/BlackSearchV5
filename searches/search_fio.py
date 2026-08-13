import os

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

API_KEY = os.getenv("OFFDATA", "")


def search(name: str, by: str, obj: str, page: int = 1, limit: int = 20) -> dict:
    url = "https://api.ofdata.ru/v2/search"
    params = {"key": API_KEY, "by": by, "obj": obj, "query": name, "page": page, "limit": limit}
    resp = requests.get(url, params=params, timeout=20)
    return resp.json()


def show_results(query: str, data: dict) -> int:
    records = data.get("data", {}).get("Записи", [])
    if not records:
        return 0

    total = data.get("data", {}).get("СтрВсего", len(records))
    print(f"Найдено: {total}")

    print(f"Физические лица: {query}")
    add_node("Записи", records)
    return len(records)


def run():
    if not API_KEY:
        print("OFFDATA ключ не задан в .env")
        input("\nНажмите Enter для продолжения...")
        return

    name = input("Введите ФИО для поиска: ").strip()
    if not name:
        print("Запрос не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    if len(name) < 4:
        print("Минимум 4 символа")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        results = {}
        print("\n1/3. Поиск ИП по ФИО...")
        data = search(name, "name", "ent")
        results["ИП"] = data
        if data.get("meta", {}).get("status") != "ok":
            print(data.get("meta", {}).get("message"))
        else:
            show_results(name, data)

        print("\n2/3. Компании, где ФИО — руководитель...")
        data = search(name, "leader-name", "org")
        results["Руководители"] = data
        if data.get("meta", {}).get("status") != "ok":
            print(data.get("meta", {}).get("message"))
        else:
            show_results(name, data)

        print("\n3/3. Компании, где ФИО — учредитель...")
        data = search(name, "founder-name", "org")
        results["Учредители"] = data
        if data.get("meta", {}).get("status") != "ok":
            print(data.get("meta", {}).get("message"))
        else:
            show_results(name, data)

        from Utils.html_report import save_result_data
        save_result_data(f"Поиск по ФИО: {name}", results)

    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
