import os
import re

import requests
from dotenv import load_dotenv

from Utils.tree import add_node, print_tree

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

VK_API = os.getenv("VK_API", "")
API_URL = "https://api.vk.com/method"
API_VERSION = "5.199"

PROFILE_FIELDS = (
    "sex,bdate,city,country,home_town,photo_max,status,last_seen,"
    "online,followers_count,occupation,education,universities,schools,"
    "relation,personal,about,contacts,site,maiden_name,nickname,"
    "can_access_closed,is_closed,domain"
)

MONTHS = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}

SEX = {0: "не указан", 1: "женский", 2: "мужской"}
RELATION = {
    1: "не женат/не замужем", 2: "встречается", 3: "помолвлен(а)",
    4: "женат/замужем", 5: "всё сложно", 6: "в активном поиске",
    7: "влюблён(а)", 8: "в гражданском браке",
}
STATUSES = {
    0: "не в сети", 1: "в сети", 2: "недавно в сети", 3: "недавно в сети",
}

PLATFORMS = {
    1: "мобильная версия сайта", 2: "приложение для iPhone",
    3: "приложение для iPad", 4: "приложение для Android",
    5: "приложение для Windows Phone", 6: "приложение для Windows 10",
    7: "полная версия сайта",
}


def format_date(date_str: str) -> str:
    parts = date_str.split(".")
    if len(parts) == 3:
        d, m, y = parts
        return f"{d} {MONTHS.get(int(m), m)} {y} года"
    if len(parts) == 2:
        d, m = parts
        return f"{d} {MONTHS.get(int(m), m)}"
    return date_str


def vk_call(method: str, params: dict) -> dict:
    params.update({"access_token": VK_API, "v": API_VERSION})
    resp = requests.get(f"{API_URL}/{method}", params=params, timeout=15)
    return resp.json()


def get_profile(uid: str) -> dict:
    return vk_call("users.get", {"user_ids": uid, "fields": PROFILE_FIELDS})


def search_users(query: str) -> dict:
    return vk_call("users.search", {"q": query, "count": 20, "fields": PROFILE_FIELDS})


SIZE_PRIORITY = ("w", "z", "y", "r", "q", "x", "p", "o", "m", "s")


def best_size_url(photo: dict) -> str:
    orig = photo.get("orig_photo") or {}
    if orig.get("url"):
        return orig["url"]

    sizes = {s.get("type"): s for s in photo.get("sizes") or []}
    for key in SIZE_PRIORITY:
        if key in sizes and sizes[key].get("url"):
            return sizes[key]["url"]

    widest = max(photo.get("sizes") or [], key=lambda s: s.get("width", 0), default=None)
    return widest.get("url", "") if widest else ""


def collect_photo(photo: dict, source: str) -> dict:
    from datetime import datetime

    url = best_size_url(photo)
    if not url:
        return {}

    taken = None
    if photo.get("date"):
        taken = datetime.fromtimestamp(int(photo["date"])).strftime("%d.%m.%Y")

    owner, pid = photo.get("owner_id"), photo.get("id")
    return {
        "url": url,
        "Источник": source,
        "Дата загрузки": taken,
        "Подпись": (photo.get("text") or "").strip() or None,
        "Ссылка": f"https://vk.com/photo{owner}_{pid}" if owner and pid else None,
    }


def get_wall_photos(uid: str, limit: int = 50) -> list:
    photos, seen = [], set()

    def add(photo: dict, source: str) -> None:
        marker = (photo.get("owner_id"), photo.get("id"))
        if marker in seen:
            return
        record = collect_photo(photo, source)
        if record:
            seen.add(marker)
            photos.append(record)

    wall = vk_call("wall.get", {"owner_id": uid, "count": 100})
    for post in wall.get("response", {}).get("items", []):
        for att in post.get("attachments") or []:
            if att.get("type") == "photo":
                add(att["photo"], "запись на стене")
        for repost in post.get("copy_history") or []:
            for att in repost.get("attachments") or []:
                if att.get("type") == "photo":
                    add(att["photo"], "репост")

    for album, label in (("wall", "фото на стене"), ("profile", "фото профиля")):
        data = vk_call("photos.get", {
            "owner_id": uid, "album_id": album, "count": 100,
            "photo_sizes": 1, "rev": 1,
        })
        for photo in data.get("response", {}).get("items", []):
            add(photo, label)

    return photos[:limit]


