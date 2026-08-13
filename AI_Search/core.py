import json
import os

import requests
from dotenv import load_dotenv

from AI_Search.model import DEFAULT_HOST, DEFAULT_MODEL

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env"))

OLLAMA_KEY = (
    os.getenv("OLLAMA_CLOID")
    or os.getenv("OLLAMA_API_KEY")
    or os.getenv("OLLAMA_KEY")
    or ""
).strip()

OLLAMA_HOST = os.getenv("OLLAMA_HOST", DEFAULT_HOST).rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", DEFAULT_MODEL).strip()

TOOL_RESULT_LIMIT = 12000


class OllamaError(RuntimeError):
    pass

def is_configured() -> bool:
    return bool(OLLAMA_KEY) or "localhost" in OLLAMA_HOST or "127.0.0.1" in OLLAMA_HOST


def _headers() -> dict:
    headers = {"Content-Type": "application/json"}
    if OLLAMA_KEY:
        headers["Authorization"] = f"Bearer {OLLAMA_KEY}"
    return headers


def chat(messages, tools=None, model=None, fmt=None, temperature=None, timeout=180) -> dict:
    body = {
        "model": model or OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
    }
    if tools:
        body["tools"] = tools
    if fmt:
        body["format"] = fmt
    if temperature is not None:
        body["options"] = {"temperature": temperature}

    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/chat",
            headers=_headers(),
            json=body,
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise OllamaError(
            f"Не удалось связаться с Ollama ({OLLAMA_HOST}): {e}. "
            f"Проверьте интернет, ключ OLLAMA_CLOID и доступность ollama.com."
        ) from e

    if resp.status_code == 401:
        raise OllamaError("Ollama отклонил ключ (401). Проверьте OLLAMA_CLOID в .env.")
    if resp.status_code == 404:
        raise OllamaError(
            f"Модель '{model or OLLAMA_MODEL}' не найдена (404). "
            f"Задайте доступную модель в OLLAMA_MODEL (.env)."
        )
    if resp.status_code >= 400:
        raise OllamaError(f"Ollama вернул {resp.status_code}: {resp.text[:300]}")

    try:
        return resp.json()
    except ValueError as e:
        raise OllamaError(f"Некорректный ответ Ollama: {resp.text[:300]}") from e


def _parse_arguments(raw):
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return {}
    return {}


def run_agent(user_query, system_prompt, tools, dispatch, on_event=None,
              max_steps=8, model=None, history=None):
    messages = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_query})

    evidence = []

    for _ in range(max_steps):
        data = chat(messages, tools=tools, model=model)
        msg = data.get("message") or {}
        messages.append({
            "role": "assistant",
            "content": msg.get("content", "") or "",
            **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {}),
        })

        if msg.get("content") and on_event:
            on_event("assistant", msg["content"])

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            break

        for call in tool_calls:
            fn = call.get("function") or {}
            name = fn.get("name") or ""
            args = _parse_arguments(fn.get("arguments"))

            if on_event:
                on_event("tool_call", {"name": name, "args": args})

            try:
                result = dispatch(name, args)
            except Exception as e:  # инструмент не должен ронять весь цикл
                result = {"error": f"{type(e).__name__}: {e}"}

            evidence.append({"tool": name, "args": args, "result": result})
            if on_event:
                on_event("tool_result", {"name": name, "result": result})

            content = json.dumps(result, ensure_ascii=False, default=str)
            if len(content) > TOOL_RESULT_LIMIT:
                content = content[:TOOL_RESULT_LIMIT] + " …[обрезано]"
            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": content,
            })

    return messages, evidence


def synthesize_dossier(messages, schema_hint, model=None):
    ask = list(messages) + [{
        "role": "user",
        "content": (
            "Сформируй итоговое досье по всем собранным данным. " + schema_hint
        ),
    }]
    data = chat(ask, fmt="json", temperature=0, model=model)
    content = (data.get("message") or {}).get("content", "") or ""
    return _extract_json(content)


def _extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1] if text.count("```") >= 2 else text.strip("`")
        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except (ValueError, TypeError):
            return {}
    return {}
