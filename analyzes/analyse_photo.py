import json
import os
import subprocess

import requests
from dotenv import load_dotenv

from Utils.tree import print_tree

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

EXIFTOOLS_KEY = os.getenv("EXIFTOOLS_API", "")
EXTRACT_URL = "https://exiftools.com/api/v1/extract"

EXIFTOOL_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "Sourse",
    "exiftool-13.59_64",
)
EXIFTOOL_EXE = os.path.join(EXIFTOOL_DIR, "exiftool.exe")


def find_local_exiftool() -> str:
    if os.path.isfile(EXIFTOOL_EXE):
        return EXIFTOOL_EXE
    for candidate in ("exiftool", "exiftool.exe"):
        path = os.popen(f"where {candidate} 2>nul").read().strip().splitlines()
        if path:
            return path[0]
    return ""


def extract_local(path: str) -> dict:
    result = {"source": "exiftool local"}

    if not os.path.isfile(path):
        result["error"] = f"файл не найден: {path}"
        return result

    exiftool = find_local_exiftool()
    if not exiftool:
        result["error"] = "exiftool не найден (Sourse/exiftool-13.59_64/exiftool.exe)"
        return result

    try:
        proc = subprocess.run(
            [exiftool, "-j", "-a", "-G1", "-s", path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired:
        result["error"] = "превышено время ожидания exiftool"
        return result
    except OSError as e:
        result["error"] = f"не удалось запустить exiftool: {e}"
        return result

    stdout = (proc.stdout or "").strip()
    if not stdout:
        result["error"] = (proc.stderr or "").strip() or "exiftool не вернул данных"
        return result

    try:
        data = json.loads(stdout)
        if data:
            result["metadata"] = data[0] if isinstance(data, list) else data
        else:
            result["error"] = "метаданные не найдены"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный вывод exiftool: {e}"
        result["raw"] = stdout[:1000]

    return result


def extract_from_file_api(path: str) -> dict:
    result = {"source": "exiftools API (file upload)"}

    if not os.path.isfile(path):
        result["error"] = f"файл не найден: {path}"
        return result

    try:
        with open(path, "rb") as f:
            resp = requests.post(
                EXTRACT_URL,
                headers={"X-API-Key": EXIFTOOLS_KEY},
                files={"file": f},
                timeout=60,
            )
    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
        return result
    except OSError as e:
        result["error"] = f"ошибка чтения файла: {e}"
        return result

    return parse_response(resp, result)


def extract_from_url(url: str) -> dict:
    result = {"source": "exiftools API (url)"}

    try:
        resp = requests.post(
            EXTRACT_URL,
            headers={"X-API-Key": EXIFTOOLS_KEY, "Content-Type": "application/json"},
            json={"url": url},
            timeout=60,
        )
    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
        return result

    return parse_response(resp, result)


def parse_response(resp, result: dict) -> dict:
    try:
        data = resp.json()
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"
        result["status_code"] = resp.status_code
        return result

    if not data.get("success"):
        result["error"] = data.get("error", "неизвестная ошибка")
        result["status_code"] = resp.status_code
        return result

    result["status"] = data.get("status")
    result["file_name"] = data.get("fileName") or data.get("filename")
    result["uuid"] = data.get("uuid")
    result["metadata"] = data.get("metadata", {})

    return result


def parse_gps(raw_value):
    import re
    if isinstance(raw_value, (int, float)):
        return float(raw_value)
    if not isinstance(raw_value, str):
        return None
    value = raw_value.strip()
    if value.isdigit():
        return float(value)
    try:
        return float(value)
    except ValueError:
        pass
    m = re.search(
        r"([\d.]+)\s*deg\s*([\d.]+)?\s*['\u2032]?\s*([\d.]+)?\s*[\"\u2033]?",
        value,
    )
    if m:
        deg = float(m.group(1))
        minutes = float(m.group(2)) if m.group(2) else 0
        seconds = float(m.group(3)) if m.group(3) else 0
        return deg + minutes / 60 + seconds / 3600
    return None


def extract_geo(metadata: dict) -> dict:
    result = {"found": False}

    if isinstance(metadata, list):
        metadata = metadata[0] if metadata else {}

    if not isinstance(metadata, dict):
        return result

    lat = None
    lon = None

    for key in (
        "GPS:GPSLatitude",
        "GPSLatitude",
        "EXIF:GPSLatitude",
    ):
        if key in metadata:
            lat = parse_gps(metadata[key])

    if lat is None or lon is None:
        for key in ("GPSPosition", "Composite:GPSPosition"):
            if key in metadata and lat is None and lon is None:
                value = metadata[key]
                if isinstance(value, (list, tuple)) and len(value) >= 2:
                    lat, lon = parse_gps(value[0]), parse_gps(value[1])
                elif isinstance(value, str) and "," in value:
                    parts = value.replace("deg", "").split(",")
                    lat, lon = parse_gps(parts[0]), parse_gps(parts[1])
                break

    if lat is None and "GPS:GPSLatitude" not in metadata:
        pass

    for key in ("GPS:GPSLatitudeRef", "GPSLatitudeRef", "EXIF:GPSLatitudeRef"):
        if key in metadata and str(metadata[key]).strip() == "S":
            if lat is not None:
                lat = -abs(lat)

    for key in ("GPS:GPSLongitudeRef", "GPSLongitudeRef", "EXIF:GPSLongitudeRef"):
        if key in metadata and str(metadata[key]).strip() == "W":
            if lon is not None:
                lon = -abs(lon)

    for key in (
        "GPS:GPSLongitude",
        "GPSLongitude",
        "EXIF:GPSLongitude",
    ):
        if key in metadata and lon is None:
            lon = parse_gps(metadata[key])

    if lat is None or lon is None:
        return result

    result["found"] = True
    result["latitude"] = lat
    result["longitude"] = lon
    result["coordinates"] = f"{lat}, {lon}"

    google_maps_url = f"https://www.google.com/maps?q={lat},{lon}"
    result["google_maps"] = google_maps_url
    result["yandex_maps"] = f"https://yandex.ru/maps/?pt={lon},{lat}&z=15&l=map"

    return result


def reverse_geocode(lat, lon) -> dict:
    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "lat": lat,
        "lon": lon,
        "format": "json",
        "zoom": 16,
        "addressdetails": 1,
    }
    headers = {"User-Agent": "BlackSearch-v5"}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        address = data.get("address", {})
        result = {
            "display_name": data.get("display_name", ""),
            "address": address,
        }
        for field in (
            "road", "house_number", "suburb", "city", "town",
            "village", "county", "state", "postcode", "country",
        ):
            if address.get(field):
                result[field] = address[field]
        return result
    except requests.RequestException as e:
        return {"error": f"ошибка соединения: {e}"}
    except (ValueError, TypeError) as e:
        return {"error": f"неверный ответ от API: {e}"}


def build_location_query(metadata: dict) -> list:
    import re

    if not isinstance(metadata, dict):
        return []

    texts = []
    for key in (
        "IFD0:ImageDescription",
        "IPTC:Caption-Abstract",
        "IPTC:Headline",
        "XMP-dc:Description",
        "XMP-dc:Subject",
        "IPTC:Keywords",
    ):
        value = metadata.get(key)
        if not value:
            continue
        if isinstance(value, list):
            value = " ".join(str(v) for v in value)
        texts.append(str(value))

    raw_text = " ".join(texts)
    keywords_text = " ".join(
        str(v) for k, v in metadata.items()
        if k in ("IPTC:Keywords", "XMP-dc:Subject") and v
    ).lower()

    cities = re.findall(
        r"\b(?:in|near|from|at)\s+([A-Z][A-Za-z\-]+(?:\s+[A-Z][A-Za-z\-]+){0,2})\b",
        raw_text,
    )

    streets = re.findall(
        r"\b(?:on|from|along)\s+([A-Z][A-Za-z\-]+(?:\s+[A-Z][A-Za-z\-]+){0,3}\s+(?:street|lane|avenue|road|boulevard|переулок|улица|проспект))\b",
        raw_text,
        re.IGNORECASE,
    )

    bare_names = re.findall(
        r"\b(?:on|from|at)\s+([A-Z][A-Za-z\-]+)\b",
        raw_text,
    )

    known_cities = [
        "moscow", "st petersburg", "saint petersburg", "london", "paris",
        "berlin", "madrid", "rome", "kyiv", "kiev", "minsk", "almaty",
        "new york", "los angeles", "istanbul", "dubai", "tokyo", "beijing",
        "warsaw", "prague", "vienna", "amsterdam", "brussels", "stockholm",
    ]
    city_from_keywords = next((c for c in known_cities if c in keywords_text), "")

    candidates = []

    for street in streets:
        for city in cities:
            candidates.append(f"{street}, {city}")
        if city_from_keywords:
            candidates.append(f"{street}, {city_from_keywords}")

    for city in cities:
        candidates.append(city)

    for street in streets:
        candidates.append(street)

    if city_from_keywords:
        candidates.append(city_from_keywords)

    for name in bare_names:
        candidates.append(name)

    seen = set()
    unique = []
    for c in candidates:
        c = " ".join(c.split())
        if c and c not in seen:
            seen.add(c)
            unique.append(c)

    return unique[:10]


def extract_location_from_text(metadata: dict) -> dict:
    result = {"found": False}

    queries = build_location_query(metadata)
    if not queries:
        return result

    headers = {"User-Agent": "BlackSearch-v5"}

    for query in queries:
        try:
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "json", "limit": 1, "addressdetails": 1},
                headers=headers,
                timeout=20,
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError, TypeError):
            continue

        if not data:
            continue

        place = data[0]
        result["found"] = True
        result["method"] = "text (описание/ключевые слова)"
        result["query"] = query
        result["latitude"] = float(place.get("lat", 0))
        result["longitude"] = float(place.get("lon", 0))
        result["coordinates"] = f"{place.get('lat')}, {place.get('lon')}"
        result["display_name"] = place.get("display_name", "")
        result["google_maps"] = f"https://www.google.com/maps?q={place.get('lat')},{place.get('lon')}"
        result["yandex_maps"] = f"https://yandex.ru/maps/?pt={place.get('lon')},{place.get('lat')}&z=15&l=map"
        address = place.get("address", {})
        for field in (
            "road", "house_number", "suburb", "city", "town",
            "village", "county", "state", "postcode", "country",
        ):
            if address.get(field):
                result[field] = address[field]
        return result

    return result


