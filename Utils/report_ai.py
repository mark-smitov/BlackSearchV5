import html
import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.path.join(BASE_DIR, "Templates", "ai_template.html")
REPORT_DIR = os.path.join(BASE_DIR, "reports")

_CONF_CLASS = {
    "высокая": "high", "high": "high",
    "средняя": "med", "medium": "med", "средний": "med",
    "низкая": "low", "low": "low",
}

_LS, _PS = chr(0x2028), chr(0x2029)


def _esc(value) -> str:
    return html.escape("" if value is None else str(value))


def _safe_json(obj) -> str:
    text = json.dumps(obj, ensure_ascii=False, default=str)
    return (text.replace("</", "<\\/")
                .replace(_LS, "\\u2028")
                .replace(_PS, "\\u2029"))


def _render_findings(findings) -> str:
    if not findings:
        return "<p class=\"fallback\">Достоверных фактов по запросу не собрано.</p>"
    rows = [
        "<tr><th>Факт</th><th>Значение</th><th>Источник</th><th>Достоверность</th></tr>"
    ]
    for f in findings:
        if not isinstance(f, dict):
            f = {"value": f}
        conf = str(f.get("confidence", "")).strip().lower()
        cls = _CONF_CLASS.get(conf)
        badge = (f"<span class=\"conf {cls}\">{_esc(f.get('confidence'))}</span>"
                 if cls else _esc(f.get("confidence")))
        rows.append(
            "<tr>"
            f"<td class=\"key\">{_esc(f.get('label'))}</td>"
            f"<td>{_esc(f.get('value'))}</td>"
            f"<td>{_esc(f.get('source'))}</td>"
            f"<td>{badge}</td>"
            "</tr>"
        )
    return f"<table>{''.join(rows)}</table>"


def _render_gaps(gaps) -> str:
    if not gaps:
        return "<li>Существенных пробелов не выявлено.</li>"
    return "".join(f"<li>{_esc(g)}</li>" for g in gaps)


def _node_title(entity) -> str:
    parts = [f"тип: {entity.get('type', 'other')}"]
    attrs = entity.get("attributes") or {}
    if isinstance(attrs, dict):
        for k, v in attrs.items():
            if v not in (None, "", [], {}):
                parts.append(f"{k}: {v}")
    return " | ".join(str(p) for p in parts)


def _build_graph(dossier) -> dict:
    entities = dossier.get("entities") or []
    nodes, ids = [], set()
    for e in entities:
        if not isinstance(e, dict):
            continue
        nid = str(e.get("id") or e.get("label") or "").strip()
        if not nid or nid in ids:
            continue
        ids.add(nid)
        nodes.append({
            "id": nid,
            "label": str(e.get("label") or nid),
            "type": str(e.get("type") or "other"),
            "title": _node_title(e),
        })
    edges = []
    for r in dossier.get("relations") or []:
        if not isinstance(r, dict):
            continue
        src, dst = str(r.get("from") or ""), str(r.get("to") or "")
        if src in ids and dst in ids:
            edges.append({"from": src, "to": dst, "label": str(r.get("label") or "")})
    return {"nodes": nodes, "edges": edges}


def _build_places(dossier) -> list:
    places = []
    for loc in dossier.get("locations") or []:
        if not isinstance(loc, dict):
            continue
        try:
            lat, lon = float(loc.get("lat")), float(loc.get("lon"))
        except (TypeError, ValueError):
            continue
        places.append({
            "label": str(loc.get("label") or ""),
            "address": str(loc.get("address") or ""),
            "lat": lat, "lon": lon,
        })
    return places


def build_ai_report(dossier: dict, query: str) -> str:
    if not os.path.exists(TEMPLATE_PATH):
        raise FileNotFoundError(f"Шаблон не найден: {TEMPLATE_PATH}")
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        template = f.read()

    dossier = dossier or {}
    graph = _build_graph(dossier)
    places = _build_places(dossier)
    title = dossier.get("title") or "Досье по результатам ИИ-поиска"
    summary = dossier.get("summary") or "Аналитическое резюме недоступно."

    replacements = {
        "{{title}}": _esc(title),
        "{{meta}}": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "{{query}}": _esc(query),
        "{{summary}}": _esc(summary),
        "{{findings}}": _render_findings(dossier.get("findings")),
        "{{gaps}}": _render_gaps(dossier.get("gaps")),
        "{{graph_data}}": _safe_json(graph),
        "{{map_data}}": _safe_json(places),
        "{{entity_count}}": str(len(graph["nodes"])),
        "{{relation_count}}": str(len(graph["edges"])),
    }
    for token, value in replacements.items():
        template = template.replace(token, value)
    return template


def save_ai_report(dossier: dict, query: str) -> str:
    os.makedirs(REPORT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(REPORT_DIR, f"ai_report_{ts}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_ai_report(dossier, query))
    return path
