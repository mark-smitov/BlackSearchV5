import ipaddress
import json
import os

import requests
from dotenv import load_dotenv

from Utils.tree import print_tree

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

VT_KEY = os.getenv("VIRUS_TOTAL", "")
DADATA_TOKEN = os.getenv("DADATA_API", "")
ABUSEPDB_KEY = os.getenv("ABUSEPDB_API", "")
IPGEO_KEY = os.getenv("ipgeolocation.io", "")
IPINFO_KEY = os.getenv("IPINFO_LITE", "")


def validate_ip(ip: str) -> bool:
    try:
        ipaddress.ip_address(ip)
        return True
    except ValueError:
        return False


def query_virustotal(ip: str) -> dict:
    result = {"source": "virustotal"}
    if not VT_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    url = f"https://www.virustotal.com/api/v3/ip_addresses/{ip}"
    headers = {"x-apikey": VT_KEY}

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 404:
            result["error"] = "IP не найден в базе"
            return result
        resp.raise_for_status()

        data = resp.json().get("data", {}).get("attributes", {})
        stats = data.get("last_analysis_stats", {})

        result.update({
            "country": data.get("country"),
            "as_owner": data.get("as_owner"),
            "asn": data.get("asn"),
            "network": data.get("network"),
            "whois": data.get("whois", "")[:500],
            "reputation": data.get("reputation"),
            "malicious": stats.get("malicious", 0),
            "suspicious": stats.get("suspicious", 0),
            "harmless": stats.get("harmless", 0),
            "undetected": stats.get("undetected", 0),
            "tags": data.get("tags", []),
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_abuseipdb(ip: str) -> dict:
    result = {"source": "abuseipdb"}
    if not ABUSEPDB_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    url = "https://api.abuseipdb.com/api/v2/check"
    headers = {"Key": ABUSEPDB_KEY, "Accept": "application/json"}
    params = {"ipAddress": ip, "maxAgeInDays": 90, "verbose": ""}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data", {})

        result.update({
            "abuse_confidence_score": data.get("abuseConfidenceScore"),
            "total_reports": data.get("totalReports"),
            "num_distinct_users": data.get("numDistinctUsers"),
            "last_reported_at": data.get("lastReportedAt"),
            "is_public": data.get("isPublic"),
            "is_whitelisted": data.get("isWhitelisted"),
            "isp": data.get("isp"),
            "domain": data.get("domain"),
            "country_code": data.get("countryCode"),
            "usage_type": data.get("usageType"),
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_ipgeolocation(ip: str) -> dict:
    result = {"source": "ipgeolocation.io"}
    if not IPGEO_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    url = "https://api.ipgeolocation.io/ipgeo"
    params = {"apiKey": IPGEO_KEY, "ip": ip}

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        result.update({
            "country": data.get("country_name"),
            "country_code": data.get("country_code2"),
            "region": data.get("state_prov"),
            "city": data.get("city"),
            "latitude": data.get("latitude"),
            "longitude": data.get("longitude"),
            "isp": data.get("isp"),
            "organization": data.get("organization"),
            "timezone": data.get("time_zone", {}).get("name"),
            "is_vpn": data.get("is_vpn"),
            "is_proxy": data.get("is_proxy"),
            "is_tor": data.get("is_tor"),
            "threat_score": data.get("threat_score"),
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_ipinfo(ip: str) -> dict:
    result = {"source": "ipinfo.io"}
    if not IPINFO_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    url = f"https://ipinfo.io/{ip}/json"
    params = {"token": IPINFO_KEY}

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        result.update({
            "ip": data.get("ip"),
            "hostname": data.get("hostname"),
            "city": data.get("city"),
            "region": data.get("region"),
            "country": data.get("country"),
            "loc": data.get("loc"),
            "org": data.get("org"),
            "postal": data.get("postal"),
            "timezone": data.get("timezone"),
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def run():
    raw_input = input("Введите IP-адрес: ").strip()
    if not raw_input:
        print(json.dumps({"error": "IP не может быть пустым"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    if not validate_ip(raw_input):
        print(json.dumps({"error": f"невалидный IP: {raw_input}"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    ip = raw_input

    print(f"\n  [*] Анализ IP: {ip}...\n")

    vt = query_virustotal(ip)
    abuse = query_abuseipdb(ip)
    geo = query_ipgeolocation(ip)
    info = query_ipinfo(ip)

    output = {
        "input": ip,
        "virustotal": vt,
        "abuseipdb": abuse,
        "ipgeolocation": geo,
        "ipinfo": info,
    }

    print_tree(output)

    from Utils.html_report import save_result_data
    save_result_data(f"Анализ IP: {ip}", output)

    input("\n  Нажмите Enter для продолжения...")
