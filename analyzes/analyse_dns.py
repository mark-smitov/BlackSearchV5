import dns.resolver
import dns.zone
import dns.query
import dns.rdatatype
import dns.dnssec
import dns.name
import dns.exception
import json
import os
import re
import socket
import struct
import concurrent.futures
from datetime import datetime

import requests
from dotenv import load_dotenv

from Utils.tree import print_tree

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

VT_KEY = os.getenv("VIRUS_TOTAL", "")


def full_dns_recon(domain: str) -> dict:
    result = {"source": "full_dns_recon"}
    records = {}

    record_types = [
        "A", "AAAA", "MX", "NS", "TXT", "SOA", "CNAME", "SRV",
        "CAA", "DNSKEY", "DS", "NSEC", "NSEC3", "TLSA", "HTTPS",
    ]

    for rtype in record_types:
        try:
            answers = dns.resolver.resolve(domain, rtype)
            records[rtype] = []
            for rdata in answers:
                records[rtype].append({
                    "value": str(rdata),
                    "ttl": answers.rrset.ttl,
                })
        except dns.resolver.NoAnswer:
            pass
        except dns.resolver.NXDOMAIN:
            result["error"] = "домен не существует"
            return result
        except dns.exception.DNSException:
            pass

    result["records"] = records
    result["total_records"] = sum(len(v) for v in records.values())

    return result


def check_zone_transfer(domain: str) -> dict:
    result = {"source": "zone_transfer"}
    ns_servers = []

    try:
        answers = dns.resolver.resolve(domain, "NS")
        ns_servers = [str(rdata).rstrip(".") for rdata in answers]
    except Exception:
        result["error"] = "не удалось получить NS записи"
        return result

    results = []
    zone_data = []

    for ns in ns_servers:
        try:
            ns_ip = socket.gethostbyname(ns)
        except socket.gaierror:
            results.append({"server": ns, "status": "DNS resolution failed"})
            continue

        try:
            zone = dns.zone.from_xfr(dns.query.xfr(ns_ip, domain, lifetime=10))
            if zone:
                for name, node in zone.nodes.items():
                    for rdataset in node.rdatasets:
                        for rdata in rdataset:
                            zone_data.append({
                                "name": str(name),
                                "type": dns.rdatatype.to_text(rdataset.rdatatype),
                                "value": str(rdata),
                            })
                results.append({
                    "server": ns,
                    "ip": ns_ip,
                    "status": "VULNERABLE",
                    "records_found": len(zone_data),
                })
        except dns.exception.FormError:
            results.append({"server": ns, "ip": ns_ip, "status": "REFUSED"})
        except Exception as e:
            results.append({"server": ns, "ip": ns_ip, "status": f"ERROR: {e}"})

    result["ns_servers"] = ns_servers
    result["results"] = results
    result["zone_data"] = zone_data[:100]
    result["vulnerable"] = any(r.get("status") == "VULNERABLE" for r in results)

    return result


def check_dnssec(domain: str) -> dict:
    result = {"source": "dnssec"}
    has_dnssec = False
    keys = []

    try:
        answers = dns.resolver.resolve(domain, "DNSKEY")
        has_dnssec = True
        for rdata in answers:
            keys.append({
                "flags": rdata.flags,
                "protocol": rdata.protocol,
                "algorithm": rdata.algorithm,
                "key": rdata.key.hex()[:64] + "...",
            })
    except Exception:
        pass

    try:
        answers = dns.resolver.resolve(domain, "DS")
        result["ds_records"] = [str(rdata) for rdata in answers]
    except Exception:
        result["ds_records"] = []

    try:
        answers = dns.resolver.resolve(domain, "NSEC")
        result["nsec"] = [str(rdata) for rdata in answers]
    except Exception:
        result["nsec"] = []

    try:
        answers = dns.resolver.resolve(domain, "NSEC3")
        result["nsec3"] = [str(rdata) for rdata in answers]
    except Exception:
        result["nsec3"] = []

    result["has_dnssec"] = has_dnssec
    result["keys"] = keys

    return result


