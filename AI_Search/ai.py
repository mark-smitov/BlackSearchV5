import os
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _clip_list(items, limit=25):
    items = list(items or [])
    if len(items) > limit:
        return items[:limit] + [{"…": f"ещё {len(items) - limit} записей опущено"}]
    return items


def t_lookup_phone(args):
    phone = str(args.get("phone", "")).strip()
    if not phone:
        return {"error": "не указан телефон"}
    from analyzes import analyse_phone as m
    cleaned = m.clean_phone(phone)
    numverify = m.query_numverify(cleaned)
    saverudata = m.query_saverudata(cleaned)
    geo = m.geocode_location(
        city=numverify.get("location", ""),
        country=numverify.get("country_name", ""),
    )
    return {"input": phone, "numverify": numverify, "saverudata": saverudata, "geolocation": geo}


def t_lookup_email(args):
    email = str(args.get("email", "")).strip()
    if "@" not in email:
        return {"error": "некорректный e-mail"}
    domain = email.split("@", 1)[1].lower()
    from analyzes import analyse_email as m
    out = {"email": email, "domain": domain}
    for key, fn, arg in (
        ("format", m.validate_email_format, email),
        ("mx", m.check_mx_records, domain),
        ("disposable", m.check_disposable, domain),
        ("free_provider", m.check_free_provider, domain),
        ("reputation", m.check_domain_reputation, domain),
        ("breaches", m.query_leakcheck, email),
    ):
        try:
            out[key] = fn(arg)
        except Exception as e:
            out[key] = {"error": f"{type(e).__name__}: {e}"}
    return out


def t_lookup_ip(args):
    ip = str(args.get("ip", "")).strip()
    from analyzes import analyse_ip as m
    if not m.validate_ip(ip):
        return {"error": "некорректный IP"}
    out = {"ip": ip}
    for key, fn in (
        ("geolocation", m.query_ipgeolocation),
        ("ipinfo", m.query_ipinfo),
        ("abuseipdb", m.query_abuseipdb),
        ("virustotal", m.query_virustotal),
    ):
        try:
            out[key] = fn(ip)
        except Exception as e:
            out[key] = {"error": f"{type(e).__name__}: {e}"}
    return out


def t_lookup_domain(args):
    domain = str(args.get("domain", "")).strip().lower()
    if not domain:
        return {"error": "не указан домен"}
    from analyzes import analyse_domain as m
    out = {"domain": domain}
    for key, fn in (
        ("dns", m.resolve_domain),
        ("ssl", m.get_ssl_info),
        ("owner", m.query_dadata),
    ):
        try:
            out[key] = fn(domain)
        except Exception as e:
            out[key] = {"error": f"{type(e).__name__}: {e}"}
    return out


def t_dns_recon(args):
    domain = str(args.get("domain", "")).strip().lower()
    if not domain:
        return {"error": "не указан домен"}
    from analyzes import analyse_dns as m
    return m.full_dns_recon(domain)


def t_find_subdomains(args):
    domain = str(args.get("domain", "")).strip().lower()
    if not domain:
        return {"error": "не указан домен"}
    from searches import search_subdomains as m
    domain = m.normalize_domain(domain)
    found = set()
    for fn in (m.search_rapiddns, m.search_hackertarget, m.search_crtsh):
        try:
            found.update(fn(domain))
        except Exception:
            continue
    return {"domain": domain, "count": len(found), "subdomains": sorted(found)[:100]}


def t_person_inn(args):
    inn = str(args.get("inn", "")).strip()
    from searches import search_inn as m
    return m.search(inn)


def t_person_fio(args):
    name = str(args.get("name", "")).strip()
    if len(name) < 4:
        return {"error": "минимум 4 символа в ФИО"}
    from searches import search_fio as m
    result = {}
    for label, by, obj in (
        ("ип", "name", "ent"),
        ("руководитель", "leader-name", "org"),
        ("учредитель", "founder-name", "org"),
    ):
        try:
            data = m.search(name, by, obj)
            result[label] = _clip_list(data.get("data", {}).get("Записи", []))
        except Exception as e:
            result[label] = {"error": f"{type(e).__name__}: {e}"}
    return result


