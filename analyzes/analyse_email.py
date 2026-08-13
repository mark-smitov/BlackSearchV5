import dns.resolver
import json
import os
import re
import socket
from datetime import datetime

import requests
from dotenv import load_dotenv

from Utils.tree import print_tree

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

NINJAS_API_KEY = os.getenv("NINJAS_MAIL_API", "")

DISPOSABLE_DOMAINS = [
    "tempmail.com", "throwaway.email", "guerrillamail.com", "mailinator.com",
    "yopmail.com", "trashmail.com", "sharklasers.com", "guerrillamailblock.com",
    "grr.la", "dispostable.com", "10minutemail.com", "temp-mail.org",
    "fakeinbox.com", "tempail.com", "tempr.email", "temp-mail.io",
    "discard.email", "discardmail.com", "maildrop.cc", "mailexpire.com",
    "mailnesia.com", "mailnull.com", "mailscrap.com", "mailshell.com",
    "mailsiphon.com", "mailslurp.com", "mailtome.de", "mailtothis.com",
    "mailtrash.net", "mailtv.net", "mailtv.tv", "mailzilla.com",
    "mailtoyou.de", "makemetheking.com", "manifestgenerator.com",
    "manybrain.com", "mbx.cc", "mega.zik.dj", "meinspamschutz.de",
    "meltmail.com", "messagebeamer.de", "mezimages.net", "mfsa.ru",
    "mierdamail.com", "migmail.pl", "migumail.com", "mindless.com",
    "missionmode.com", "mistake.co.uk", "misterpinball.de",
    "mmmmail.com", "moakt.com", "mobi.web.id", "mobileguru.co.za",
    "mohmal.com", "moncourrier.fr", "monemail.fr", "monmail.fr",
    "monumentmail.com", "msa.minsmail.com", "mt2015.com",
    "mx0.wwwnew.eu", "my10minutemail.com", "myalias.pw",
    "mycard.net.ua", "mycleaninbox.net", "myemailboxy.com",
    "mymail-in.net", "mymailoasis.com", "mymailuk.co.uk",
    "mymailoasis.com", "mynetstore.de", "mypacks.net",
    "mypartyclip.de", "myphantom.com", "mysamp.de", "myspaceinc.com",
    "myspaceinc.net", "myspaceinc.org", "myspacepimpedup.com",
    "mytemp.email", "mytempemail.com", "mytempmail.com",
    "mythrowaway.email", "mytempmail.com", "mytemp.email",
    "mytempemail.com", "mytempmail.com", "mytemp.email",
    "mytempemail.com", "mytempmail.com", "mytemp.email",
]

KNOWN_BREACH_SOURCES = [
    "adobe", "linkedin", "dropbox", "facebook", "twitter", "instagram",
    "tumblr", "yahoo", "gmail", "hotmail", "outlook", "live.com",
    "pinterest", "trello", "lastfm", "dailymotion", "vk.com",
    "snapchat", "twitch", "wordpress", "phpbb", "myspace",
    "badoo", "foursquare", "soundcloud", "canva", "dubsmash",
    "zoho", "hubspot", "slack", "discord", "gitlab", "github",
]


def validate_email_format(email: str) -> dict:
    result = {"source": "format_validation"}
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    result["valid_format"] = bool(re.match(pattern, email))

    if result["valid_format"]:
        parts = email.split("@")
        result["local_part"] = parts[0]
        result["domain"] = parts[1]
        result["domain_length"] = len(parts[1])
        result["local_length"] = len(parts[0])
    else:
        result["error"] = "неверный формат email"

    return result


def check_mx_records(domain: str) -> dict:
    result = {"source": "mx_records"}
    mx_records = []

    try:
        answers = dns.resolver.resolve(domain, "MX")
        for rdata in answers:
            mx_records.append({
                "priority": rdata.preference,
                "exchange": str(rdata.exchange).rstrip("."),
            })
        result["records"] = sorted(mx_records, key=lambda x: x["priority"])
        result["total"] = len(mx_records)
        result["exists"] = True
    except dns.resolver.NoAnswer:
        result["records"] = []
        result["total"] = 0
        result["exists"] = False
        result["error"] = "MX записи не найдены"
    except dns.resolver.NXDOMAIN:
        result["records"] = []
        result["total"] = 0
        result["exists"] = False
        result["error"] = "домен не существует"
    except Exception as e:
        result["records"] = []
        result["total"] = 0
        result["exists"] = False
        result["error"] = str(e)

    return result