def enumerate_subdomains_dns(domain: str) -> dict:
    result = {"source": "dns_subdomain_enum"}
    found = set()

    common_subs = [
        "www", "mail", "ftp", "smtp", "pop", "imap", "ns1", "ns2", "ns3",
        "dns", "dns1", "dns2", "mx", "mx1", "mx2", "relay", "gateway",
        "admin", "administrator", "panel", "cpanel", "webadmin", "sysadmin",
        "webmail", "email", "mail2", "mail3", "imap4", "pop3", "smtp2",
        "api", "api2", "api3", "rest", "graphql", "ws", "wss", "socket",
        "dev", "develop", "development", "staging", "stage", "test",
        "testing", "qa", "beta", "alpha", "demo", "sandbox", "canary",
        "vpn", "remote", "gateway", "gw", "proxy", "proxy2", "reverse",
        "cdn", "static", "media", "assets", "img", "images", "img2",
        "files", "file", "download", "downloads", "upload", "uploads",
        "backup", "backups", "bak", "old", "new", "temp", "tmp",
        "db", "database", "mysql", "postgres", "mssql", "oracle",
        "mongo", "mongodb", "redis", "memcached", "elastic", "elastic2",
        "git", "gitlab", "github", "svn", "repo", "repository",
        "ci", "jenkins", "travis", "circleci", "drone", "build",
        "monitor", "monitoring", "grafana", "kibana", "prometheus",
        "nagios", "zabbix", "datadog", "newrelic", "sentry",
        "log", "logs", "logging", "syslog", "elk", "kafka",
        "search", "solr", "elasticsearch", "algolia",
        "shop", "store", "ecommerce", "cart", "checkout", "pay",
        "billing", "invoice", "payment", "stripe",
        "blog", "news", "articles", "posts", "forum", "community",
        "support", "help", "docs", "documentation", "wiki",
        "status", "health", "info", "about", "contact",
        "sitemap", "rss", "feed", "atom", "xml", "json",
        "app", "application", "mobile", "m", "wap", "ios", "android",
        "v1", "v2", "v3", "v4", "version", "ver",
        "portal", "dashboard", "console", "manage", "management",
        "security", "auth", "login", "logout", "sso", "oauth",
        "ldap", "ad", "active-directory", "kerberos", "saml",
        "internal", "intranet", "extranet", "private", "public",
        "debug", "trace", "profiler", "xdebug", "phpinfo",
        "server-status", "server-info", "nginx_status", "nginx-status",
        "phpmyadmin", "pma", "adminer", "dbadmin", "mysql-manager",
        "awstats", "webalizer", "analytics", "metrics",
        "cron", "scheduler", "task", "worker", "queue",
        "socketio", "websocket", "ws", "wss", "realtime",
        "graphql", "gql", "swagger", "openapi", "api-docs",
    ]

    def check_sub(sub):
        fqdn = f"{sub}.{domain}"
        try:
            ips = dns.resolver.resolve(fqdn, "A")
            return fqdn, [str(rdata) for rdata in ips]
        except Exception:
            return fqdn, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        futures = {executor.submit(check_sub, s): s for s in common_subs}
        for future in concurrent.futures.as_completed(futures):
            fqdn, ips = future.result()
            if ips:
                found.add(fqdn)

    result["subdomains"] = sorted(found)
    result["total"] = len(found)

    return result


def wildcard_check(domain: str) -> dict:
    result = {"source": "wildcard_check"}
    random_sub = f"asdasdasd123456{domain}"

    try:
        answers = dns.resolver.resolve(random_sub, "A")
        result["has_wildcard"] = True
        result["wildcard_ips"] = [str(rdata) for rdata in answers]
    except dns.resolver.NXDOMAIN:
        result["has_wildcard"] = False
    except Exception:
        result["has_wildcard"] = False

    return result


