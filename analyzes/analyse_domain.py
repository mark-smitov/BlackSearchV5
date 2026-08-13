import dns.resolver
import json
import os
import re
import socket
import ssl
import datetime
import concurrent.futures
import urllib3

import requests
from dotenv import load_dotenv

from Utils.tree import print_tree

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

VT_KEY = os.getenv("VIRUS_TOTAL", "")
DADATA_TOKEN = os.getenv("DADATA_API", "")
DADATA_SECRET = os.getenv("DADAT_SECRET", "")
ABUSEPDB_KEY = os.getenv("ABUSEPDB_API", "")
IPGEO_KEY = os.getenv("ipgeolocation.io", "")
IPINFO_KEY = os.getenv("IPINFO_LITE", "")


def resolve_domain(domain: str) -> dict:
    result = {"source": "dns"}
    ips = []
    try:
        answers = dns.resolver.resolve(domain, "A")
        for rdata in answers:
            ips.append(str(rdata))
    except Exception:
        pass

    try:
        answers = dns.resolver.resolve(domain, "AAAA")
        for rdata in answers:
            ips.append(str(rdata))
    except Exception:
        pass

    result["ipv4"] = [ip for ip in ips if ":" not in ip]
    result["ipv6"] = [ip for ip in ips if ":" in ip]

    for rtype in ["MX", "NS", "TXT", "CNAME", "SOA"]:
        try:
            answers = dns.resolver.resolve(domain, rtype)
            result[rtype.lower()] = [str(rdata) for rdata in answers]
        except Exception:
            result[rtype.lower()] = []

    return result


def get_ssl_info(domain: str) -> dict:
    result = {"source": "ssl"}
    try:
        ctx = ssl.create_default_context()
        with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
            s.settimeout(10)
            s.connect((domain, 443))
            cert = s.getpeercert()

            result["subject"] = dict(x[0] for x in cert.get("subject", []))
            result["issuer"] = dict(x[0] for x in cert.get("issuer", []))
            result["serialNumber"] = cert.get("serialNumber")
            result["notBefore"] = cert.get("notBefore")
            result["notAfter"] = cert.get("notAfter")
            result["san"] = [
                v for t, v in cert.get("subjectAltName", []) if t == "DNS"
            ]

            not_after = datetime.datetime.strptime(
                cert["notAfter"], "%b %d %H:%M:%S %Y %Z"
            )
            result["days_until_expiry"] = (not_after - datetime.datetime.utcnow()).days

    except Exception as e:
        result["error"] = f"не удалось получить SSL: {e}"

    return result


