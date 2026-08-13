import re
import time

import requests

from Utils.tree import add_node

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
}


def normalize_domain(domain: str) -> str:
    domain = domain.strip().lower()
    domain = re.sub(r"^https?://", "", domain)
    domain = re.sub(r"^www\.", "", domain)
    domain = re.split(r"[/?#]", domain)[0]
    return domain


def search_rapiddns(domain: str, attempts: int = 3) -> list:
    url = f"https://rapiddns.io/subdomain/{domain}?full=1"
    pattern = re.compile(r"<td>([\w.-]+\.%s)</td>" % re.escape(domain))
    for attempt in range(attempts):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=25)
            resp.raise_for_status()
            return list(dict.fromkeys(pattern.findall(resp.text)))
        except Exception as e:
            if attempt == attempts - 1:
                raise
            time.sleep(4 * (attempt + 1))


def search_hackertarget(domain: str, attempts: int = 3) -> list:
    url = "https://api.hackertarget.com/hostsearch/"
    for attempt in range(attempts):
        try:
            resp = requests.get(url, params={"q": domain}, headers=HEADERS, timeout=25)
            resp.raise_for_status()
            subdomains = []
            for line in resp.text.strip().splitlines():
                if "," not in line:
                    continue
                name, ip = line.split(",", 1)
                name = name.strip().lower()
                ip = ip.strip()
                if name.endswith(f".{domain}") or name == domain:
                    subdomains.append({"Поддомен": name, "IP": ip})
            return subdomains
        except Exception as e:
            if attempt == attempts - 1:
                raise
            time.sleep(4 * (attempt + 1))


def search_crtsh(domain: str) -> list:
    url = "https://crt.sh/"
    resp = requests.get(url, params={"q": f"%25.{domain}", "output": "json"}, headers=HEADERS, timeout=40)
    resp.raise_for_status()
    data = resp.json()
    subdomains = []
    for entry in data:
        for name in entry.get("name_value", "").splitlines():
            name = name.strip().lower()
            if name.startswith("*."):
                name = name[2:]
            if name.endswith(f".{domain}") or name == domain:
                subdomains.append({"Поддомен": name, "Дополнительно": entry.get("common_name", "")})
    return subdomains


def run():
    domain = input("Введите домен (например: github.com): ").strip()
    if not domain:
        print("Домен не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    domain = normalize_domain(domain)
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,}", domain):
        print("Некорректный домен")
        input("\nНажмите Enter для продолжения...")
        return

    found = {}
    errors = []

    print("rapiddns.io...")
    try:
        for sub in search_rapiddns(domain):
            found.setdefault(sub, {})
    except Exception as e:
        errors.append(f"rapiddns.io: {e}")

    print("hackertarget.com...")
    try:
        for item in search_hackertarget(domain):
            found.setdefault(item["Поддомен"], {}).setdefault("IP", item["IP"])
    except Exception as e:
        errors.append(f"hackertarget.com: {e}")

    print("crt.sh...")
    try:
        for item in search_crtsh(domain):
            found.setdefault(item["Поддомен"], {})
    except Exception as e:
        errors.append(f"crt.sh: {e}")

    for err in errors:
        print(f"Ошибка: {err}")

    if not found:
        print("Поддомены не найдены")
        input("\nНажмите Enter для продолжения...")
        return

    print(f"Поддомены: {domain} ({len(found)})")
    add_node("Поддомены", [
        {"Поддомен": sub, "IP": found[sub].get("IP")}
        for sub in sorted(found)
    ])

    from Utils.html_report import save_result_data
    save_result_data(f"Поиск поддоменов: {domain}", {
        "поддомены": [{"домен": sub, **found[sub]} for sub in sorted(found)],
        "ошибки": errors,
    })

    answer = input("\nСохранить список поддоменов в файл? (y/n): ").strip().lower()
    if answer in ("y", "д", "yes", "да"):
        try:
            filename = f"subdomains_{domain.replace('.', '_')}.txt"
            with open(filename, "w", encoding="utf-8") as f:
                for sub in sorted(found):
                    f.write(sub + "\n")
            print(f"Сохранено: {filename}")
        except Exception as e:
            print(f"Ошибка при сохранении: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
