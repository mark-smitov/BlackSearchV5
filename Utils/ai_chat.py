import os
import threading
import webbrowser

from AI_Search import core as ai_core
from AI_Search.prompt import SYSTEM_PROMPT_CHAT
from AI_Search.ai import TOOLS, dispatch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAT_TEMPLATE = os.path.join(BASE_DIR, "Templates", "chat.html")

_QUIT = {"exit", "quit", "q", "выход", "выйти", "стоп"}


def _short(value, limit=100) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[:limit] + "..."


def _terminal_tracer(kind, payload):
    if kind == "tool_call":
        name = payload.get("name", "?")
        args = payload.get("args") or {}
        print(f"   > {name}({_short(args, 80)})")
    elif kind == "tool_result":
        result = payload.get("result")
        if isinstance(result, dict) and result.get("error"):
            print(f"     X {_short(result['error'], 80)}")
        else:
            print("     OK")


def run_terminal():
    print("ИИ-чат - терминал")
    print("Задавайте вопросы. Команды выхода: exit / выход.")
    print("Ассистент сам вызывает инструменты BlackSearch при необходимости.")
    print()

    history = []
    while True:
        try:
            user = input("Вы > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nВыход из чата.")
            break
        if not user:
            continue
        if user.lower() in _QUIT:
            print("Выход из чата.")
            break

        try:
            print("Ассистент думает...")
            messages, _ = ai_core.run_agent(
                user_query=user,
                system_prompt=SYSTEM_PROMPT_CHAT,
                tools=TOOLS,
                dispatch=dispatch,
                on_event=_terminal_tracer,
                max_steps=6,
                history=history,
            )
        except ai_core.OllamaError as e:
            print(f"Ошибка: {e}\n")
            continue
        except Exception as e:
            print(f"Непредвиденная ошибка: {type(e).__name__}: {e}\n")
            continue

        reply = next((m.get("content") for m in reversed(messages)
                      if m.get("role") == "assistant" and m.get("content")), "")
        print()
        print("-" * 40)
        print(reply or "(пустой ответ)")
        print("-" * 40)
        print()
        history = messages[1:]

    input("\nНажмите Enter для продолжения...")


def build_app():
    from flask import Flask, jsonify, request

    state = {"history": []}
    app = Flask(__name__)

    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.logger.disabled = True

    @app.route("/")
    def index():
        with open(CHAT_TEMPLATE, "r", encoding="utf-8") as f:
            page = f.read()
        return page.replace("{{model}}", ai_core.OLLAMA_MODEL)

    @app.route("/api/chat", methods=["POST"])
    def api_chat():
        payload = request.get_json(silent=True) or {}
        message = str(payload.get("message", "")).strip()
        if not message:
            return jsonify({"error": "пустое сообщение"})

        used = []

        def collect(kind, data):
            if kind == "tool_call":
                used.append({
                    "name": data.get("name", "?"),
                    "arg": _short(data.get("args") or {}, 60),
                })

        try:
            messages, _ = ai_core.run_agent(
                user_query=message,
                system_prompt=SYSTEM_PROMPT_CHAT,
                tools=TOOLS,
                dispatch=dispatch,
                on_event=collect,
                max_steps=6,
                history=state["history"],
            )
        except ai_core.OllamaError as e:
            return jsonify({"error": str(e)})
        except Exception as e:
            return jsonify({"error": f"{type(e).__name__}: {e}"})

        reply = next((m.get("content") for m in reversed(messages)
                      if m.get("role") == "assistant" and m.get("content")), "")
        state["history"] = messages[1:]
        return jsonify({"reply": reply, "tools": used})

    @app.route("/api/reset", methods=["POST"])
    def api_reset():
        state["history"] = []
        return jsonify({"ok": True})

    return app


def run_web():
    try:
        import flask
    except ImportError:
        print("Flask не установлен - веб-режим недоступен.")
        print("Установите: pip install flask")
        input("\nНажмите Enter для продолжения...")
        return

    if not os.path.exists(CHAT_TEMPLATE):
        print(f"Не найден шаблон интерфейса: {CHAT_TEMPLATE}")
        input("\nНажмите Enter для продолжения...")
        return

    host = os.getenv("AI_CHAT_HOST", "127.0.0.1")
    port = int(os.getenv("AI_CHAT_PORT", "8765"))
    app = build_app()

    url = f"http://{host}:{port}/"
    print("ИИ-чат - веб")
    print(f"Сервер запущен: {url}")
    print("Открываю браузер... Для остановки нажмите Ctrl+C.")
    print()

    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        app.run(host=host, port=port, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        pass
    except OSError as e:
        print(f"Не удалось запустить сервер на {host}:{port}: {e}")
        print("Задайте другой порт в AI_CHAT_PORT (.env).")
    print("\nВеб-сервер остановлен.")
    input("\nНажмите Enter для продолжения...")


def run():
    print("ИИ-чат BlackSearch")
    if not ai_core.is_configured():
        print("Не задан ключ Ollama. Пропишите OLLAMA_CLOID в .env")
        print("или укажите локальный OLLAMA_HOST.")
        input("\nНажмите Enter для продолжения...")
        return

    print("  1 - в терминале")
    print("  2 - в браузере (веб-интерфейс)")
    mode = input("\nВыбор (1/2, по умолчанию 1): ").strip()

    if mode == "2":
        run_web()
    else:
        run_terminal()


if __name__ == "__main__":
    run()
