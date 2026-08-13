import os
from datetime import datetime

from Utils.html_report import load_result_data

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )
    _REPORTLAB_OK = True
except Exception:
    _REPORTLAB_OK = False
    colors = None


FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"


def _register_fonts():
    global FONT, FONT_BOLD
    fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    candidates = [
        ("Arial", "arial.ttf", "arialbd.ttf"),
        ("Tahoma", "tahoma.ttf", "tahomabd.ttf"),
        ("Verdana", "verdana.ttf", "verdanab.ttf"),
    ]
    for name, regular, bold in candidates:
        reg_path = os.path.join(fonts_dir, regular)
        bold_path = os.path.join(fonts_dir, bold)
        if not os.path.exists(reg_path):
            continue
        try:
            pdfmetrics.registerFont(TTFont(name, reg_path))
            bold_name = name
            if os.path.exists(bold_path):
                bold_name = f"{name}-Bold"
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
            FONT, FONT_BOLD = name, bold_name
            return
        except Exception:
            continue


if _REPORTLAB_OK:
    INK = colors.HexColor("#16181a")
    INK_SOFT = colors.HexColor("#303538")
    MUTED = colors.HexColor("#5c6166")
    RULE = colors.HexColor("#c9ccd0")
    SHADE = colors.HexColor("#f4f5f6")
    STAMP = colors.HexColor("#7d2a24")
    LINK = colors.HexColor("#1f6feb")


def _styles():
    return {
        "title": ParagraphStyle("title", fontName=FONT_BOLD, fontSize=15,
                                leading=19, textColor=INK, spaceAfter=2),
        "subtitle": ParagraphStyle("subtitle", fontName=FONT, fontSize=8,
                                   leading=11, textColor=MUTED, spaceAfter=10),
        "section": ParagraphStyle("section", fontName=FONT_BOLD, fontSize=9.5,
                                  leading=13, textColor=INK, spaceBefore=12, spaceAfter=4),
        "key": ParagraphStyle("key", fontName=FONT_BOLD, fontSize=8.5,
                              leading=11, textColor=INK_SOFT),
        "val": ParagraphStyle("val", fontName=FONT, fontSize=9,
                             leading=12, textColor=INK, wordWrap="CJK"),
        "listhead": ParagraphStyle("listhead", fontName=FONT_BOLD, fontSize=7.5,
                                   leading=10, textColor=MUTED, spaceBefore=2, spaceAfter=2),
        "note": ParagraphStyle("note", fontName=FONT, fontSize=8,
                              leading=11, textColor=INK_SOFT),
        "metalabel": ParagraphStyle("metalabel", fontName=FONT, fontSize=6.5,
                                    leading=9, textColor=MUTED),
        "metaval": ParagraphStyle("metaval", fontName=FONT, fontSize=9,
                                  leading=12, textColor=INK),
    }