def query_virustotal(domain: str) -> dict:
    result = {"source": "virustotal"}
    if not VT_KEY:
        result["error"] = "ключ не задан в .env"
        return result

    url = f"https://www.virustotal.com/api/v3/domains/{domain}"
    headers = {"x-apikey": VT_KEY}

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 404:
            result["error"] = "домен не найден в базе"
            return result
        resp.raise_for_status()

        data = resp.json().get("data", {}).get("attributes", {})
        stats = data.get("last_analysis_stats", {})

        result.update({
            "registrar": data.get("registrar"),
            "creation_date": data.get("creation_date"),
            "last_modification_date": data.get("last_modification_date"),
            "popularity_ranks": data.get("popularity_ranks", {}),
            "reputation": data.get("reputation"),
            "malicious": stats.get("malicious", 0),
            "suspicious": stats.get("suspicious", 0),
            "harmless": stats.get("harmless", 0),
            "undetected": stats.get("undetected", 0),
            "categories": data.get("categories", {}),
            "last_dns_records": data.get("last_dns_records", [])[:10],
            "whois": data.get("whois", "")[:500],
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_dadata(domain: str) -> dict:
    result = {"source": "dadata"}
    if not DADATA_TOKEN:
        result["error"] = "ключ не задан в .env"
        return result

    url = "https://cleaner.suggest.dadata.ru/api/v1/clean/address"
    headers = {
        "Authorization": f"Token {DADATA_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"query": domain}

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=15, verify=False)
        resp.raise_for_status()
        data = resp.json()

        if isinstance(data, list) and data:
            d = data[0]
            result.update({
                "country": d.get("country"),
                "city": d.get("city"),
                "region": d.get("region"),
                "postal_code": d.get("postal_code"),
                "timezone": d.get("timezone"),
                "ip": d.get("ip"),
                "geo_lat": d.get("geo_lat"),
                "geo_lon": d.get("geo_lon"),
            })
        else:
            result["error"] = "данные не найдены"

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_abuse_by_ip(ip: str) -> dict:
    result = {"source": "abuseipdb"}
    if not ABUSEPDB_KEY or not ip:
        result["error"] = "ключ не задан или IP пуст"
        return result

    url = "https://api.abuseipdb.com/api/v2/check"
    headers = {"Key": ABUSEPDB_KEY, "Accept": "application/json"}
    params = {"ipAddress": ip, "maxAgeInDays": 90}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data", {})

        result.update({
            "abuse_confidence_score": data.get("abuseConfidenceScore"),
            "total_reports": data.get("totalReports"),
            "isp": data.get("isp"),
            "country_code": data.get("countryCode"),
            "is_whitelisted": data.get("isWhitelisted"),
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def query_whois_xml(domain: str) -> dict:
    result = {"source": "whoisxml"}
    url = f"https://www.whoisxmlapi.com/whoisserver/WhoisService"
    params = {
        "domainName": domain,
        "outputFormat": "JSON",
        "apiKey": "at_demo",
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("WhoisRecord", {})

        result.update({
            "domainName": data.get("domainName"),
            "registrarName": data.get("registrarName"),
            "createdDate": data.get("createdDate"),
            "expiresDate": data.get("expiresDate"),
            "estimatedDomainAge": data.get("estimatedDomainAge"),
            "registrant": {
                "name": data.get("registrant", {}).get("name"),
                "organization": data.get("registrant", {}).get("organization"),
                "country": data.get("registrant", {}).get("country"),
                "email": data.get("registrant", {}).get("email"),
            },
            "nameServers": data.get("nameServers", {}).get("raw", []),
        })

    except requests.RequestException as e:
        result["error"] = f"ошибка соединения: {e}"
    except (ValueError, TypeError) as e:
        result["error"] = f"неверный ответ от API: {e}"

    return result


def enumerate_subdomains(domain: str) -> dict:
    result = {"source": "subdomain_enum"}
    found = set()

    crtsh_url = f"https://crt.sh/?q=%25.{domain}&output=json"
    try:
        resp = requests.get(crtsh_url, timeout=20)
        if resp.status_code == 200:
            data = resp.json()
            for entry in data:
                name = entry.get("name_value", "")
                for sub in name.split("\n"):
                    sub = sub.strip().lower()
                    if sub.endswith(domain) and "*" not in sub:
                        found.add(sub)
    except Exception:
        pass

    try:
        url = f"https://api.certspotter.com/v1/issuances?domain={domain}&include_subdomains=true&expand=dns_names"
        resp = requests.get(url, timeout=15)
        if resp.status_code == 200:
            for entry in resp.json():
                for name in entry.get("dns_names", []):
                    if name.endswith(domain) and "*" not in name:
                        found.add(name.lower())
    except Exception:
        pass

    try:
        url = f"https://www.virustotal.com/api/v3/domains/{domain}/subdomains"
        headers = {"x-apikey": VT_KEY}
        params = {"limit": 40}
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        if resp.status_code == 200:
            for item in resp.json().get("data", []):
                name = item.get("id", "")
                if name:
                    found.add(name.lower())
    except Exception:
        pass

    wordlist = [
        "www", "mail", "ftp", "smtp", "pop", "ns1", "ns2", "ns3", "dns",
        "admin", "panel", "cpanel", "webmail", "email", "login", "portal",
        "api", "dev", "test", "staging", "beta", "demo", "sandbox",
        "vpn", "remote", "gateway", "proxy", "cdn", "static", "media",
        "img", "images", "assets", "files", "download", "upload",
        "blog", "forum", "community", "support", "help", "docs",
        "db", "database", "mysql", "postgres", "mongo", "redis", "elastic",
        "git", "gitlab", "github", "svn", "repo", "ci", "jenkins",
        "monitor", "grafana", "kibana", "prometheus", "nagios", "zabbix",
        "search", "shop", "store", "pay", "billing", "invoice",
        "app", "mobile", "m", "wap", "old", "new", "v2", "v3",
        "status", "health", "info", "about", "contact",
    ]

    for sub in wordlist:
        fqdn = f"{sub}.{domain}"
        try:
            socket.setdefaulttimeout(2)
            socket.gethostbyname(fqdn)
            found.add(fqdn)
        except Exception:
            pass

    result["subdomains"] = sorted(found)
    result["total"] = len(found)

    return result


def scan_ports(ip: str, ports: list = None) -> dict:
    import subprocess
    result = {"source": "port_scan"}
    if not ip:
        result["error"] = "IP пуст"
        return result

    if not ports:
        ports = [
            21, 22, 23, 25, 53, 80, 110, 111, 135, 139, 143, 443, 445,
            993, 995, 1723, 3306, 3389, 5900, 8080, 8443, 8888, 9090,
            27017, 5432, 6379, 11211, 25565, 27018, 28017,
        ]

    open_ports = []

    try:
        port_range = ",".join(str(p) for p in ports)
        proc = subprocess.run(
            ["nmap", "-Pn", "-p", port_range, "--open", "-oG", "-", ip],
            capture_output=True, text=True, timeout=60
        )
        for line in proc.stdout.split("\n"):
            if "Ports:" in line:
                for part in line.split("Ports:")[1].split(","):
                    part = part.strip()
                    if "/open" in part:
                        port_num = int(part.split("/")[0])
                        open_ports.append(port_num)
        if open_ports:
            result["scanner"] = "nmap"
            result["ip"] = ip
            result["open_ports"] = sorted(open_ports)
            result["total"] = len(open_ports)
            return result
    except FileNotFoundError:
        pass
    except Exception:
        pass

    def check_port(port):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            res = sock.connect_ex((ip, port))
            if res != 0:
                sock.close()
                return None
            try:
                banner = sock.recv(256)
                sock.close()
                if banner and len(banner) > 0:
                    return port
                return None
            except socket.timeout:
                try:
                    sock.sendall(b"\r\n")
                    sock.settimeout(1)
                    banner = sock.recv(256)
                    sock.close()
                    if banner:
                        return port
                    return None
                except Exception:
                    sock.close()
                    return None
            except Exception:
                sock.close()
                return None
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
        futures = {executor.submit(check_port, p): p for p in ports}
        for future in concurrent.futures.as_completed(futures):
            port = future.result()
            if port:
                open_ports.append(port)

    result["scanner"] = "socket"
    result["ip"] = ip
    result["open_ports"] = sorted(open_ports)
    result["total"] = len(open_ports)

    return result


SERVICE_MAP = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 111: "RPC", 135: "MSRPC", 139: "NetBIOS",
    143: "IMAP", 443: "HTTPS", 445: "SMB", 993: "IMAPS", 995: "POP3S",
    1723: "PPTP", 3306: "MySQL", 3389: "RDP", 5900: "VNC",
    8080: "HTTP-Alt", 8443: "HTTPS-Alt", 8888: "HTTP-Proxy",
    9090: "Web-UI", 27017: "MongoDB", 5432: "PostgreSQL",
    6379: "Redis", 11211: "Memcached", 25565: "Minecraft",
    27018: "MongoDB", 28017: "MongoDB-UI",
}

VULN_PORTS = {
    21: "FTP - возможен анонимный доступ, передача данных в открытом виде",
    23: "Telnet - незашифрованный протокол, перехват данных",
    445: "SMB - EternalBlue, WannaCry, передача файлов в открытом виде",
    3389: "RDP - brute force, BlueKeep, передача данных в открытом виде",
    5900: "VNC - часто без аутентификации, перехват",
    3306: "MySQL - brute force, SQL injection, утечка данных",
    27017: "MongoDB - часто без аутентификации, утечка данных",
    6379: "Redis - RCE через SET/EXEC, без аутентификации по умолчанию",
    11211: "Memcached - DDoS amplification, утечка данных",
    5432: "PostgreSQL - RCE, утечка данных",
    25565: "Minecraft - known exploits",
    8080: "HTTP-Proxy - часто dev/staging без авторизации",
    9090: "Web-UI - часто Jenkins/Grafana без авторизации",
}


def analyze_headers(domain: str) -> dict:
    result = {"source": "http_headers"}
    urls_to_check = [
        f"https://{domain}",
        f"http://{domain}",
    ]

    for url in urls_to_check:
        try:
            resp = requests.get(url, timeout=10, verify=False, allow_redirects=True)
            headers = dict(resp.headers)
            result["url"] = resp.url
            result["status"] = resp.status_code
            result["server"] = headers.get("Server", "")
            result["x_powered_by"] = headers.get("X-Powered-By", "")

            security_headers = {
                "Strict-Transport-Security": headers.get("Strict-Transport-Security"),
                "Content-Security-Policy": headers.get("Content-Security-Policy"),
                "X-Frame-Options": headers.get("X-Frame-Options"),
                "X-Content-Type-Options": headers.get("X-Content-Type-Options"),
                "X-XSS-Protection": headers.get("X-XSS-Protection"),
                "Referrer-Policy": headers.get("Referrer-Policy"),
                "Permissions-Policy": headers.get("Permissions-Policy"),
                "X-Permitted-Cross-Domain-Policies": headers.get("X-Permitted-Cross-Domain-Policies"),
                "Cross-Origin-Embedder-Policy": headers.get("Cross-Origin-Embedder-Policy"),
                "Cross-Origin-Opener-Policy": headers.get("Cross-Origin-Opener-Policy"),
                "Cross-Origin-Resource-Policy": headers.get("Cross-Origin-Resource-Policy"),
            }

            missing = [k for k, v in security_headers.items() if not v]
            result["security_headers"] = security_headers
            result["missing_headers"] = missing

            cookies = resp.cookies.get_dict()
            result["cookies"] = cookies
            result["cookie_flags"] = []
            for name, value in cookies.items():
                set_cookie_header = ""
                for h in resp.headers.get("Set-Cookie", "").split(","):
                    if name in h:
                        set_cookie_header = h
                        break
                flags = []
                if "httponly" not in set_cookie_header.lower():
                    flags.append("HttpOnly missing")
                if "secure" not in set_cookie_header.lower():
                    flags.append("Secure missing")
                if "samesite" not in set_cookie_header.lower():
                    flags.append("SameSite missing")
                if flags:
                    result["cookie_flags"].append({"cookie": name, "issues": flags})

            break
        except Exception as e:
            result["error"] = f"ошибка: {e}"

    return result


def check_vulnerabilities(domain: str, open_ports: list) -> dict:
    result = {"source": "vuln_check"}
    vulns = []

    for port in open_ports:
        if port in VULN_PORTS:
            vulns.append({
                "port": port,
                "service": SERVICE_MAP.get(port, "unknown"),
                "risk": VULN_PORTS[port],
            })

    try:
        resp = requests.get(
            f"https://{domain}/.env",
            timeout=5, verify=False, allow_redirects=False
        )
        if resp.status_code == 200 and ("DB_" in resp.text or "SECRET" in resp.text or "KEY" in resp.text):
            vulns.append({"file": "/.env", "risk": "Файл .env доступен公开 - утечка секретов"})
    except Exception:
        pass

    for path in ["/.git/config", "/.git/HEAD", "/wp-config.php.bak", "/.htaccess"]:
        try:
            resp = requests.get(f"https://{domain}{path}", timeout=5, verify=False, allow_redirects=False)
            if resp.status_code == 200 and len(resp.text) > 10:
                vulns.append({"file": path, "risk": "Файл доступен公开"})
        except Exception:
            pass

    try:
        resp = requests.get(f"https://{domain}/robots.txt", timeout=5, verify=False)
        if resp.status_code == 200:
            disallowed = [line.split(": ", 1)[1] for line in resp.text.split("\n")
                          if line.lower().startswith("disallow") and ": " in line]
            sensitive = [p for p in disallowed if any(x in p.lower() for x in
                         ["admin", "backup", "config", "db", "sql", "private", "secret", "debug", "test"])]
            if sensitive:
                vulns.append({"robots_sensitive": sensitive, "risk": "Чувствительные пути в robots.txt"})
    except Exception:
        pass

    result["vulnerabilities"] = vulns
    result["total"] = len(vulns)

    return result


def check_subdomain_takeover(subdomains: list) -> dict:
    result = {"source": "subdomain_takeover"}
    vulnerable = []

    vuln_services = {
        "s3.amazonaws.com": "AWS S3 Bucket",
        "s3-website": "AWS S3 Website",
        "amazonaws.com": "AWS",
        "herokuapp.com": "Heroku",
        "herokussl.com": "Heroku SSL",
        "ghost.io": "Ghost CMS",
        "shopify.com": "Shopify",
        "myshopify.com": "Shopify",
        "surge.sh": "Surge.sh",
        "bitbucket.io": "Bitbucket",
        "azurewebsites.net": "Azure Websites",
        "cloudapp.net": "Azure Cloud",
        "blob.core.windows.net": "Azure Blob",
        "trafficmanager.net": "Azure Traffic Manager",
        "azure-api.net": "Azure API",
        "azurehdinsight.net": "Azure HDInsight",
        "azureedge.net": "Azure Edge",
        "azurecontainer.io": "Azure Container",
        "database.windows.net": "Azure SQL",
        "azuredatalakestore.net": "Azure Data Lake",
        "search.windows.net": "Azure Search",
        "azurecr.io": "Azure Container Registry",
        "redis.cache.windows.net": "Azure Redis",
        "azurehdinsight.net": "Azure HDInsight",
        "servicebus.windows.net": "Azure Service Bus",
        "visualstudio.com": "Visual Studio",
        "dev.azure.com": "Azure DevOps",
        "appspot.com": "Google App Engine",
        "firebaseapp.com": "Firebase",
        "web.app": "Firebase Web App",
        "pages.dev": "Cloudflare Pages",
        "netlify.app": "Netlify",
        "vercel.app": "Vercel",
        "now.sh": "Vercel (now)",
        "github.io": "GitHub Pages",
        "gitlab.io": "GitLab Pages",
        "squarespace.com": "Squarespace",
        "wordpress.com": "WordPress.com",
        "pantheon.io": "Pantheon",
        "fastly.net": "Fastly",
        "ghost.io": "Ghost",
        "helpscoutdocs.com": "Help Scout",
        "readme.io": "ReadMe",
        "cargocollective.com": "Cargo Collective",
        "feedpress.me": "FeedPress",
        "ghost.io": "Ghost",
        "helpjuice.com": "Helpjuice",
        "helpscoutdocs.com": "Help Scout",
        "helpshift.com": "Helpshift",
        "heroku.com": "Heroku",
        "hubspot.com": "HubSpot",
        "instapage.com": "Instapage",
        "landingi.com": "Landingi",
        "launchrock.com": "Launchrock",
        "mashery.com": "Mashery",
        "ngrok.io": "ngrok",
        "pingdom.com": "Pingdom",
        "proposify.biz": "Proposify",
        "readme.io": "ReadMe",
        "simplebooklet.com": "SimpleBooklet",
        "smartling.com": "Smartling",
        "statuspage.io": "StatusPage",
        "strikingly.com": "Strikingly",
        "surveygizmo.com": "SurveyGizmo",
        "teamwork.com": "Teamwork",
        "thinkific.com": "Thinkific",
        "tictail.com": "Tictail",
        "tumblr.com": "Tumblr",
        "uberflip.com": "Uberflip",
        "unbounce.com": "Unbounce",
        "uservoice.com": "UserVoice",
        "vendre.com": "Vendre",
        "webflow.com": "Webflow",
        "wishpond.com": "Wishpond",
        "wordpress.com": "WordPress",
        "zendesk.com": "Zendesk",
        "zerobounce.net": "ZeroBounce",
    }

    def check_cname(subdomain):
        try:
            answers = dns.resolver.resolve(subdomain, "CNAME")
            for rdata in answers:
                cname = str(rdata).rstrip(".")
                for pattern, service in vuln_services.items():
                    if pattern in cname:
                        try:
                            requests.get(f"https://{subdomain}", timeout=5, verify=False)
                        except requests.exceptions.ConnectionError:
                            return {
                                "subdomain": subdomain,
                                "cname": cname,
                                "service": service,
                                "status": "VULNERABLE",
                            }
                        except Exception:
                            return {
                                "subdomain": subdomain,
                                "cname": cname,
                                "service": service,
                                "status": "POTENTIALLY VULNERABLE",
                            }
        except Exception:
            pass
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(check_cname, sub): sub for sub in subdomains[:50]}
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            if res:
                vulnerable.append(res)

    result["vulnerable"] = vulnerable
    result["total"] = len(vulnerable)
    return result


def check_cors(domain: str) -> dict:
    result = {"source": "cors_check"}
    misconfigs = []

    test_origins = [
        f"https://{domain}",
        f"https://evil.com",
        f"https://{domain}.evil.com",
        f"https://evil-{domain}.com",
        f"http://{domain}",
        f"https://attacker.com",
        f"null",
    ]

    for origin in test_origins:
        try:
            headers = {"Origin": origin}
            resp = requests.get(
                f"https://{domain}",
                headers=headers,
                timeout=10,
                verify=False,
                allow_redirects=True,
            )

            acao = resp.headers.get("Access-Control-Allow-Origin", "")
            acac = resp.headers.get("Access-Control-Allow-Credentials", "")

            if acao:
                if acao == "*" and acac.lower() == "true":
                    misconfigs.append({
                        "origin": origin,
                        "acao": acao,
                        "acac": acac,
                        "risk": "Wildcard с credentials - полный доступ",
                    })
                elif acao == origin and origin not in [f"https://{domain}", f"http://{domain}"]:
                    misconfigs.append({
                        "origin": origin,
                        "acao": acao,
                        "acac": acac,
                        "risk": "Reflects arbitrary origin",
                    })
                elif acao == "*":
                    misconfigs.append({
                        "origin": origin,
                        "acao": acao,
                        "acac": acac,
                        "risk": "Wildcard origin - любой домен может делать запросы",
                    })
                elif origin == "null" and acao == "null":
                    misconfigs.append({
                        "origin": origin,
                        "acao": acao,
                        "acac": acac,
                        "risk": "Принимает null origin - возможен sandbox bypass",
                    })
        except Exception:
            pass

    result["misconfigurations"] = misconfigs
    result["total"] = len(misconfigs)
    return result


def check_crlf(domain: str) -> dict:
    result = {"source": "crlf_injection"}
    vulns = []

    payloads = [
        "%0d%0aInjected-Header:crlf-injection",
        "%0D%0AInjected-Header:crlf-injection",
        "%0d%0a%0d%0aX-CRLF-Test:1",
    ]

    paths = ["/", "/index.html"]

    for path in paths:
        for payload in payloads:
            try:
                url = f"https://{domain}{path}"
                resp = requests.get(
                    url,
                    params={"q": payload},
                    timeout=8,
                    verify=False,
                    allow_redirects=False,
                )

                if resp.status_code not in [301, 302, 303, 307, 308]:
                    for header, value in resp.headers.items():
                        if "Injected-Header" in value or "CRLF-Test" in value:
                            vulns.append({
                                "url": url,
                                "header": header,
                                "payload": payload,
                                "risk": "CRLF Injection - инъекция HTTP заголовков",
                                "response_code": resp.status_code,
                            })

                    set_cookie = resp.headers.get("Set-Cookie", "")
                    if "crlf" in set_cookie.lower() and "injection" in set_cookie.lower():
                        vulns.append({
                            "url": url,
                            "payload": payload,
                            "risk": "CRLF Injection - инъекция cookie",
                            "response_code": resp.status_code,
                        })

            except Exception:
                pass

    result["vulnerabilities"] = vulns
    result["total"] = len(vulns)
    return result


def bruteforce_directories(domain: str) -> dict:
    result = {"source": "directory_bruteforce"}
    found = []

    wordlist = [
        "admin", "administrator", "login", "wp-admin", "wp-login.php",
        "cpanel", "webmail", "email", "mail", "phpmyadmin", "pma",
        "backup", "backups", "bak", "old", "new", "temp", "tmp",
        "test", "testing", "dev", "development", "staging", "stage",
        "api", "api/v1", "api/v2", "api/v3", "graphql", "swagger",
        ".git", ".git/config", ".git/HEAD", ".gitignore",
        ".env", ".env.local", ".env.production", ".env.backup",
        ".htaccess", ".htpasswd", ".svn", ".svn/entries",
        "robots.txt", "sitemap.xml", "crossdomain.xml",
        "config.php", "config.inc.php", "config.yml", "config.json",
        "database", "db", "sql", "mysql", "dump.sql", "backup.sql",
        "uploads", "upload", "files", "media", "images", "img",
        "static", "assets", "css", "js", "fonts",
        "blog", "forum", "community", "support", "help",
        "status", "health", "info", "about", "contact",
        "sitemap", "rss", "feed", "atom",
        "server-status", "server-info", "nginx_status",
        ".well-known/security.txt", ".well-known/change-password",
        "wp-content", "wp-includes", "wp-json",
        "xmlrpc.php", "readme.html", "license.txt",
        "debug", "console", "shell", "cmd", "terminal",
        "phpinfo.php", "info.php", "test.php",
    ]

    def check_path(path):
        try:
            url = f"https://{domain}/{path}"
            resp = requests.get(url, timeout=5, verify=False, allow_redirects=False)
            if resp.status_code not in [403, 404, 405, 500, 502, 503]:
                return {
                    "path": f"/{path}",
                    "status": resp.status_code,
                    "size": len(resp.content),
                }
        except Exception:
            pass
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
        futures = {executor.submit(check_path, p): p for p in wordlist}
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            if res:
                found.append(res)

    found.sort(key=lambda x: x.get("status", 0))
    result["directories"] = found
    result["total"] = len(found)
    return result


def detect_waf(domain: str) -> dict:
    result = {"source": "waf_detection"}
    waf_detected = []

    waf_signatures = {
        "Cloudflare": ["cf-ray", "cf-cache-status", "__cfduid", "cloudflare"],
        "Akamai": ["x-akamai-transformed", "akamai", "x-akamai-request-id"],
        "Sucuri": ["x-sucuri-id", "sucuri", "cloudproxy"],
        "Incapsula": ["x-iinfo", "incap_ses", "visid_incap", "incapsula"],
        "ModSecurity": ["mod_security", "modsecurity", "NOYB"],
        "WAF/2": ["waf/2", "web application firewall"],
        "Barracuda": ["barra_counter_session", "barracuda"],
        "F5 BIG-IP": ["bigip", "big-ip", "ts0", "bigipconnect"],
        "Imperva": ["imperva", "incap", "x-cdn"],
        "Fortinet": ["fortigate", "fortiweb", "fortiwall"],
        "DDoS protection": ["ddos", "ddos-guard", "ddos_protection"],
        "AWS WAF": ["aws", "x-amzn-requestid", "x-amzn"],
        "Azure WAF": ["x-azure-ref", "x-azure-fdid", "azure"],
        "Google Cloud Armor": ["x-cloud-trace", "x-goog"],
        "Varnish": ["x-varnish", "via: varnish"],
        "Nginx": ["nginx"],
        "Apache": ["apache"],
        "IIS": ["microsoft-iis", "x-aspnet"],
    }

    attack_payloads = [
        "<script>alert(1)</script>",
        "' OR '1'='1",
        "../../../etc/passwd",
        "{{7*7}}",
        "${7*7}",
        "UNION SELECT * FROM users",
        "<img src=x onerror=alert(1)>",
        "javascript:alert(1)",
        "%00",
        "A" * 5000,
    ]

    try:
        resp = requests.get(f"https://{domain}", timeout=10, verify=False)
        headers = str(resp.headers).lower()
        body = resp.text.lower()[:5000]

        for waf_name, signatures in waf_signatures.items():
            for sig in signatures:
                if sig.lower() in headers or sig.lower() in body:
                    waf_detected.append({
                        "waf": waf_name,
                        "signature": sig,
                        "method": "passive",
                    })
                    break
    except Exception:
        pass

    for payload in attack_payloads[:3]:
        try:
            resp = requests.get(
                f"https://{domain}/",
                params={"q": payload, "id": payload, "page": payload},
                timeout=8,
                verify=False,
            )

            body = resp.text.lower()
            status = resp.status_code

            if status in [403, 406, 429, 501, 503]:
                for waf_name, signatures in waf_signatures.items():
                    for sig in signatures:
                        if sig.lower() in body:
                            waf_detected.append({
                                "waf": waf_name,
                                "method": "active",
                                "trigger": payload[:30],
                                "response_code": status,
                            })
                            break

            block_patterns = [
                "access denied", "forbidden", "blocked", "waf",
                "security", "detected", "attack", "malicious",
                "rate limit", "too many requests",
            ]
            for pattern in block_patterns:
                if pattern in body and status in [403, 406, 429, 503]:
                    waf_detected.append({
                        "waf": "Unknown WAF/Security",
                        "method": "active",
                        "trigger": payload[:30],
                        "response_code": status,
                        "pattern": pattern,
                    })
                    break

        except Exception:
            pass

    seen = set()
    unique_wafs = []
    for w in waf_detected:
        key = w.get("waf", "")
        if key not in seen:
            seen.add(key)
            unique_wafs.append(w)

    result["waf"] = unique_wafs
    result["total"] = len(unique_wafs)
    return result


def run():
    raw_input = input("Введите домен (например example.com): ").strip()
    if not raw_input:
        print(json.dumps({"error": "домен не может быть пустым"}, ensure_ascii=False))
        input("\n  Нажмите Enter для продолжения...")
        return

    domain = re.sub(r"https?://", "", raw_input).strip("/")
    domain = re.sub(r"^www\.", "", domain)

    print(f"\n  [1/11] DNS...")
    dns_info = resolve_domain(domain)

    print(f"  [2/11] SSL...")
    ssl_info = get_ssl_info(domain)

    print(f"  [3/11] VirusTotal...")
    vt = query_virustotal(domain)

    print(f"  [4/11] Поддомены...")
    subdomains = enumerate_subdomains(domain)

    print(f"  [5/11] Порты...")
    first_ip = dns_info.get("ipv4", [""])[0] if dns_info.get("ipv4") else ""
    ports = scan_ports(first_ip) if first_ip else {"error": "нет IP"}

    print(f"  [6/11] Уязвимости...")
    open_ports = ports.get("open_ports", [])
    vulns = check_vulnerabilities(domain, open_ports)

    print(f"  [7/11] Subdomain Takeover...")
    takeover = check_subdomain_takeover(subdomains.get("subdomains", []))

    print(f"  [8/11] CORS Misconfiguration...")
    cors = check_cors(domain)

    print(f"  [9/11] CRLF Injection...")
    crlf = check_crlf(domain)

    print(f"  [10/11] Directory Bruteforce...")
    dirs = bruteforce_directories(domain)

    print(f"  [11/11] WAF Detection...")
    waf = detect_waf(domain)

    headers = analyze_headers(domain)
    abuse = query_abuse_by_ip(first_ip) if first_ip else {"error": "нет IP"}

    output = {
        "input": domain,
        "dns": dns_info,
        "ssl": ssl_info,
        "virustotal": vt,
        "subdomains": subdomains,
        "ports": ports,
        "vulnerabilities": vulns,
        "subdomain_takeover": takeover,
        "cors": cors,
        "crlf": crlf,
        "directories": dirs,
        "waf": waf,
        "http_headers": headers,
        "abuseipdb": abuse,
    }

    print("\n" + "=" * 60)
    print(f"  РЕЗУЛЬТАТ: {domain}")
    print("=" * 60)

    print(f"\n  [IP]")
    print(f"    IPv4: {', '.join(dns_info.get('ipv4', []))}")
    print(f"    IPv6: {', '.join(dns_info.get('ipv6', []))}")

    print(f"\n  [SSL]")
    print(f"    Издатель: {ssl_info.get('issuer', {}).get('organizationName', '?')}")
    print(f"    Истекает через: {ssl_info.get('days_until_expiry', '?')} дней")

    print(f"\n  [Поддомены] найдено: {subdomains.get('total', 0)}")
    for s in subdomains.get("subdomains", [])[:20]:
        print(f"    - {s}")

    print(f"\n  [Открытые порты] {ports.get('total', 0)}")
    for p in open_ports:
        svc = SERVICE_MAP.get(p, "?")
        print(f"    - {p}/{svc}")

    print(f"\n  [Уязвимости] найдено: {vulns.get('total', 0)}")
    for v in vulns.get("vulnerabilities", []):
        if "port" in v:
            print(f"    ! {v['port']}/{v['service']}: {v['risk']}")
        elif "file" in v:
            print(f"    ! {v['file']}: {v['risk']}")
        elif "robots_sensitive" in v:
            print(f"    ! robots.txt: {v['risk']}")

    print(f"\n  [Subdomain Takeover] найдено: {takeover.get('total', 0)}")
    for t in takeover.get("vulnerable", []):
        print(f"    !! {t['subdomain']} -> {t['cname']} [{t['service']}] {t['status']}")

    print(f"\n  [CORS Misconfigurations] найдено: {cors.get('total', 0)}")
    for c in cors.get("misconfigurations", []):
        print(f"    !! {c['origin']} -> {c['acao']} | {c['risk']}")

    print(f"\n  [CRLF Injection] найдено: {crlf.get('total', 0)}")
    for c in crlf.get("vulnerabilities", []):
        print(f"    !! {c['url']} | {c['risk']}")

    print(f"\n  [Directories] найдено: {dirs.get('total', 0)}")
    for d in dirs.get("directories", [])[:15]:
        print(f"    - {d['path']} [{d['status']}] ({d['size']}b)")

    print(f"\n  [WAF] найдено: {waf.get('total', 0)}")
    for w in waf.get("waf", []):
        print(f"    * {w['waf']} ({w['method']})")

    print(f"\n  [HTTP Headers]")
    print(f"    Server: {headers.get('server', '?')}")
    print(f"    Missing: {', '.join(headers.get('missing_headers', []))}")

    print("\n" + "=" * 60)

    print_tree(output)

    from Utils.html_report import save_result_data
    save_result_data(f"Анализ домена: {domain}", output)

    input("\n  Нажмите Enter для продолжения...")