def run():
    raw_input = input("Введите путь к файлу или URL фото: ").strip().strip('"')
    if not raw_input:
        print(json.dumps({"error": "путь не может быть пустым"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    print(f"\n  [*] Анализ фото...\n")

    is_url = raw_input.lower().startswith(("http://", "https://"))

    if is_url:
        if not EXIFTOOLS_KEY:
            print(json.dumps({"error": "для URL нужен EXIFTOOLS_API ключ в .env"}, ensure_ascii=False))
            input("\n  Нажмите Enter для продолжения...")
            return
        output = extract_from_url(raw_input)
    else:
        output = extract_local(raw_input)
        if output.get("error") and EXIFTOOLS_KEY:
            print(f"  [!] Локальный exiftool не сработал ({output['error']}), пробую API...\n")
            output = extract_from_file_api(raw_input)

    if output.get("error"):
        print_tree(output)
        input("\n  Нажмите Enter для продолжения...")
        return

    metadata = output.get("metadata", {})
    if isinstance(metadata, list):
        metadata = metadata[0] if metadata else {}

    geo = extract_geo(metadata)
    geo_method = "GPS (метаданные)"
    if not geo.get("found"):
        text_geo = extract_location_from_text(metadata)
        if text_geo.get("found"):
            geo = text_geo
            geo_method = "по описанию"

    if geo.get("found"):
        geo_out = dict(geo)
        geo_out["method"] = geo_method
        output["geo"] = geo_out
        if geo_method == "GPS (метаданные)":
            place = reverse_geocode(geo["latitude"], geo["longitude"])
            output["geolocation"] = place

    print_tree(output)

    from Utils.html_report import save_result_data
    save_result_data(f"Анализ фото: {raw_input}", output)

    input("\n  Нажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
