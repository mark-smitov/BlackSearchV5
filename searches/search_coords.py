import os
import re

import requests
from dotenv import load_dotenv

from Utils.tree import add_node

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

DADATA_TOKEN = os.getenv("DADATA_API", "")
DADATA_SECRET = os.getenv("DADAT_SECRET", "")


def headers():
    return {
        "Authorization": f"Token {DADATA_TOKEN}",
        "X-Secret": DADATA_SECRET,
        "Content-Type": "application/json",
    }


def geolocate(lat: float, lon: float, count: int = 10) -> dict:
    url = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/geolocate/address"
    resp = requests.post(url, json={"lat": lat, "lon": lon, "count": count}, headers=headers(), timeout=15)
    resp.raise_for_status()
    return resp.json()


def search_address(query: str, count: int = 10) -> dict:
    url = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/address"
    resp = requests.post(url, json={"query": query, "count": count}, headers=headers(), timeout=15)
    resp.raise_for_status()
    return resp.json()


def parse_coords(value: str):
    parts = re.split(r"[,;\s]+", value.strip())
    nums = [p for p in parts if re.match(r"^-?\d+(\.\d+)?$", p)]
    if len(nums) < 2:
        return None
    try:
        return float(nums[0]), float(nums[1])
    except ValueError:
        return None


def run():
    print("  1 - Поиск по координатам (широта, долгота)")
    print("  2 - Поиск по адресу")
    mode = input("Выбор (1/2, по умолчанию 1): ").strip()

    if not DADATA_TOKEN:
        print("DADATA_API ключ не задан в .env")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        if mode == "2":
            query = input("Введите адрес (например, Москва, Тверская 1): ").strip()
            if not query:
                print("Адрес не может быть пустым")
                input("\nНажмите Enter для продолжения...")
                return

            data = search_address(query)
            suggestions = data.get("suggestions", [])

            if not suggestions:
                print("Адрес не найден")
                input("\nНажмите Enter для продолжения...")
                return

            print(f"Адрес: {query} ({len(suggestions)})")
            add_node("Результаты", suggestions)
            title = f"Поиск адреса: {query}"
        else:
            coords = input("Введите координаты (широта, долгота): ").strip()
            parsed = parse_coords(coords)

            if not parsed:
                print("Некорректные координаты. Пример: 55.7558, 37.6176")
                input("\nНажмите Enter для продолжения...")
                return

            lat, lon = parsed
            if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                print("Координаты вне допустимого диапазона (широта -90..90, долгота -180..180)")
                input("\nНажмите Enter для продолжения...")
                return

            data = geolocate(lat, lon)
            suggestions = data.get("suggestions", [])

            if not suggestions:
                print("Адрес не найден для этих координат")
                input("\nНажмите Enter для продолжения...")
                return

            print(f"Координаты: {lat}, {lon} ({len(suggestions)})")
            add_node("Результаты", suggestions)
            title = f"Поиск по координатам: {lat}, {lon}"

        from Utils.html_report import save_result_data
        save_result_data(title, data)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
