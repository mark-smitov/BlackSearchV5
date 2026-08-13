from Utils.html_report import load_result_data, save_html


def run():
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

    answer = input("\nСформировать HTML отчёт? (y/n): ").strip().lower()
    if answer not in ("y", "д", "yes", "да"):
        return

    try:
        path = save_html(title, data)
        print(f"Отчёт сохранён: {path}")
    except Exception as e:
        print(f"Ошибка при сохранении отчёта: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