def reverse_dns(ip: str) -> dict:
    result = {"source": "reverse_dns"}
    result["ip"] = ip

    try:
        hostname = socket.gethostbyaddr(ip)
        result["hostname"] = hostname[0]
        result["aliases"] = hostname[1]
    except socket.herror:
        result["hostname"] = None
        result["aliases"] = []
    except Exception as e:
        result["error"] = str(e)

    return result


def dns_history(domain: str) -> dict:
    result = {"source": "dns_history"}

    if not VT_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    try:
        url = f"https://www.virustotal.com/api/v3/domains/{domain}/resolutions"
        headers = {"x-apikey": VT_KEY}
        params = {"limit": 100}
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        if resp.status_code == 200:
            data = resp.json().get("data", [])
            resolutions = []
            for item in data:
                attrs = item.get("attributes", {})
                resolutions.append({
                    "ip": attrs.get("ip_address"),
                    "date": attrs.get("date"),
                })
            result["resolutions"] = resolutions
            result["total"] = len(resolutions)
        else:
            result["error"] = f"HTTP {resp.status_code}"
    except Exception as e:
        result["error"] = str(e)

    return result


def dns_performance(domain: str) -> dict:
    result = {"source": "dns_performance"}
    times = []

    for _ in range(5):
        try:
            start = datetime.now()
            dns.resolver.resolve(domain, "A")
            elapsed = (datetime.now() - start).total_seconds()
            times.append(elapsed)
        except Exception:
            pass

    if times:
        result["avg_ms"] = round(sum(times) / len(times) * 1000, 2)
        result["min_ms"] = round(min(times) * 1000, 2)
        result["max_ms"] = round(max(times) * 1000, 2)
        result["queries"] = len(times)
    else:
        result["error"] = "не удалось выполнить запросы"

    return result


def detect_dane(domain: str) -> dict:
    result = {"source": "dane_tlsa"}

    try:
        answers = dns.resolver.resolve(domain, "TLSA")
        tlsa = []
        for rdata in answers:
            tlsa.append({
                "usage": rdata.usage,
                "selector": rdata.selector,
                "mtype": rdata.mtype,
                "cert": rdata.cert.hex(),
            })
        result["has_tlsa"] = True
        result["tlsa_records"] = tlsa
    except Exception:
        result["has_tlsa"] = False
        result["tlsa_records"] = []

    return result


def detect_email_security(domain: str) -> dict:
    result = {"source": "email_security"}

    spf = []
    try:
        answers = dns.resolver.resolve(domain, "TXT")
        for rdata in answers:
            txt = str(rdata)
            if "v=spf1" in txt:
                spf.append(txt)
    except Exception:
        pass
    result["spf"] = spf

    try:
        answers = dns.resolver.resolve(f"_dmarc.{domain}", "TXT")
        result["dmarc"] = [str(rdata) for rdata in answers]
    except Exception:
        result["dmarc"] = []

    try:
        dkim_selectors = ["default", "google", "selector1", "selector2", "k1", "dkim", "mail"]
        result["dkim"] = {}
        for selector in dkim_selectors:
            try:
                answers = dns.resolver.resolve(f"{selector}._domainkey.{domain}", "TXT")
                result["dkim"][selector] = [str(rdata) for rdata in answers]
            except Exception:
                pass
    except Exception:
        result["dkim"] = {}

    mx_records = []
    try:
        answers = dns.resolver.resolve(domain, "MX")
        mx_records = [{"priority": rdata.preference, "exchange": str(rdata.exchange).rstrip(".")} for rdata in answers]
    except Exception:
        pass
    result["mx"] = mx_records

    return result