def t_company_by_inn(args):
    from searches import search_company as m
    return m.search_by_inn(str(args.get("inn", "")).strip())


def t_company_by_name(args):
    from searches import search_company as m
    data = m.search_by_name(str(args.get("name", "")).strip())
    records = data.get("data", {}).get("Записи", data.get("data", {}))
    if isinstance(records, list):
        return {"meta": data.get("meta"), "records": _clip_list(records)}
    return data


def t_company_by_ogrn(args):
    from searches import search_ogrn as m
    return m.search(str(args.get("ogrn", "")).strip())


def t_company_by_kpp(args):
    from searches import search_kpp as m
    return m.search(str(args.get("kpp", "")).strip())


def t_okved_lookup(args):
    from searches import search_okved as m
    data = m.search(str(args.get("query", "")).strip())
    records = data.get("data", {}).get("Записи", data.get("data", {}))
    if isinstance(records, list):
        return {"meta": data.get("meta"), "records": _clip_list(records)}
    return data


def t_vk_profile(args):
    import re
    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "не указан запрос"}
    from searches import search_vk as m
    if not m.VK_API:
        return {"error": "VK_API ключ не задан в .env"}

    low = query.lower()
    uid = None
    if re.fullmatch(r"id\d+", low):
        uid = low[2:]
    elif query.isdigit():
        uid = query
    elif re.fullmatch(r"[a-z0-9_.]+", low):
        uid = query

    if uid is None:
        data = m.search_users(query)
        if data.get("error"):
            return {"error": data["error"].get("error_msg", "ошибка VK API")}
        items = data.get("response", {}).get("items", [])
        return {"matches": _clip_list([
            {"id": i.get("id"), "name": f"{i.get('first_name','')} {i.get('last_name','')}".strip(),
             "closed": bool(i.get("is_closed"))}
            for i in items
        ])}

    data = m.get_profile(uid)
    if data.get("error"):
        return {"error": data["error"].get("error_msg", "ошибка VK API")}
    items = data.get("response", [])
    if not items:
        return {"error": "профиль не найден"}
    return m.humanize_profile(items[0])


def t_github_profile(args):
    username = str(args.get("username", "")).strip()
    if not username:
        return {"error": "не указан username"}
    from searches import github as m
    user = m.fetch_user(username)
    if user.get("message"):
        return {"error": user.get("message")}
    profile = {
        "login": user.get("login"), "name": user.get("name"),
        "company": user.get("company"), "location": user.get("location"),
        "email": user.get("email"), "blog": user.get("blog"), "bio": user.get("bio"),
        "twitter": user.get("twitter_username"), "followers": user.get("followers"),
        "public_repos": user.get("public_repos"), "created_at": user.get("created_at"),
        "profile_url": user.get("html_url"), "avatar_url": user.get("avatar_url"),
    }
    repos = [
        {"name": r.get("name"), "language": r.get("language"),
         "stars": r.get("stargazers_count"), "url": r.get("html_url"),
         "pushed_at": r.get("pushed_at"), "description": r.get("description")}
        for r in m.fetch_repos(username)
    ]
    return {"profile": profile, "repos": _clip_list(repos, 30)}


def t_bank_card_bin(args):
    bin_number = str(args.get("bin", "")).strip()[:8]
    from searches import search_bankcard as m
    result = m.search_binlist(bin_number)
    if result.get("error"):
        alt = m.search_binlist_io(bin_number)
        if not alt.get("error"):
            return alt
    return result


def t_geo_by_coords(args):
    from searches import search_coords as m
    try:
        lat = float(args.get("lat"))
        lon = float(args.get("lon"))
    except (TypeError, ValueError):
        return {"error": "нужны числовые lat и lon"}
    data = m.geolocate(lat, lon)
    return {"lat": lat, "lon": lon, "suggestions": _clip_list(data.get("suggestions", []))}


def t_geo_by_address(args):
    from searches import search_coords as m
    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "не указан адрес"}
    data = m.search_address(query)
    return {"query": query, "suggestions": _clip_list(data.get("suggestions", []))}