def _esc(value) -> str:
    return (str("" if value is None else value)
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _scalar(value, style):
    s = str("" if value is None else value)
    esc = _esc(s)
    if s.startswith(("http://", "https://")):
        return Paragraph(f'<a href="{esc}" color="#1f6feb">{esc}</a>', style)
    return Paragraph(esc, style)


def _is_scalar(v) -> bool:
    return not isinstance(v, (dict, list))


def _render(data, width, st):
    if isinstance(data, dict):
        return [_dict_table(data, width, st)]
    if isinstance(data, list):
        return _list_flowables(data, width, st)
    return [_scalar(data, st["val"])]


def _table_rows(data, st, prefix=""):
    rows = []
    for k, v in data.items():
        if v is None or v == "" or v == [] or v == {}:
            continue
        name = k if not prefix else f"{prefix}.{k}"
        if isinstance(v, dict):
            rows.append([Paragraph(_esc(name), st["key"]), Paragraph("", st["val"])])
            rows.extend(_table_rows(v, st, name))
        elif isinstance(v, list):
            if all(_is_scalar(x) for x in v):
                rows.append([Paragraph(_esc(name), st["key"]),
                             Paragraph(_esc(", ".join(str(x) for x in v)), st["val"])])
            else:
                rows.append([Paragraph(_esc(name), st["key"]),
                             Paragraph(f"записей: {len(v)}", st["val"])])
                for i, item in enumerate(v, 1):
                    if isinstance(item, dict):
                        rows.extend(_table_rows(item, st, f"{name}[{i}]"))
                    else:
                        rows.append([Paragraph(_esc(f"{name}[{i}]"), st["key"]),
                                     Paragraph(_esc(str(item)), st["val"])])
        else:
            rows.append([Paragraph(_esc(name), st["key"]), _scalar(v, st["val"])])
    return rows


def _dict_table(data, width, st):
    key_w = min(52 * mm, max(28 * mm, width * 0.32))
    val_w = width - key_w
    rows = _table_rows(data, st)
    if not rows:
        return Paragraph("—", st["val"])
    table = Table(rows, colWidths=[key_w, val_w], splitByRow=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, RULE),
        ("BACKGROUND", (0, 0), (0, -1), SHADE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _list_flowables(data, width, st):
    if not data:
        return [Paragraph("—", st["val"])]
    if all(_is_scalar(x) for x in data):
        return [_scalar(f"• {x}" if not str(x).startswith("http") else x, st["val"])
                for x in data]
    out = []
    for i, item in enumerate(data, 1):
        out.append(Paragraph(f"ЗАПИСЬ {i}", st["listhead"]))
        out.extend(_render(item, width, st))
        out.append(Spacer(1, 4))
    return out


def _decorate(canvas, doc):
    canvas.saveState()
    w, h = A4
    left, right = 18 * mm, w - 18 * mm

    canvas.setFillColor(INK)
    canvas.setFont(FONT_BOLD, 8)
    canvas.drawString(left, h - 14 * mm, "BLACKSEARCH · OSINT")
    canvas.setFont(FONT_BOLD, 7.5)
    canvas.setFillColor(STAMP)
    mark = "ДЛЯ СЛУЖЕБНОГО ПОЛЬЗОВАНИЯ"
    tw = canvas.stringWidth(mark, FONT_BOLD, 7.5)
    canvas.setStrokeColor(STAMP)
    canvas.rect(right - tw - 8, h - 15.4 * mm, tw + 8, 5.2 * mm, stroke=1, fill=0)
    canvas.drawString(right - tw - 4, h - 14 * mm, mark)
    canvas.setStrokeColor(INK)
    canvas.setLineWidth(1)
    canvas.line(left, h - 16.4 * mm, right, h - 16.4 * mm)

    canvas.setStrokeColor(INK)
    canvas.line(left, 15 * mm, right, 15 * mm)
    canvas.setFont(FONT, 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(left, 11.5 * mm,
                      "Отчёт сформирован автоматически: BlackSearch V5 · модуль report_pdf")
    canvas.drawRightString(right, 11.5 * mm, f"Лист {doc.page}")
    canvas.restoreState()


def build_pdf(title: str, data, saved_at=None, out_path=None) -> str:
    if not _REPORTLAB_OK:
        raise RuntimeError("reportlab не установлен — PDF-отчёт недоступен")
    _register_fonts()
    st = _styles()

    os.makedirs(REPORT_DIR, exist_ok=True)
    if out_path is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(REPORT_DIR, f"report_{ts}.pdf")

    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=24 * mm, bottomMargin=20 * mm,
        title=str(title), author="BlackSearch V5",
    )
    content_w = A4[0] - 36 * mm

    story = [
        Paragraph(_esc(title), st["title"]),
        Paragraph("АНАЛИТИЧЕСКОЕ ДОСЬЕ ПО РЕЗУЛЬТАТАМ ПОИСКА", st["subtitle"]),
    ]

    made = datetime.now().strftime("%d.%m.%Y %H:%M")
    meta_cells = [
        [Paragraph("ДАТА СОСТАВЛЕНИЯ", st["metalabel"]),
         Paragraph("МЕТОД СБОРА", st["metalabel"])],
        [Paragraph(made, st["metaval"]),
         Paragraph("Открытые источники", st["metaval"])],
    ]
    if saved_at:
        meta_cells[0].insert(1, Paragraph("ДАННЫЕ ОТ", st["metalabel"]))
        meta_cells[1].insert(1, Paragraph(_esc(saved_at), st["metaval"]))
    cols = len(meta_cells[0])
    meta_table = Table(meta_cells, colWidths=[content_w / cols] * cols)
    meta_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, RULE),
        ("BACKGROUND", (0, 0), (-1, 0), SHADE),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(Spacer(1, 4))
    story.append(meta_table)

    story.append(Paragraph("1. СВЕДЕНИЯ ОБ ОБЪЕКТЕ", st["section"]))
    story.append(HRFlowable(width="100%", thickness=0.5, color=RULE, spaceAfter=6))
    story.extend(_render(data, content_w, st))

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.5, color=RULE, spaceAfter=6))
    story.append(Paragraph(
        "Данные получены из открытых источников и отражают состояние на момент "
        "выгрузки. Значения могут быть неполными или неактуальными; критичные "
        "сведения требуют независимой проверки.", st["note"]))

    doc.build(story, onFirstPage=_decorate, onLaterPages=_decorate)
    return out_path


def save_pdf(title: str, data, saved_at=None) -> str:
    return build_pdf(title, data, saved_at=saved_at)


def run():
    if not _REPORTLAB_OK:
        print("Библиотека reportlab не установлена — PDF-отчёт недоступен.")
        print("Установите её:  pip install reportlab")
        input("\nНажмите Enter для продолжения...")
        return

    payload = load_result_data()
    if not payload or not payload.get("data"):
        print("Нет сохранённых данных. Сначала выполните поиск в любом модуле.")
        input("\nНажмите Enter для продолжения...")
        return

    title = payload.get("source", "Отчёт")
    data = payload.get("data")
    saved_at = payload.get("saved_at", "неизвестно")

    print(f"\n  Данные из модуля: {title}")
    print(f"  Сохранено: {saved_at}")

    answer = input("\nСформировать PDF отчёт? (y/n): ").strip().lower()
    if answer not in ("y", "д", "yes", "да"):
        return

    try:
        path = save_pdf(title, data, saved_at=saved_at)
        print(f"Отчёт сохранён: {path}")
    except Exception as e:
        print(f"Ошибка при сохранении отчёта: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