def check_smtp_exists(email: str, domain: str) -> dict:
    result = {"source": "smtp_check"}

    try:
        answers = dns.resolver.resolve(domain, "MX")
        mx_host = str(answers[0].exchange).rstrip(".")
        mx_ip = socket.gethostbyname(mx_host)

        result["mx_host"] = mx_host
        result["mx_ip"] = mx_ip
        result["note"] = "SMTP RCPT TO проверка (базовая)"
        result["status"] = "requires_manual_verification"
    except Exception as e:
        result["error"] = str(e)
        result["mx_host"] = None
        result["mx_ip"] = None

    return result


def check_disposable(domain: str) -> dict:
    result = {"source": "disposable_check"}
    result["is_disposable"] = domain.lower() in DISPOSABLE_DOMAINS
    result["domain"] = domain

    if result["is_disposable"]:
        result["risk"] = "HIGH"
        result["note"] = "Обнаружен временный/одноразовый email сервис"
    else:
        result["risk"] = "LOW"

    return result


def check_free_provider(domain: str) -> dict:
    result = {"source": "free_provider_check"}
    free_providers = {
        "gmail.com": "Google Gmail",
        "yahoo.com": "Yahoo Mail",
        "outlook.com": "Microsoft Outlook",
        "hotmail.com": "Microsoft Hotmail",
        "live.com": "Microsoft Live",
        "aol.com": "AOL Mail",
        "icloud.com": "Apple iCloud",
        "mail.ru": "Mail.ru",
        "yandex.ru": "Yandex Mail",
        "yandex.com": "Yandex Mail",
        "rambler.ru": "Rambler Mail",
        "protonmail.com": "ProtonMail",
        "proton.me": "ProtonMail",
        "zoho.com": "Zoho Mail",
        "gmx.com": "GMX Mail",
        "fastmail.com": "Fastmail",
        "tutanota.com": "Tutanota",
        "tuta.io": "Tutanota",
        "hey.com": "HEY Email",
        "pm.me": "ProtonMail",
        "cock.li": "Cock.li",
        "airmail.cc": "Airmail",
        "xfinity.com": "Comcast Xfinity",
        "verizon.net": "Verizon",
        "att.net": "AT&T",
        "sbcglobal.net": "SBC Global",
        "comcast.net": "Comcast",
        "charter.net": "Charter",
    }

    result["is_free"] = domain.lower() in free_providers
    result["provider"] = free_providers.get(domain.lower(), "Unknown")
    result["domain"] = domain

    return result


def check_domain_reputation(domain: str) -> dict:
    result = {"source": "domain_reputation"}

    try:
        answers = dns.resolver.resolve(domain, "A")
        ips = [str(rdata) for rdata in answers]
        result["ips"] = ips
        result["has_a_record"] = True
    except Exception:
        result["ips"] = []
        result["has_a_record"] = False

    try:
        answers = dns.resolver.resolve(domain, "TXT")
        txt_records = [str(rdata) for rdata in answers]
        result["txt_records"] = txt_records[:10]

        result["has_spf"] = any("v=spf1" in txt for txt in txt_records)
        result["has_dmarc"] = False
        result["has_dkim"] = False
    except Exception:
        result["txt_records"] = []
        result["has_spf"] = False

    try:
        answers = dns.resolver.resolve(f"_dmarc.{domain}", "TXT")
        dmarc_records = [str(rdata) for rdata in answers]
        result["has_dmarc"] = len(dmarc_records) > 0
        result["dmarc_records"] = dmarc_records
    except Exception:
        result["has_dmarc"] = False
        result["dmarc_records"] = []

    return result


