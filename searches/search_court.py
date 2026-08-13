import re

import requests
from bs4 import BeautifulSoup

from Utils.tree import add_node

BASE_URL = "https://xn--90afdbaav0bd1afy6eub5d.xn--p1ai"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
}


def get_token(session: requests.Session) -> str:
    resp = session.get(BASE_URL + "/", headers=HEADERS, timeout=20)
    resp.raise_for_status()
    match = re.search(r'name="simpleSearch\[_token\]"[^>]*value="([^"]+)"', resp.text)
    if not match:
        raise RuntimeError("Не удалось получить токен поиска")
    return match.group(1)


def search_cases(session: requests.Session, name: str) -> list:
    token = get_token(session)
    data = {
        "simpleSearch[content]": "",
        "simpleSearch[case_number]": "",
        "simpleSearch[person_info][0][person]": name,
        "simpleSearch[person_info][0][person_status]": "",
        "simpleSearch[case_vid]": "",
        "simpleSearch[case_stage]": "",
        "simpleSearch[search]": "",
        "simpleSearch[_token]": token,
    }
    resp = session.post(BASE_URL + "/simple_filter", data=data, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    return resp.text


def parse_page(html_text: str) -> list:
    soup = BeautifulSoup(html_text, "html.parser")
    results = []

    for table in soup.find_all("table", class_="table-bordered"):
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue

        head = rows[0]
        cells = head.find_all("td")
        if len(cells) < 2:
            continue

        court = cells[0].get_text(strip=True)
        link_tag = cells[1].find("a")
        case_number = cells[1].get_text(strip=True) or None
        case_url = None
        if link_tag and link_tag.get("href"):
            case_url = BASE_URL + link_tag["href"]

        info = rows[1]
        info_cells = info.find_all("td")
        dates = info_cells[0].get_text(" ", strip=True) if info_cells else ""
        persons = info_cells[1].get_text("\n", strip=True).splitlines() if len(info_cells) > 1 else []
        persons = [p for p in persons if p.strip()]

        results.append({
            "Суд": court,
            "Номер дела": case_number,
            "Ссылка": case_url,
            "Информация": dates,
            "Участники": persons,
        })

    return results


def fetch_page(session: requests.Session, page: int) -> str:
    resp = session.get(BASE_URL + "/search", params={"page": page}, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.text


def parse_count(html_text: str) -> str:
    soup = BeautifulSoup(html_text, "html.parser")
    count = soup.find("div", class_="count")
    if not count:
        return ""
    return count.get_text(" ", strip=True)


def get_case_details(session: requests.Session, case_url: str) -> dict:
    resp = session.get(case_url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    text = soup.get_text("\n", strip=True)
    lines = [l for l in text.splitlines() if l.strip()]

    details = {}
    keys = ("Номер дела:", "УИН:", "Дата начала:", "Дата рассмотрения:", "Суд:", "Судья:", "Категория:")
    for i, line in enumerate(lines):
        for prefix in keys:
            if line == prefix and i + 1 < len(lines):
                value = lines[i + 1]
                if value != ":":
                    details[prefix[:-1]] = value

    sides = []
    for i, line in enumerate(lines):
        if line in ("ИСТЕЦ", "ОТВЕТЧИК", "ЗАЯВИТЕЛЬ", "ЗАИНТЕРЕСОВАННОЕ ЛИЦО", "ТРЕТЬЕ ЛИЦО", "ДОЛЖНИК", "ВЗЫСКАТЕЛЬ", "ПРОКУРОР"):
            if i + 1 < len(lines):
                sides.append(f"{line}: {lines[i + 1]}")
    if sides:
        details["Стороны"] = sides

    movement = []
    in_movement = False
    for line in lines:
        if line == "Движение дела":
            in_movement = True
            continue
        if in_movement:
            if line in ("Наименование события", "Результат события", "Основания", "Дата"):
                continue
            if line == "Назад к списку":
                break
            movement.append(line)
    if movement:
        details["Движение дела"] = movement
    return details


def run():
    name = input("Введите ФИО для поиска судебных дел: ").strip()
    if not name:
        print("Запрос не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    session = requests.Session()

    try:
        print("Поиск...")
        html_text = search_cases(session, name)
        total = parse_count(html_text)
        if total:
            print(total)

        page = 1
        cases = parse_page(html_text)
        if not cases:
            print("Дела не найдены")
            input("\nНажмите Enter для продолжения...")
            return

        print(f"Судебные дела: {name}")
        add_node("Дела", cases)

        while True:
            answer = input("\nПоказать следующую страницу? (y/n): ").strip().lower()
            if answer not in ("y", "д", "yes", "да"):
                break
            page += 1
            print(f"\nСтраница {page}...")
            next_html = fetch_page(session, page)
            next_cases = parse_page(next_html)
            if not next_cases:
                print("Дела не найдены")
                break
            print(f"Судебные дела: {name} — страница {page}")
            add_node("Дела", next_cases)

        answer = input("\nПоказать детали дела? (номер, например 1): ").strip()
        if answer.isdigit():
            idx = int(answer)
            if 1 <= idx <= len(cases):
                case = cases[idx - 1]
                if case["Ссылка"]:
                    print("\nЗагрузка деталей дела...")
                    details = get_case_details(session, case["Ссылка"])
                    print(f"Дело: {case['Номер дела']}")
                    add_node("Детали", details)
                else:
                    print("Ссылка на дело отсутствует")

        from Utils.html_report import save_result_data
        save_result_data(f"Поиск судебных дел: {name}", {
            "всего": total,
            "дела": cases,
        })
    except Exception as e:
        print(f"Ошибка: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