def print_profile(profile: dict) -> None:
    print(f"Профиль ВК: {profile.get('first_name', '')} {profile.get('last_name', '')} (id{profile.get('id')})")

    occupation = None
    if profile.get("occupation"):
        occ = profile["occupation"]
        text = occ.get("name", "")
        if occ.get("type") == "work" and occ.get("group_id"):
            text += f" (https://vk.com/club{occ['group_id']})"
        if occ.get("type") == "university":
            text = f"ВУЗ: {occ.get('name', '')} (факультет {occ.get('faculty_name', '')})"
        occupation = text

    last_seen = None
    if profile.get("last_seen", {}).get("time"):
        from datetime import datetime
        last_seen = datetime.fromtimestamp(int(profile["last_seen"]["time"])).strftime("%d.%m.%Y %H:%M")

    data = {
        "Доменное имя": profile.get("domain"),
        "Никнейм": profile.get("nickname"),
        "Девичья фамилия": profile.get("maiden_name"),
        "Пол": SEX.get(profile.get("sex", 0)),
        "Дата рождения": format_date(profile["bdate"]) if profile.get("bdate") else None,
        "Город": profile["city"].get("title", "") if profile.get("city") else None,
        "Страна": profile["country"].get("title", "") if profile.get("country") else None,
        "Родной город": profile.get("home_town"),
        "Статус": profile.get("status"),
        "О себе": profile.get("about"),
        "Был(а) в сети": last_seen,
        "Онлайн": "да" if profile.get("online") else "нет",
        "Подписчики": profile.get("followers_count"),
        "Семейное положение": RELATION.get(profile.get("relation", 0)),
        "Университеты": profile.get("universities"),
        "Школы": profile.get("schools"),
        "Деятельность": occupation,
        "Образование": profile.get("education"),
        "Контактный телефон": profile.get("contacts", {}).get("mobile_phone") or profile.get("contacts", {}).get("home_phone"),
        "Сайт": profile.get("site"),
        "Фото": profile.get("photo_max"),
    }

    print_tree({k: v for k, v in data.items() if v not in (None, "", [], {})})


def format_education(item: dict) -> str:
    name = item.get("name") or item.get("title") or ""
    parts = [p for p in (name, item.get("faculty_name"), item.get("chair_name")) if p]
    text = ", ".join(parts)

    year_from = item.get("year_from")
    year_to = item.get("year_to")
    graduation = item.get("graduation") or item.get("year_graduated")

    if year_from and year_to:
        text += f" ({year_from}—{year_to})"
    elif graduation:
        text += f", выпуск {graduation}"

    if item.get("speciality"):
        text += f", специальность: {item['speciality']}"
    return text.strip(" ,")


def format_occupation(occupation: dict) -> str:
    name = occupation.get("name", "")
    kind = occupation.get("type")

    if kind == "university":
        text = f"учёба, {name}"
        if occupation.get("graduate_year"):
            text += f", выпуск {occupation['graduate_year']}"
        return text
    if kind == "school":
        return f"школа, {name}"
    if kind == "work":
        text = f"работа, {name}"
        if occupation.get("group_id"):
            text += f" (https://vk.com/club{occupation['group_id']})"
        return text
    return name


def humanize_profile(profile: dict, photos: list = None) -> dict:
    from datetime import datetime

    contacts = profile.get("contacts") or {}
    personal = profile.get("personal") or {}
    city = profile.get("city") or {}
    country = profile.get("country") or {}
    last_seen = profile.get("last_seen") or {}

    seen_at = None
    if last_seen.get("time"):
        seen_at = datetime.fromtimestamp(int(last_seen["time"])).strftime("%d.%m.%Y в %H:%M")
        platform = PLATFORMS.get(last_seen.get("platform"))
        if platform:
            seen_at += f", {platform}"

    langs = personal.get("langs")
    if isinstance(langs, list):
        langs = ", ".join(str(lang) for lang in langs) or None

    result = {
        "Фамилия, имя": f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip(),
        "Девичья фамилия": profile.get("maiden_name"),
        "Никнейм": profile.get("nickname"),
        "Идентификатор": f"id{profile['id']}" if profile.get("id") else None,
        "Адрес страницы": f"https://vk.com/{profile.get('domain') or 'id' + str(profile.get('id', ''))}",
        "Пол": SEX.get(profile["sex"]) if profile.get("sex") in (1, 2) else None,
        "Дата рождения": format_date(profile["bdate"]) if profile.get("bdate") else None,
        "Семейное положение": RELATION.get(profile.get("relation")),
        "Город": city.get("title"),
        "Страна": country.get("title"),
        "Родной город": profile.get("home_town"),
        "Языки": langs,
        "Статус": profile.get("status"),
        "О себе": profile.get("about"),
        "Деятельность": format_occupation(profile["occupation"]) if profile.get("occupation") else None,
        "Высшее образование": [format_education(u) for u in profile.get("universities") or []],
        "Школы": [format_education(s) for s in profile.get("schools") or []],
        "Телефон": contacts.get("mobile_phone") or contacts.get("home_phone"),
        "Личный сайт": profile.get("site"),
        "Подписчиков": profile.get("followers_count"),
        "Сейчас в сети": "да" if profile.get("online") else "нет",
        "Последний визит": seen_at,
        "Фотография": profile.get("photo_max"),
        "Фотоматериалы": photos or [],
    }

    return {k: v for k, v in result.items() if v not in (None, "", [], {})}


