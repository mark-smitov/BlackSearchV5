import re
import time

import requests

from Utils.tree import add_node

BRAVE_URL = "https://search.brave.com/search"
MOJEEK_URL = "https://www.mojeek.com/search"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9,ru;q=0.8",
}

DORK_TEMPLATES = [
    "site:{domain} intitle:index of",
    "site:{domain} inurl:admin",
    "site:{domain} inurl:login",
    "site:{domain} inurl:config",
    "site:{domain} inurl:backup",
    "site:{domain} inurl:upload",
    "site:{domain} inurl:download",
    "site:{domain} inurl:password",
    "site:{domain} filetype:sql",
    "site:{domain} filetype:env",
    "site:{domain} filetype:log",
    "site:{domain} filetype:bak",
    "site:{domain} filetype:ini",
    "site:{domain} filetype:conf",
    "site:{domain} filetype:xlsx password",
    "site:{domain} filetype:pdf password",
    "site:{domain} intext:password",
    "site:{domain} intext:api_key",
    "site:{domain} intext:secret_key",
    "site:{domain} intitle:phpinfo",
    "site:{domain} ext:php inurl:php?file",
    "site:{domain} inurl:phpmyadmin",
    "site:{domain} inurl:wp-admin",
    "site:{domain} inurl:search.php?q=",
    "site:{domain} inurl:admin/login",
    "site:{domain} intitle:admin",
    "site:{domain} intitle:login",
    "site:{domain} intitle:404 not found",
    "site:{domain} intext:root@localhost",
    "site:{domain} intext:mailto:",
]


def search_google(query, count):
    from googlesearch import search as google_search

    return [url for url in google_search(query, num_results=count, sleep_interval=2) if url]


def search_brave(query, count, attempts=3):
    last_error = None
    for attempt in range(attempts):
        try:
            r = requests.get(BRAVE_URL, params={"q": query}, headers=HEADERS, timeout=25)
            if r.status_code == 429:
                last_error = "Brave ограничивает частоту запросов (429)"
                time.sleep(6 * (attempt + 1))
                continue
            r.raise_for_status()
            text = r.text
            results = []
            seen = set()
            for m in re.finditer(r'<div class="snippet[^"]*"[^>]*>.*?<a href="(https?://[^"]+)"[^>]*>.*?title="([^"]*)"', text, re.S):
                url, title = m.group(1), m.group(2)
                if url not in seen:
                    seen.add(url)
                    results.append((url, title))
                if len(results) >= count:
                    break
            return results
        except requests.HTTPError as e:
            last_error = str(e)
            time.sleep(4 * (attempt + 1))
        except requests.RequestException as e:
            last_error = str(e)
            break
    if last_error:
        raise RuntimeError(last_error)
    return []


def search_mojeek(query, count):
    r = requests.get(MOJEEK_URL, params={"q": query}, headers=HEADERS, timeout=25)
    r.raise_for_status()
    text = r.text
    results = []
    seen = set()
    for m in re.finditer(r'<li class="r\d+">.*?<a class="title"[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', text, re.S):
        url, title = m.group(1), m.group(2)
        if url not in seen:
            seen.add(url)
            results.append((url, re.sub(r"<[^>]+>", "", title).strip()))
        if len(results) >= count:
            break
    return results


def search_one(query, count):
    engines = [
        ("googlesearch", search_google),
        ("brave", lambda q, n: [url for url, _ in search_brave(q, n)]),
        ("mojeek", lambda q, n: [url for url, _ in search_mojeek(q, n)]),
    ]
    for name, func in engines:
        try:
            urls = func(query, count)
            if urls:
                return urls, name
        except Exception:
            continue
        print(f"    {name}: нет результатов, пробую следующий движок...")
        time.sleep(3)
    return [], ""


def generate_dorks(domain):
    domain = domain.strip().strip("/")
    domain = re.sub(r"^https?://", "", domain)
    domain = domain.split("/")[0].strip()
    if not domain or " " in domain or not "." in domain:
        return None
    return [t.format(domain=domain) for t in DORK_TEMPLATES]


def run():
    print("  1 - Ввести свой Dork запрос")
    print("  2 - Сгенерировать Dorks для домена")
    mode = input("Выбор (1/2, по умолчанию 2): ").strip()

    count_raw = input("Результатов на запрос (по умолчанию 5): ").strip()
    count = 5
    if count_raw.isdigit() and 1 <= int(count_raw) <= 20:
        count = int(count_raw)

    queries = []
    source_label = ""
    if mode == "1":
        query = input("Введите Google Dork запрос: ").strip()
        if not query:
            print("Запрос не может быть пустым")
            input("\nНажмите Enter для продолжения...")
            return
        queries = [query]
        source_label = query
    else:
        domain = input("Введите домен (например, example.com): ").strip()
        queries = generate_dorks(domain)
        if not queries:
            print("Некорректный домен")
            input("\nНажмите Enter для продолжения...")
            return
        source_label = f"Dorks для домена {domain}"
        print(f"\nСгенерировано {len(queries)} Dork запросов:")
        for i, q in enumerate(queries, 1):
            print(f"  {i}. {q}")

        skip = input("\nИскать по всем запросам? (y/n, по умолчанию y): ").strip().lower()
        if skip not in ("y", "д", "yes", "да", ""):
            sel = input("Номера запросов через запятую: ").strip()
            try:
                nums = {int(x) for x in re.split(r"[,\s;]+", sel) if x}
                queries = [q for i, q in enumerate(queries, 1) if i in nums]
            except ValueError:
                print("Некорректный ввод, ищу по всем")
            if not queries:
                print("Не выбрано ни одного запроса")
                input("\nНажмите Enter для продолжения...")
                return

    all_results = {}
    engine_by_dork = {}
    print()
    for i, query in enumerate(queries, 1):
        print(f"[{i}/{len(queries)}] {query}")
        urls, engine = search_one(query, count)
        if urls:
            all_results[query] = urls
            engine_by_dork[query] = engine
            time.sleep(3)
        else:
            print("    результатов не найдено")

    if not all_results:
        print("\nНичего не найдено ни по одному запросу")
        input("\nНажмите Enter для продолжения...")
        return

    print(f"Поиск: {source_label}")
    add_node("Результаты", {
        query: {"движок": engine_by_dork.get(query, ""), "URL": urls}
        for query, urls in all_results.items()
    })

    from Utils.html_report import save_result_data
    save_result_data(f"Google-поиск: {source_label}", {
        "запрос": source_label,
        "результаты": all_results,
        "поисковые системы": engine_by_dork,
    })

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