def t_web_search(args):
    from searches import search_google as m
    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "пустой запрос"}
    count = int(args.get("count", 5) or 5)
    count = max(1, min(count, 15))
    urls, engine = m.search_one(query, count)
    return {"query": query, "engine": engine, "results": urls}


def t_court_cases(args):
    import requests
    from searches import search_court as m
    name = str(args.get("name", "")).strip()
    if not name:
        return {"error": "не указано ФИО"}
    session = requests.Session()
    html_text = m.search_cases(session, name)
    cases = m.parse_page(html_text)
    return {"name": name, "count": m.parse_count(html_text) or len(cases),
            "cases": _clip_list(cases, 20)}


def t_local_db(args):
    from searches import search_localdb as m
    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "пустой запрос"}
    db_dir = os.getenv("LOCALDB_DIR", os.path.join(BASE_DIR, "localdb"))
    if not os.path.isdir(db_dir):
        return {"note": f"локальная БД не настроена (нет каталога {db_dir})", "matches": []}
    matches = []
    for path in m.scan_directory(db_dir):
        try:
            matches.extend(m.search_file(path, query))
        except Exception:
            continue
        if len(matches) >= 50:
            break
    return {"query": query, "count": len(matches), "matches": _clip_list(matches, 50)}


def t_intelx_phone_db(args):
    phone = str(args.get("phone", "")).strip()
    from analyzes import analyse_phone as m
    return m.query_saverudata(m.clean_phone(phone))


def t_photo_analysis(args):
    """Extract photo metadata and resolve real GPS coordinates when available."""
    path = str(args.get("path", "")).strip().strip('"').strip("'")
    if not path:
        return {"error": "не указан путь к файлу или URL фотографии"}
    from analyzes import analyse_photo as m
    if path.lower().startswith(("http://", "https://")):
        if not m.EXIFTOOLS_KEY:
            return {"error": "для URL фотографии нужен EXIFTOOLS_API ключ в .env"}
        result = m.extract_from_url(path)
    else:
        requested_path = Path(path).expanduser()
        candidates = [requested_path]
        if not requested_path.is_absolute():
            candidates.extend([
                Path.cwd() / requested_path,
                Path(BASE_DIR) / requested_path,
                Path.home() / "Desktop" / requested_path,
                Path.home() / "Downloads" / requested_path,
            ])
            if requested_path.name == path:
                for root in (Path(BASE_DIR), Path.cwd(), Path.home() / "Desktop"):
                    if root.is_dir():
                        candidates.extend(root.rglob(requested_path.name))
        resolved = next((candidate for candidate in candidates if candidate.is_file()), None)
        if resolved is None:
            return {"error": f"файл изображения не найден: {path}", "path": path}
        path = str(resolved)
        result = m.extract_local(path)
        if result.get("error") and m.EXIFTOOLS_KEY:
            result = m.extract_from_file_api(path)
    if result.get("error"):
        return result
    metadata = result.get("metadata") or {}
    if isinstance(metadata, list):
        metadata = metadata[0] if metadata else {}
    geo = m.extract_geo(metadata)
    if not geo.get("found"):
        geo = m.extract_location_from_text(metadata)
    if geo.get("found"):
        result["geo"] = geo
        if geo.get("latitude") is not None and geo.get("longitude") is not None:
            result["geolocation"] = m.reverse_geocode(geo["latitude"], geo["longitude"])
    return result


def _tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


_S = {"type": "string"}
_N = {"type": "number"}