def offer_report(profile: dict) -> None:
    from Utils.html_report import save_html, save_result_data

    name = f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip()
    title = f"Профиль ВК: {name} (id{profile.get('id')})"

    photos = []
    try:
        print("\nСбор фотографий со стены...")
        photos = get_wall_photos(str(profile.get("id")))
        print(f"Найдено фотографий: {len(photos)}")
    except Exception as e:
        print(f"Не удалось получить фотографии: {e}")

    data = humanize_profile(profile, photos)
    save_result_data(title, data)

    answer = input("\nСформировать HTML-отчёт? (y/n): ").strip().lower()
    if answer not in ("y", "д", "yes", "да"):
        return

    try:
        print(f"Отчёт сохранён: {save_html(title, data)}")
    except Exception as e:
        print(f"Ошибка при сохранении отчёта: {e}")


def run():
    if not VK_API:
        print("VK_API ключ не задан в .env")
        input("\nНажмите Enter для продолжения...")
        return

    query = input("Введите ID, короткое имя или ФИО для поиска: ").strip()
    if not query:
        print("Запрос не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        if re.fullmatch(r"id\d+", query.lower()):
            uid = query.lower()[2:]
        elif query.isdigit():
            uid = query
        elif re.fullmatch(r"[a-z0-9_.]+", query.lower()):
            uid = query
        else:
            data = search_users(query)
            error = data.get("error", {}).get("error_msg")
            if error:
                if data.get("error", {}).get("error_code") == 28:
                    print("Поиск по ФИО недоступен с сервисным ключом (нужен user-токен).")
                    print("Введите ID или короткое имя профиля (например: id1 или durov)")
                else:
                    print(f"Ошибка API: {error}")
                input("\nНажмите Enter для продолжения...")
                return

            items = data.get("response", {}).get("items", [])
            if not items:
                print("Пользователи не найдены")
                input("\nНажмите Enter для продолжения...")
                return

            print(f"Результаты поиска по запросу: {query}")
            for i, item in enumerate(items, 1):
                if item.get("is_closed") and not item.get("can_access_closed"):
                    label = f"{i}. {item.get('first_name', '')} {item.get('last_name', '')} (закрыт)"
                else:
                    label = f"{i}. {item.get('first_name', '')} {item.get('last_name', '')} (id{item.get('id')})"
                if item.get("city"):
                    label += f", {item['city'].get('title', '')}"
                print(f"  {label}")
            choice = input("\nВведите номер профиля для детального просмотра (или Enter — выход): ").strip()
            if not choice.isdigit() or int(choice) < 1 or int(choice) > len(items):
                return
            profile = items[int(choice) - 1]
            if profile.get("is_closed") and not profile.get("can_access_closed"):
                print("Профиль закрыт — детальная информация недоступна")
                input("\nНажмите Enter для продолжения...")
                return
            print_profile(profile)
            offer_report(profile)
            input("\nНажмите Enter для продолжения...")
            return

        data = get_profile(uid)
        error = data.get("error", {}).get("error_msg")
        if error:
            print(f"Ошибка API: {error}")
            input("\nНажмите Enter для продолжения...")
            return

        items = data.get("response", [])
        if not items:
            print("Пользователь не найден")
            input("\nНажмите Enter для продолжения...")
            return

        profile = items[0]
        if profile.get("is_closed") and not profile.get("can_access_closed"):
            print("Профиль закрыт — доступна только базовая информация")
            print(f"Имя: {profile.get('first_name', '')} {profile.get('last_name', '')}")
            print(f"ID: {profile.get('id')}")
            input("\nНажмите Enter для продолжения...")
            return

        print_profile(profile)
        offer_report(profile)
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