def run():
    raw_input = input("Введите домен (например example.com): ").strip()
    if not raw_input:
        print(json.dumps({"error": "домен не может быть пустым"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    domain = re.sub(r"https?://", "", raw_input).strip("/")
    domain = re.sub(r"^www\.", "", domain)

    print(f"\n  [1/10] Полный DNS рекон...")
    dns_recon = full_dns_recon(domain)

    print(f"  [2/10] Zone Transfer...")
    zone = check_zone_transfer(domain)

    print(f"  [3/10] DNSSEC...")
    dnssec = check_dnssec(domain)

    print(f"  [4/10] Enum поддоменов...")
    subs = enumerate_subdomains_dns(domain)

    print(f"  [5/10] Wildcard...")
    wildcard = wildcard_check(domain)

    print(f"  [6/10] Reverse DNS...")
    first_ip = ""
    if dns_recon.get("records", {}).get("A"):
        first_ip = dns_recon["records"]["A"][0]["value"]
    rev = reverse_dns(first_ip) if first_ip else {"error": "нет IP"}

    print(f"  [7/10] DNS History...")
    history = dns_history(domain)

    print(f"  [8/10] DNS Performance...")
    perf = dns_performance(domain)

    print(f"  [9/10] DANE/TLSA...")
    dane = detect_dane(domain)

    print(f"  [10/10] Email Security (SPF/DKIM/DMARC)...")
    email_sec = detect_email_security(domain)

    output = {
        "input": domain,
        "dns_recon": dns_recon,
        "zone_transfer": zone,
        "dnssec": dnssec,
        "subdomains": subs,
        "wildcard": wildcard,
        "reverse_dns": rev,
        "history": history,
        "performance": perf,
        "dane": dane,
        "email_security": email_sec,
    }

    print("\n" + "=" * 60)
    print(f"  DNS RECON: {domain}")
    print("=" * 60)

    print(f"\n  [Records] всего: {dns_recon.get('total_records', 0)}")
    for rtype, records in dns_recon.get("records", {}).items():
        for rec in records[:3]:
            print(f"    {rtype}: {rec['value'][:80]}")

    if zone.get("vulnerable"):
        print(f"\n  [Zone Transfer] !! VULNERABLE !!")
        for r in zone.get("results", []):
            if r.get("status") == "VULNERABLE":
                print(f"    {r['server']}: {r['records_found']} records dumped")
    else:
        print(f"\n  [Zone Transfer] ✅ Защищён")

    print(f"\n  [DNSSEC] {'✅ Включён' if dnssec.get('has_dnssec') else '❌ Не включён'}")
    print(f"    DS записей: {len(dnssec.get('ds_records', []))}")
    print(f"    Ключей: {len(dnssec.get('keys', []))}")

    print(f"\n  [Поддомены] найдено: {subs.get('total', 0)}")
    for s in subs.get("subdomains", [])[:15]:
        print(f"    - {s}")

    print(f"\n  [Wildcard] {'⚠️ Включён: ' + str(wildcard.get('wildcard_ips', [])) if wildcard.get('has_wildcard') else '✅ Отключён'}")

    print(f"\n  [Reverse DNS] {rev.get('hostname', 'нет данных')}")

    print(f"\n  [Performance] avg: {perf.get('avg_ms', '?')}ms")

    print(f"\n  [DANE/TLSA] {'✅' if dane.get('has_tlsa') else '❌ не настроен'}")

    print(f"\n  [Email Security]")
    print(f"    SPF: {'✅' if email_sec.get('spf') else '❌'}")
    print(f"    DMARC: {'✅' if email_sec.get('dmarc') else '❌'}")
    print(f"    DKIM: {len(email_sec.get('dkim', {}))} селекторов")
    print(f"    MX: {len(email_sec.get('mx', []))} записей")

    print("\n" + "=" * 60)

    print_tree(output)

    from Utils.html_report import save_result_data
    save_result_data(f"DNS-разведка: {domain}", output)

    input("\n  Нажмите Enter для продолжения...")
