import csv
import io
import json
import os
import re

import requests
from dotenv import load_dotenv

from Utils.tree import print_tree

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

NUMVERIFY_KEY = os.getenv("NUMVERIFY_API", "")
SAVERUDATA_BASE = "https://data.intelx.io/saverudata"
GROUP_BY_LAST_DIGITS = 3


def clean_phone(raw: str) -> str:
    return re.sub(r"[^\d+]", "", raw.strip())


def query_numverify(phone: str) -> dict:
    result = {"source": "numverify"}
    if not NUMVERIFY_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    url = "http://apilayer.net/api/validate"
    params = {
        "access_key": NUMVERIFY_KEY,
        "number": phone,
        "country_code": "",
        "format": 1,
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        if data.get("error"):
            result["error"] = data["error"].get("info", "Неизвестная ошибка")
            return result

        result.update({
            "valid": data.get("valid"),
            "number": data.get("number"),
            "local_format": data.get("local_format"),
            "international_format": data.get("international_format"),
            "country_code": data.get("country_code"),
            "country_name": data.get("country_name"),
            "location": data.get("location"),
            "carrier": data.get("carrier"),
            "line_type": data.get("line_type"),
        })
    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_saverudata(phone: str) -> dict:
    result = {"source": "saverudata (intelx)"}
    cleaned = re.sub(r"[^\d]", "", phone)

    if len(cleaned) != 11:
        result["error"] = "номер должен содержать 11 цифр"
        return result

    trimmed = cleaned[:-GROUP_BY_LAST_DIGITS] if GROUP_BY_LAST_DIGITS else cleaned
    path = (
        f"db2/dbpn/"
        f"{trimmed[0:2]}/"
        f"{trimmed[2:4]}/"
        f"{trimmed[4:6]}/"
        f"{trimmed[6:8]}.csv"
    )
    url = f"{SAVERUDATA_BASE}/{path}"

    try:
        resp = requests.get(url, timeout=15)
        if resp.status_code == 404:
            result["error"] = "данные не найдены для этого номера"
            return result
        resp.raise_for_status()

        text = resp.content.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)

        if not rows:
            result["error"] = "файл пуст или нет записей"
            return result

        result["records_found"] = len(rows)
        result["data"] = rows

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except Exception as e:
        result["error"] = f"ошибка парсинга: {e}"

    return result


def geocode_location(city: str = "", state: str = "", country: str = "") -> dict:
    query_parts = [p for p in (city, state, country) if p]
    if not query_parts:
        return {"error": "нет данных о местоположении для геокодирования"}

    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": ", ".join(query_parts),
        "format": "json",
        "limit": 1,
    }
    headers = {"User-Agent": "BlackSearch-v5"}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        if data:
            return {
                "latitude": float(data[0]["lat"]),
                "longitude": float(data[0]["lon"]),
                "display_name": data[0].get("display_name", ""),
            }
        return {"error": "местоположение не найдено"}
    except requests.RequestException as e:
        return {"error": f"ошибка соединения: {e}"}
    except (ValueError, TypeError) as e:
        return {"error": f"неверный ответ от API: {e}"}


def run():
    raw_input = input("Введите номер телефона (с + или 8): ").strip()
    if not raw_input:
        print(json.dumps({"error": "номер не может быть пустым"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    phone = clean_phone(raw_input)

    numverify = query_numverify(phone)
    saverudata = query_saverudata(phone)

    coords = geocode_location(
        city=numverify.get("location", ""),
        state="",
        country=numverify.get("country_name", ""),
    )

    output = {
        "input": raw_input,
        "numverify": numverify,
        "saverudata": saverudata,
        "geolocation": coords or {"error": "не удалось определить координаты"},
    }

    print_tree(output)

    from Utils.html_report import save_result_data
    save_result_data(f"Анализ телефона: {raw_input}", output)

    input("\n  Нажмите Enter для продолжения...")
