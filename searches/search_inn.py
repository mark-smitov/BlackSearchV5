import os

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

API_KEY = os.getenv("OFFDATA", "")


def search(inn: str) -> dict:
    url = f"https://api.ofdata.ru/v2/person?key={API_KEY}&inn={inn}"
    resp = requests.get(url, timeout=15)
    return resp.json()


def run():
    inn = input("Введите ИНН физического лица (12 цифр): ").strip()
    if not inn.isdigit():
        print("ИНН должен содержать только цифры")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        data = search(inn)
        if data.get('meta', {}).get('status') != 'ok':
            print("Данные не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        records = data.get('data', {}).get('Записи', data.get('data', {}))

        print(f"ИНН {inn}")
        if isinstance(records, list):
            add_node("Записи", records)
        else:
            add_node("Данные", records)

        from Utils.html_report import save_result_data
        save_result_data(f"Поиск физлица по ИНН: {inn}", records)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
