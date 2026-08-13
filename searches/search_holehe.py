import os
import re
import shutil
import subprocess

from Utils.tree import add_node


def find_holehe() -> str:
    for candidate in ("holehe", "holehe.exe"):
        path = shutil.which(candidate)
        if path:
            return path
    return ""


def run():
    raw = input("Введите email для поиска: ").strip()
    if not raw:
        print('{"error": "email не может быть пустым"}')
        input("\n  Нажмите Enter для продолжения...")
        return

    email = raw.lower().strip()

    if "@" not in email or "." not in email.split("@")[1]:
        print('{"error": "неверный формат email"}')
        input("\n  Нажмите Enter для продолжения...")
        return

    holehe = find_holehe()
    if not holehe:
        print('{"error": "holehe не найден. Установите: pip install holehe"}')
        input("\n  Нажмите Enter для продолжения...")
        return

    print(f"\n  [*] Поиск аккаунтов по email: {email}\n")

    cmd = [holehe, email, "--only-used", "--no-color", "--no-clear"]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            check=False,
        )
    except OSError as e:
        print(f'{{"error": "не удалось запустить holehe: {e}"}}')
        input("\n  Нажмите Enter для продолжения...")
        return

    output = (result.stdout or "") + (result.stderr or "")
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]

    progress_re = re.compile(r"^\d+%\|")
    found = [
        ln.lstrip("[+] ").strip()
        for ln in lines
        if ln.startswith("[+]") and not progress_re.match(ln)
        and "Email used" not in ln
    ]
    summary = next(
        (ln for ln in lines if re.match(r"^\d+ websites checked", ln)),
        "",
    )

    if found:
        print(f"  [OK] Найдено сервисов с аккаунтом: {len(found)}\n")
        add_node("Сервисы с аккаунтом", found)
    else:
        print("  [!] Аккаунты не найдены")

    if summary:
        print(f"\n  [+] {summary}")

    from Utils.html_report import save_result_data
    save_result_data(f"Поиск аккаунтов по e-mail: {email}", {
        "найденные сервисы": found,
        "сводка": summary,
        "код завершения": result.returncode,
    })

    input("\n  Нажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
