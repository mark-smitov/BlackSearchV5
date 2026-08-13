import json

from AI_Search import core as ai_core
from AI_Search.prompt import SYSTEM_PROMPT_SEARCH, DOSSIER_SCHEMA_HINT
from AI_Search.ai import TOOLS, dispatch
from Utils.html_report import save_result_data


def _print_dossier(dossier: dict) -> None:
    from Utils.tree import print_tree

    title = dossier.get("title") or "Досье по результатам ИИ-поиска"
    summary = " ".join(str(dossier.get("summary") or "-").split())

    sections = {"Сводка": summary}

    findings = dossier.get("findings") or []
    if findings:
        sections["Установленные факты"] = findings

    entities = dossier.get("entities") or []
    relations = dossier.get("relations") or []
    locations = dossier.get("locations") or []
    sections["Граф связей"] = (
        f"сущностей: {len(entities)} | связей: {len(relations)} | "
        f"точек на карте: {len(locations)}"
    )

    gaps = dossier.get("gaps") or []
    if gaps:
        sections["Не подтверждено / пробелы"] = gaps

    print()
    print_tree({title: sections})


def run():
    if not ai_core.is_configured():
        print("Не задан ключ Ollama. Пропишите OLLAMA_CLOID в .env")
        print("или укажите локальный OLLAMA_HOST.")
        input("\nНажмите Enter для продолжения...")
        return

    query = input("\nВведите запрос: ").strip()
    if not query:
        print("Пустой запрос.")
        input("\nНажмите Enter для продолжения...")
        return

    try:
        messages, evidence = ai_core.run_agent(
            user_query=query,
            system_prompt=SYSTEM_PROMPT_SEARCH,
            tools=TOOLS,
            dispatch=dispatch,
            on_event=lambda kind, payload: None,
            max_steps=8,
        )
    except ai_core.OllamaError as e:
        print(f"\n{e}")
        input("\nНажмите Enter для продолжения...")
        return
    except Exception as e:
        print(f"\nНепредвиденная ошибка: {type(e).__name__}: {e}")
        input("\nНажмите Enter для продолжения...")
        return

    dossier = {}
    try:
        dossier = ai_core.synthesize_dossier(messages, DOSSIER_SCHEMA_HINT)
    except ai_core.OllamaError as e:
        print(f"Не удалось собрать структурированное досье: {e}")

    if not dossier:
        last = next((m.get("content") for m in reversed(messages)
                     if m.get("role") == "assistant" and m.get("content")), "")
        print()
        print("-" * 40)
        print("Ответ агента:")
        print(last or "Агент не вернул результата.")
        print("-" * 40)
        input("\nНажмите Enter для продолжения...")
        return

    _print_dossier(dossier)

    try:
        save_result_data(f"ИИ-поиск: {query}", dossier)
    except Exception as e:
        print(f"Не удалось сохранить результат: {e}")

    answer = input("\nСформировать HTML-отчет (досье + граф связей + карта)? (y/n): ").strip().lower()
    if answer in ("y", "д", "yes", "да", ""):
        try:
            from Utils.report_ai import save_ai_report
            path = save_ai_report(dossier, query)
            print(f"Отчет сохранен: {path}")
        except Exception as e:
            print(f"Ошибка при формировании отчета: {e}")

    input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    run()
