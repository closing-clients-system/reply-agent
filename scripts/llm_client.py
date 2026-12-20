#!/usr/bin/env python3
"""Unified OpenRouter + OpenAI chat client for the CCS Reply Agent."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import OUTPUT, env, env_bool, load_env, utc_now

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"

# Rough public list prices used only for local cost logging.
COST_PER_MILLION = {
    "deepseek/deepseek-v4-flash": {"prompt": 0.05, "completion": 0.10},
    "gpt-4o-mini": {"prompt": 0.15, "completion": 0.60},
    "gpt-4.1-mini": {"prompt": 0.40, "completion": 1.60},
}


class LLMError(RuntimeError):
    pass


def provider_config(provider: str | None = None) -> dict[str, str]:
    load_env()
    chosen = (provider or env("LLM_PROVIDER", "openrouter")).lower()
    if chosen not in {"openrouter", "openai"}:
        raise LLMError(f"Unsupported LLM_PROVIDER: {chosen}")
    if chosen == "openrouter":
        return {
            "provider": "openrouter",
            "url": OPENROUTER_URL,
            "api_key": env("OPENROUTER_API_KEY"),
            "model": env("OPENROUTER_MODEL", "deepseek/deepseek-v4-flash"),
        }
    return {
        "provider": "openai",
        "url": OPENAI_URL,
        "api_key": env("OPENAI_API_KEY"),
        "model": env("OPENAI_MODEL", "gpt-4o-mini"),
    }


def _headers(cfg: dict[str, str]) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    if cfg["provider"] == "openrouter":
        headers["HTTP-Referer"] = "https://closingclients.example"
        headers["X-Title"] = "CCS Reply Agent"
    return headers


def _estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    rates = COST_PER_MILLION.get(model, {"prompt": 0.20, "completion": 0.40})
    return (prompt_tokens * rates["prompt"] + completion_tokens * rates["completion"]) / 1_000_000


def _log_usage(record: dict[str, Any]) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / "llm-usage.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=True) + "\n")


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    return json.loads(text)


def chat(
    messages: list[dict[str, str]],
    *,
    json_mode: bool = False,
    temperature: float = 0.2,
    dry_run: bool = False,
    dry_run_payload: dict[str, Any] | None = None,
    retries: int = 3,
    timeout: int = 60,
) -> dict[str, Any]:
    """Call the configured LLM. Returns {text, json, usage, provider, model}."""
    load_env()
    if dry_run:
        payload = dry_run_payload or {"ok": True, "dry_run": True}
        text = json.dumps(payload) if json_mode else str(payload.get("text") or "")
        return {
            "text": text,
            "json": payload if json_mode else None,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0},
            "provider": "dry-run",
            "model": "dry-run",
        }

    cfg = provider_config()
    if not cfg["api_key"]:
        fallback = env_bool("LLM_FALLBACK", False)
        other = "openai" if cfg["provider"] == "openrouter" else "openrouter"
        other_cfg = provider_config(other)
        if fallback and other_cfg["api_key"]:
            cfg = other_cfg
        else:
            key_name = "OPENROUTER_API_KEY" if cfg["provider"] == "openrouter" else "OPENAI_API_KEY"
            raise LLMError(f"Missing {key_name}. Set it in .env or pass --dry-run.")

    body: dict[str, Any] = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if cfg["provider"] == "openrouter":
        body["reasoning"] = {"enabled": False}

    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            response = requests.post(
                cfg["url"],
                headers=_headers(cfg),
                json=body,
                timeout=timeout,
            )
            if response.status_code in {401, 403}:
                raise LLMError(
                    f"{cfg['provider']} auth error ({response.status_code}). Check the API key."
                )
            if response.status_code == 429:
                raise LLMError(f"{cfg['provider']} quota or rate limit (429).")
            if response.status_code >= 500:
                raise requests.HTTPError(f"server error {response.status_code}")
            if response.status_code >= 400:
                raise LLMError(
                    f"{cfg['provider']} request failed ({response.status_code}): {response.text[:400]}"
                )
            data = response.json()
            text = (
                data.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )
            usage = data.get("usage") or {}
            prompt_tokens = int(usage.get("prompt_tokens") or 0)
            completion_tokens = int(usage.get("completion_tokens") or 0)
            cost = _estimate_cost(cfg["model"], prompt_tokens, completion_tokens)
            parsed = None
            if json_mode:
                try:
                    parsed = _extract_json(text)
                except json.JSONDecodeError:
                    if attempt == 1:
                        messages = list(messages) + [
                            {
                                "role": "user",
                                "content": "Return valid JSON only. No markdown fences.",
                            }
                        ]
                        last_error = LLMError("Invalid JSON from model")
                        continue
                    raise LLMError("Model returned invalid JSON after retry.")
            record = {
                "ts": utc_now(),
                "provider": cfg["provider"],
                "model": cfg["model"],
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost_usd": round(cost, 6),
            }
            _log_usage(record)
            return {
                "text": text,
                "json": parsed,
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "cost_usd": cost,
                },
                "provider": cfg["provider"],
                "model": cfg["model"],
            }
        except LLMError:
            raise
        except (requests.RequestException, json.JSONDecodeError, KeyError, IndexError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            raise LLMError(f"LLM request failed after {retries} attempts: {exc}") from exc
    raise LLMError(f"LLM request failed: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser(description="CCS Reply Agent LLM client")
    parser.add_argument("--prompt", default="Reply with JSON {\"ok\": true}")
    parser.add_argument("--json-mode", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = chat(
        [{"role": "user", "content": args.prompt}],
        json_mode=args.json_mode,
        dry_run=args.dry_run,
        dry_run_payload={"ok": True, "dry_run": True},
    )
    safe = {
        "provider": result["provider"],
        "model": result["model"],
        "usage": result["usage"],
        "text": result["text"],
    }
    print(json.dumps(safe, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
