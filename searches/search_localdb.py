import csv
import json
import os
import re
import sqlite3

from Utils.tree import add_node

SUPPORTED_EXTENSIONS = (".csv", ".json", ".txt", ".sqlite", ".sqlite3", ".db")


def scan_directory(path: str) -> list:
    files = []
    for root, dirs, names in os.walk(path):
        for name in names:
            if name.lower().endswith(SUPPORTED_EXTENSIONS):
                files.append(os.path.join(root, name))
    return sorted(files)


def iter_csv(path: str, query: str) -> list:
    results = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return results
        for row in reader:
            if any(query.lower() in str(v).lower() for v in row.values() if v is not None):
                results.append(row)
    return results


def iter_json(path: str, query: str) -> list:
    def walk(value):
        found = []
        if isinstance(value, dict):
            if any(query.lower() in str(v).lower() for v in value.values() if v is not None):
                found.append(value)
            for v in value.values():
                found.extend(walk(v))
        elif isinstance(value, list):
            for v in value:
                found.extend(walk(v))
        return found

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            data = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return walk(data)


def iter_txt(path: str, query: str) -> list:
    results = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if query.lower() in line.lower():
                results.append({"строка": i, "текст": line.rstrip("\n").rstrip("\r")})
    return results


def iter_sqlite(path: str, query: str) -> list:
    results = []
    conn = sqlite3.connect(path)
    try:
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{table}")').fetchall()]
            text_cols = [c for c in cols if c]
            if not text_cols:
                continue
            where = " OR ".join(f'CAST("{c}" AS TEXT) LIKE ?' for c in text_cols)
            pattern = f"%{query}%"
            try:
                rows = cur.execute(
                    f'SELECT * FROM "{table}" WHERE {where}',
                    [pattern] * len(text_cols),
                ).fetchall()
            except sqlite3.Error:
                continue
            for row in rows:
                record = dict(zip(cols, row))
                results.append(record)
    finally:
        conn.close()
    return results


def search_file(path: str, query: str) -> list:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        return iter_csv(path, query)
    if ext == ".json":
        return iter_json(path, query)
    if ext == ".txt":
        return iter_txt(path, query)
    if ext in (".sqlite", ".sqlite3", ".db"):
        return iter_sqlite(path, query)
    return []


def run():
    target = input("Путь к файлу или папке БД (csv/json/txt/sqlite): ").strip().strip('"').strip("'")

    if not os.path.exists(target):
        print(f"Путь не найден: {target}")
        input("\nНажмите Enter для продолжения...")
        return

    files = []
    if os.path.isdir(target):
        files = scan_directory(target)
        if not files:
            print("Поддерживаемые файлы не найдены (csv, json, txt, sqlite, sqlite3, db)")
            input("\nНажмите Enter для продолжения...")
            return
        print(f"\nНайдено файлов: {len(files)}")
        for i, f in enumerate(files, 1):
            print(f"  {i}. {f}")
        sel = input("Номера файлов через запятую или Enter для всех: ").strip()
        if sel:
            try:
                nums = {int(x) for x in re.split(r"[,\s;]+", sel) if x}
                files = [f for i, f in enumerate(files, 1) if i in nums]
            except ValueError:
                print("Некорректный ввод, ищу по всем")
    else:
        files = [target]

    query = input("Поисковый запрос: ").strip()
    if not query:
        print("Запрос не может быть пустым")
        input("\nНажмите Enter для продолжения...")
        return

    print(f"Поиск '{query}' в {len(files)} файле(ах)")
    total = 0
    broken = 0
    found_by_file = {}
    for path in files:
        try:
            matches = search_file(path, query)
        except Exception as e:
            print(f"Ошибка чтения {os.path.basename(path)}: {e}")
            continue

        if matches is None:
            broken += 1
            continue

        if matches:
            total += len(matches)
            found_by_file[os.path.basename(path)] = matches

    if found_by_file:
        add_node("Совпадения", found_by_file)

    if broken:
        print(f"Пропущено нечитаемых файлов: {broken}")

    if not total:
        print("Совпадений не найдено")

    from Utils.html_report import save_result_data
    save_result_data(f"Поиск в локальной базе: {query}", {
        "путь": target,
        "файлы": files,
        "совпадений": total,
        "непрочитанных файлов": broken,
    })

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
