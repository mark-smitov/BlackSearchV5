# BlackSearch V5

A console OSINT tool that pulls together data from open sources: phone numbers, emails, domains, IPs, social media, Russian business registries (EGRUL/EGRIP) and more. Everything runs from a single menu, and results can be exported to HTML or PDF.

It was built for personal use, so some parts of the code are rough around the edges — but it works. Runs on Windows, Linux, and Termux.

> **Note.** Use this tool only for legal purposes — checking your own data or data you have a legitimate reason to process. What you do with it after that is on you; the author takes no responsibility.

---

## Features

The menu is split into analysis and search.

**Analysis**
1. Phone number — carrier, region, geolocation, plus a lookup against the intelx (saverudata) database
2. Email — validity, MX/SPF/DMARC, disposable domains, breach check (leakcheck)
3. Domain — DNS, SSL certificate, subdomains, ports, CORS, WAF, CRLF, directory brute-force and other goodies
4. DNS — full recon: zone transfer, DNSSEC, subdomain enumeration, wildcard, resolution history
5. IP — geolocation, ASN, reputation (VirusTotal, AbuseIPDB, ipgeolocation, ipinfo)
6. Photo — EXIF metadata, GPS coordinates, reverse geocoding

**Search**
7. Maigret — find accounts by username
8. Holehe — which services are linked to an email
9. Individual tax number (INN) for a person / sole proprietor (ofdata)
10. Company by INN or name (ofdata)
11. Full name (FIO) — sole proprietors, companies where the person is director/founder
12. KPP (DaData)
13. OGRN / OGRNIP (DaData)
14. VK — profile by id/username/name, collect photos from a wall
15. Google Dorks — custom query or generated from a domain (Google/Brave/Mojeek)
16. GitHub — profile and repositories
17. Local database — search your own csv/json/txt/sqlite files
18. OKVED — companies by code or description
19. Bank cards — identify the bank by BIN
20. Coordinates ↔ address (DaData)
21. Court cases by full name (GAS Pravosudie)
22. Subdomains — rapiddns, hackertarget, crt.sh

**AI and reports**
23. AI search — an Ollama agent that runs the modules above and assembles a dossier
24. HTML report from the latest result
25. PDF report from the latest result
26. AI chat (in the terminal or in a browser via Flask)

Every search result is automatically saved to `reports/last_result.json`, and the HTML/PDF reports are built from that file.

---

## Installation

Requires Python 3.10+. Download the project, go to the folder, install the dependencies:

```
pip install -r requirements.txt
```

Platform-specific steps below.

### Windows

1. Install Python from [python.org](https://www.python.org/downloads/) — tick **Add Python to PATH** during setup.
2. `pip install -r requirements.txt`
3. Run:

```
python BlackSearch.py
```

Best to run it from **Windows Terminal** rather than classic cmd — otherwise Cyrillic text and menu borders can render wrong. If they do:

```
chcp 65001
set PYTHONIOENCODING=utf-8
python BlackSearch.py
```

For items 7 and 8 (Maigret / Holehe), install them optionally:

```
pip install maigret holehe
```

The EXIF module (6) works on Windows out of the box — a ready `exiftool.exe` ships in `Sourse/exiftool-13.59_64/`.

### Linux (Debian/Ubuntu)

```
sudo apt update
sudo apt install -y python3 python3-pip python3-venv exiftool
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python BlackSearch.py
```

For menu items 7/8:

```
pip install maigret holehe
```

One small thing: on Linux PDF reports are rendered with the Helvetica font (the code first looks for Arial in `C:\Windows\Fonts`, which isn't there). They look a bit plainer but read fine.

### Termux (Android)

```
pkg update && pkg upgrade -y
pkg install python git exiftool
pip install -r requirements.txt
python BlackSearch.py
```

Items 7/8:

```
pip install maigret holehe
```

Some modules (Google search, VK, court records) can get you IP-banned due to anti-bot protection — more common on a phone than on a PC. That's not a bug.

---

## Usage

```
python BlackSearch.py
```

Pick a menu number, enter the data, press Enter. Exit with `0` or `00`. Numbers can be entered without a leading zero (`1` instead of `01`).

After every search the result is printed as a tree in the console and saved to `reports/last_result.json`. Items 24/25 build a nice HTML or PDF from it. The AI dossier uses a separate template with a relationship graph and map.

---

## Project structure

```
BlackSearch.py         # entry point
config/                # .env and API key handling
interface/             # menu, banner, command handlers
analyzes/              # phone / email / domain / DNS / IP / photo analysis
searches/              # all search modules
AI_Search/             # Ollama agent, prompts, tool list
Utils/                 # reports (html/pdf/ai), chat, output tree
Templates/             # report and chat HTML templates
reports/               # generated reports and last_result.json
spinner/               # spinner shown during long requests
Sourse/                # exiftool (win) and blackbird/holehe/maigret sources
```

The folders under `Sourse/` (e.g. `Sourse/blackbird-main`) are bundled as reference sources and are not called from the main menu.

---

## License

MIT, see [LICENSE](LICENSE).

The tool is meant for lawful OSINT. Personal data in Russia is processed under 152-FZ; in other jurisdictions, follow local law. Don't use the tool against people without a legal basis.
