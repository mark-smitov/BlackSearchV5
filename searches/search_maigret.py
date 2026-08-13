import os
import subprocess
import sys
import shutil

from Utils.tree import add_node


def find_maigret() -> str:
    for candidate in ("maigret", "maigret.exe"):
        path = shutil.which(candidate)
        if path:
            return path
    return ""


def run():
    raw = input("Введите ник для поиска: ").strip()
    if not raw:
        print('{"error": "ник не может быть пустым"}')
        input("\n  Нажмите Enter для продолжения...")
        return

    username = raw.lstrip("@").strip()

    maigret = find_maigret()
    if not maigret:
        print('{"error": "maigret не найден. Установите: pip install maigret"}')
        input("\n  Нажмите Enter для продолжения...")
        return

    print(f"\n  [*] Поиск аккаунтов по нику: {username}\n")

    cmd = [
        maigret,
        username,
        "--no-color",
        "--no-recursion",
        "--no-extracting",
        "--dns-resolver",
        "threaded",
        "--no-progressbar",
    ]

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
        print(f'{{"error": "не удалось запустить maigret: {e}"}}')
        input("\n  Нажмите Enter для продолжения...")
        return

    output = (result.stdout or "") + (result.stderr or "")
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]

    found = [ln for ln in lines if ln.startswith("[+]")]
    report = next(
        (ln for ln in lines if ln.startswith("Search by username")),
        "",
    )

    if found:
        print(f"  [OK] Найдено аккаунтов: {len(found)}\n")
        add_node("Найденные аккаунты", found)
    else:
        print("  [!] Аккаунты не найдены")

    if report:
        print(f"\n  [+] {report}")

    from Utils.html_report import save_result_data
    save_result_data(f"Поиск аккаунтов по нику: {username}", {
        "найденные аккаунты": found,
        "сводка": report,
        "код завершения": result.returncode,
    })

    input("\n  Нажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