TOOLS = [
    _tool("lookup_phone", "Пробить телефон: оператор, регион, страна, утечки, координаты.",
          {"phone": {**_S, "description": "номер в любом формате, напр. +79991234567 или 89991234567"}}, ["phone"]),
    _tool("lookup_email", "Проверить e-mail: валидность, MX, одноразовость, репутация домена, утечки.",
          {"email": _S}, ["email"]),
    _tool("lookup_ip", "Пробить IP: геолокация, ASN/провайдер, репутация (VirusTotal, AbuseIPDB).",
          {"ip": _S}, ["ip"]),
    _tool("lookup_domain", "Домен: DNS-записи, SSL-сертификат, владелец (DaData).",
          {"domain": _S}, ["domain"]),
    _tool("dns_recon", "Глубокая DNS-разведка домена (записи, зона, DNSSEC, почтовая безопасность).",
          {"domain": _S}, ["domain"]),
    _tool("find_subdomains", "Найти поддомены домена (rapiddns, hackertarget, crt.sh).",
          {"domain": _S}, ["domain"]),
    _tool("person_inn", "Физлицо или ИП по ИНН (12 цифр).", {"inn": _S}, ["inn"]),
    _tool("person_fio", "По ФИО: ИП и компании, где человек руководитель или учредитель.",
          {"name": {**_S, "description": "Фамилия Имя Отчество"}}, ["name"]),
    _tool("company_by_inn", "Юрлицо по ИНН (10 цифр).", {"inn": _S}, ["inn"]),
    _tool("company_by_name", "Юрлица по названию.", {"name": _S}, ["name"]),
    _tool("company_by_ogrn", "Юрлицо по ОГРН.", {"ogrn": _S}, ["ogrn"]),
    _tool("company_by_kpp", "Организация по КПП.", {"kpp": _S}, ["kpp"]),
    _tool("okved_lookup", "Поиск кодов ОКВЭД по коду или описанию.", {"query": _S}, ["query"]),
    _tool("vk_profile", "Профиль ВКонтакте по id, короткому имени или ФИО.",
          {"query": {**_S, "description": "id123, durov или Имя Фамилия"}}, ["query"]),
    _tool("github_profile", "Профиль и репозитории GitHub по нику.", {"username": _S}, ["username"]),
    _tool("bank_card_bin", "Банковская карта по BIN (6–8 цифр): банк, платёжная система, страна.",
          {"bin": {**_S, "description": "первые 6–8 цифр номера карты"}}, ["bin"]),
    _tool("geo_by_coords", "Определить адрес по координатам.", {"lat": _N, "lon": _N}, ["lat", "lon"]),
    _tool("geo_by_address", "Определить координаты и данные по адресу.", {"query": _S}, ["query"]),
    _tool("web_search", "Поиск в интернете / Google Dorks. Возвращает ссылки.",
          {"query": _S, "count": {**_N, "description": "сколько результатов, 1–15"}}, ["query"]),
    _tool("court_cases", "Судебные дела по ФИО.", {"name": _S}, ["name"]),
    _tool("local_db", "Поиск по локальной базе утечек (если настроена).", {"query": _S}, ["query"]),
    _tool("intelx_phone_db", "Датасет intelx saverudata по телефону.", {"phone": _S}, ["phone"]),
    _tool("photo_analysis", "Анализ фотографии: EXIF, GPS-координаты и обратное геокодирование.",
          {"path": {**_S, "description": "путь к локальному фото или URL фотографии"}}, ["path"]),
]

HANDLERS = {
    "lookup_phone": t_lookup_phone,
    "lookup_email": t_lookup_email,
    "lookup_ip": t_lookup_ip,
    "lookup_domain": t_lookup_domain,
    "dns_recon": t_dns_recon,
    "find_subdomains": t_find_subdomains,
    "person_inn": t_person_inn,
    "person_fio": t_person_fio,
    "company_by_inn": t_company_by_inn,
    "company_by_name": t_company_by_name,
    "company_by_ogrn": t_company_by_ogrn,
    "company_by_kpp": t_company_by_kpp,
    "okved_lookup": t_okved_lookup,
    "vk_profile": t_vk_profile,
    "github_profile": t_github_profile,
    "bank_card_bin": t_bank_card_bin,
    "geo_by_coords": t_geo_by_coords,
    "geo_by_address": t_geo_by_address,
    "web_search": t_web_search,
    "court_cases": t_court_cases,
    "local_db": t_local_db,
    "intelx_phone_db": t_intelx_phone_db,
    "photo_analysis": t_photo_analysis,
}


def dispatch(name, args):
    handler = HANDLERS.get(name)
    if handler is None:
        return {"error": f"неизвестный инструмент: {name}"}
    if not isinstance(args, dict):
        args = {}
    return handler(args)
