import os
import time

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

NINJAS_BIN_API = os.getenv("NINJAS_BIN_API", "")


def search_binlist(bin_number: str, attempts: int = 3) -> dict:
    url = f"https://lookup.binlist.net/{bin_number}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept-Version": "3",
    }
    for attempt in range(attempts):
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 404:
            return {}
        if resp.status_code == 429:
            time.sleep(6 * (attempt + 1))
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError("binlist.net ограничивает частоту запросов (429)")


def search_ninjas(bin_number: str) -> dict:
    url = "https://api.api-ninjas.com/v1/binlookup"
    headers = {
        "X-Api-Key": NINJAS_BIN_API,
        "Accept": "application/json",
    }
    resp = requests.get(url, params={"bin": bin_number}, headers=headers, timeout=15)
    resp.raise_for_status()
    return resp.json()


def search_binlist_io(bin_number: str) -> dict:
    url = f"https://binlist.io/lookup/{bin_number}/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code == 404:
        return {}
    resp.raise_for_status()
    return resp.json()


def run():
    card = input("Введите номер карты или BIN (6+ цифр): ").strip().replace(" ", "")

    if not card.isdigit() or len(card) < 6:
        print("Введите минимум 6 цифр (первые 6 — BIN карты)")
        input("\nНажмите Enter для продолжения...")
        return

    bin_number = card[:6]

    try:
        try:
            data = search_binlist(bin_number)
        except Exception as e:
            print(f"binlist.net: {e}")
            data = {}

        if not data:
            print("Пробую binlist.io...")
            try:
                data = search_binlist_io(bin_number)
            except Exception as e:
                print(f"binlist.io: {e}")
                data = {}

        if not data:
            if NINJAS_BIN_API:
                print("Пробую API-Ninjas BIN...")
                try:
                    data = search_ninjas(bin_number)
                except Exception as e:
                    print(f"API-Ninjas: {e}")
                    data = {}
            else:
                print("NINJAS_BIN_API ключ не задан в .env (https://api-ninjas.com/register)")

        if not data:
            print("Данные не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        print(f"Банк. карта BIN: {bin_number}")
        add_node("Данные", data)
        from Utils.html_report import save_result_data
        save_result_data(f"Поиск BIN банковской карты: {bin_number}", data)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
