import html
import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEMPLATE_DIR = os.path.join(BASE_DIR, "Templates")
TEMPLATE_PATH = os.path.join(TEMPLATE_DIR, "template.html")
REPORT_DIR = os.path.join(BASE_DIR, "reports")
STATE_PATH = os.path.join(REPORT_DIR, "last_result.json")


def escape(value):
    return html.escape(str(value))


def render_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return render_tree(value)
    return escape(value)


IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp")


def is_image_url(value) -> bool:
    if not isinstance(value, str) or not value.startswith(("http://", "https://")):
        return False
    path = value.split("?", 1)[0].split("#", 1)[0].lower()
    return path.endswith(IMAGE_EXTENSIONS)


def render_key_value(key: str, value) -> str:
    if is_image_url(value):
        return render_photo(value, key)
    return render_value(value)


def render_photo(url: str, alt: str) -> str:
    src = escape(url)
    return f"<a class=\"shot\" href=\"{src}\" target=\"_blank\" rel=\"noreferrer\"><img class=\"photo\" src=\"{src}\" alt=\"{escape(alt)}\"></a>"


def is_photo_record(item) -> bool:
    return isinstance(item, dict) and is_image_url(item.get("url"))


def render_caption_line(key: str, value) -> str:
    if isinstance(value, str) and value.startswith(("http://", "https://")):
        body = f"<a href=\"{escape(value)}\" target=\"_blank\" rel=\"noreferrer\">{escape(value)}</a>"
    else:
        body = escape(value)
    return f"<div><span class=\"cap-key\">{escape(key)}:</span> {body}</div>"


def render_gallery(items: list) -> str:
    figures = []
    for i, item in enumerate(items, 1):
        meta = {k: v for k, v in item.items() if k != "url" and v not in (None, "", [], {})}
        caption = "".join(render_caption_line(k, v) for k, v in meta.items())
        figures.append(
            f"<figure class=\"card\">"
            f"<span class=\"card-no\">{i}</span>"
            f"{render_photo(item['url'], f'Фотоматериал {i}')}"
            f"<figcaption>{caption}</figcaption>"
            f"</figure>"
        )
    return f"<div class=\"gallery\">{''.join(figures)}</div>"


def render_tree(data) -> str:
    if isinstance(data, dict):
        rows = []
        for key, value in data.items():
            if value is None or value == "":
                continue
            rows.append(f"<tr><td class=\"key\">{escape(key)}</td><td>{render_key_value(key, value)}</td></tr>")
        return f"<table>{''.join(rows)}</table>"
    if isinstance(data, list):
        if data and all(is_photo_record(item) for item in data):
            return render_gallery(data)
        items = []
        for i, item in enumerate(data, 1):
            label = f"<div class=\"list-title\">{i}</div>" if isinstance(item, (dict, list)) else ""
            items.append(f"<li>{label}{render_value(item)}</li>")
        return f"<ul>{''.join(items)}</ul>"
    return escape(data)


def split_galleries(data):
    if not isinstance(data, dict):
        return data, []

    rest, galleries = {}, []
    for key, value in data.items():
        if isinstance(value, list) and value and all(is_photo_record(v) for v in value):
            galleries.append((key, value))
        else:
            rest[key] = value
    return rest, galleries


def build_html(title: str, data) -> str:
    if not os.path.exists(TEMPLATE_PATH):
        raise FileNotFoundError(f"Шаблон не найден: {TEMPLATE_PATH}")

    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        template = f.read()

    rest, galleries = split_galleries(data)
    parts = [render_tree(rest)]
    for number, (key, photos) in enumerate(galleries, start=2):
        parts.append(f"<h2 class=\"section\">{number}. {escape(key)} ({len(photos)})</h2>")
        parts.append(render_gallery(photos))

    content = "".join(parts)
    meta = datetime.now().strftime("%d.%m.%Y %H:%M")

    return template.replace("{{title}}", escape(title)).replace("{{meta}}", meta).replace("{{content}}", content)


def save_html(title: str, data) -> str:
    os.makedirs(REPORT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"report_{ts}.html"
    path = os.path.join(REPORT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_html(title, data))
    return path


def save_result_data(source: str, data) -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)
    payload = {
        "source": source,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "data": data,
    }
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)


def load_result_data() -> dict:
    if not os.path.exists(STATE_PATH):
        return {}
    with open(STATE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)