def query_ninjas_email(email: str) -> dict:
    result = {"source": "ninjas_email_validation"}

    if not NINJAS_API_KEY:
        result["error"] = "NINJAS_MAIL_API ключ не задан в .env"
        result["note"] = "Получите ключ: https://api-ninjas.com/"
        return result

    url = "https://api.api-ninjas.com/v1/emailvalidation"
    headers = {"X-Api-Key": NINJAS_API_KEY}
    params = {"email": email}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        result["is_valid"] = data.get("is_valid", None)
        result["is_disposable"] = data.get("is_disposable_email", None)
        result["is_free_provider"] = data.get("is_free_provider", None)
        result["is_webmail"] = data.get("is_webmail", None)
        result["is_catch_all"] = data.get("is_catch_all", None)
        result["is_suppressed"] = data.get("is_suppressed", None)
        result["mx_found"] = data.get("mx_found", None)
        result["smtp_check"] = data.get("smtp_check", None)
        result["deliverable"] = data.get("deliverable", None)
        result["score"] = data.get("score", None)
        result["domain"] = data.get("domain", None)
        result["provider"] = data.get("provider", None)

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_leakcheck(email: str) -> dict:
    result = {"source": "leakcheck"}

    url = f"https://leakcheck.io/api/public?check={email}"

    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        resp_data = resp.json()

        if resp_data.get("success"):
            result["found"] = resp_data.get("found", False)
            result["breaches"] = resp_data.get("breaches", [])
            result["total_breaches"] = len(result["breaches"])

            if result["breaches"]:
                sources = []
                for breach in result["breaches"]:
                    sources.append(breach.get("name", "unknown"))
                result["breach_sources"] = sources

                result["oldest_breach"] = min(
                    [b.get("date", "9999") for b in result["breaches"]],
                    default="unknown"
                )
                result["newest_breach"] = max(
                    [b.get("date", "0000") for b in result["breaches"]],
                    default="unknown"
                )
        else:
            result["error"] = resp_data.get("message", "неизвестная ошибка")
            result["found"] = False
            result["breaches"] = []

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def analyze_email_headers(email: str) -> dict:
    result = {"source": "email_analysis"}
    domain = email.split("@")[1] if "@" in email else ""

    result["email"] = email
    result["domain"] = domain
    result["analysis_time"] = datetime.now().isoformat()

    format_check = validate_email_format(email)
    result["format_valid"] = format_check.get("valid_format", False)

    if not result["format_valid"]:
        result["error"] = "неверный формат email, дальнейший анализ невозможен"
        return result

    mx_check = check_mx_records(domain)
    result["mx_records"] = mx_check

    disposable_check = check_disposable(domain)
    result["disposable"] = disposable_check

    free_check = check_free_provider(domain)
    result["free_provider"] = free_check

    reputation_check = check_domain_reputation(domain)
    result["domain_reputation"] = reputation_check

    ninjas_check = query_ninjas_email(email)
    result["ninjas_validation"] = ninjas_check

    leakcheck_result = query_leakcheck(email)
    result["leakcheck"] = leakcheck_result

    smtp_check = check_smtp_exists(email, domain)
    result["smtp_check"] = smtp_check

    risk_score = 0
    if disposable_check.get("is_disposable"):
        risk_score += 30
    if not mx_check.get("exists"):
        risk_score += 25
    if not reputation_check.get("has_a_record"):
        risk_score += 20
    if leakcheck_result.get("found"):
        risk_score += min(leakcheck_result.get("total_breaches", 0) * 5, 25)
    if ninjas_check.get("smtp_check") is False:
        risk_score += 15

    result["risk_assessment"] = {
        "score": min(risk_score, 100),
        "level": "CRITICAL" if risk_score >= 70 else "HIGH" if risk_score >= 40 else "MEDIUM" if risk_score >= 20 else "LOW",
        "factors": []
    }

    if disposable_check.get("is_disposable"):
        result["risk_assessment"]["factors"].append("Одноразовый email")
    if not mx_check.get("exists"):
        result["risk_assessment"]["factors"].append("Нет MX записей")
    if leakcheck_result.get("found"):
        result["risk_assessment"]["factors"].append(f"Найден в {leakcheck_result.get('total_breaches', 0)} утечках")
    if ninjas_check.get("smtp_check") is False:
        result["risk_assessment"]["factors"].append("SMTP проверка не пройдена")

    return result


def run():
    raw_input = input("Введите email адрес: ").strip()
    if not raw_input:
        print(json.dumps({"error": "email не может быть пустым"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    email = raw_input.lower().strip()

    if "@" not in email or "." not in email.split("@")[1]:
        print(json.dumps({"error": "неверный формат email"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    output = analyze_email_headers(email)
    print_tree(output)

    from Utils.html_report import save_result_data
    save_result_data(f"Анализ e-mail: {email}", output)

    input("\n  Нажмите Enter для продолжения...")
