"""Proveedores de modelos de lenguaje intercambiables para el asistente.

El resto del asistente habla un formato neutro (`Turn`, `ToolCall`, `LlmReply`) y cada proveedor
lo traduce al suyo:

- `AnthropicLlm`: API de Claude con el SDK oficial (`anthropic`), con caché de prompt.
- `OpenAICompatibleLlm`: cualquier API compatible con OpenAI Chat Completions (OpenAI, Gemini,
  DeepSeek, Mistral, OpenRouter, Ollama), con httpx.
- `FakeLlm`: respuestas guionadas para los tests (no llama a nada).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx

from app.core.config import Settings, settings

DEFAULT_ANTHROPIC_MODEL = "claude-opus-5-5"
# Modelos de Claude que aceptan el respaldo automático del servidor cuando rechazan un pedido.
_ANTHROPIC_FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


logger = logging.getLogger(__name__)

NO_CREDIT_MESSAGE = "La cuenta del proveedor de AI no tiene saldo. Cargá crédito en su consola y probá de nuevo."


def _provider_error(status_code: int, detail: str) -> LlmError:
    """Error legible para el usuario; el detalle del proveedor queda en el log (nunca trae la clave)."""
    logger.warning("El proveedor del asistente respondió %s: %s", status_code, detail[:500])
    lowered = detail.lower()
    if "credit balance" in lowered or "insufficient_quota" in lowered:
        return LlmError(NO_CREDIT_MESSAGE)
    if "free allocation" in lowered:
        # Cloudflare Workers AI: cupo gratis de 10.000 neurons por día, se renueva a las 00:00 UTC.
        return LlmError("Se terminó el cupo gratis del día del proveedor de AI. Se renueva a las 21 (hora de Argentina).")
    if status_code == 429:
        return LlmError("El asistente recibió demasiados pedidos. Probá en un minuto.")
    return LlmError(f"El proveedor del asistente respondió con un error ({status_code}).")


class LlmError(Exception):
    """El proveedor no respondió o respondió con un error. El mensaje es para el usuario."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ToolResult:
    tool_call_id: str
    content: str
    is_error: bool = False


@dataclass
class Turn:
    """Un mensaje de la conversación en formato neutro.

    `raw` guarda la respuesta tal como la devolvió el proveedor, para reenviarla sin cambios
    dentro del mismo pedido (Claude exige devolver sus bloques de razonamiento intactos).
    """

    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)
    raw: Any = None


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class LlmReply:
    text: str
    tool_calls: list[ToolCall]
    # "end": terminó; "tool_use": pide herramientas; "max_tokens": se cortó; "refusal": se negó.
    stop: Literal["end", "tool_use", "max_tokens", "refusal"]
    input_tokens: int = 0
    output_tokens: int = 0
    raw: Any = None


class Llm(Protocol):
    model: str

    def complete(
        self, *, system: str, context: str, tools: list[ToolSpec], turns: list[Turn]
    ) -> LlmReply:
        """`system` es fijo (se cachea); `context` cambia (fecha, usuario) y va después."""
        ...


# ---------------------------------------------------------------------------
# Anthropic (Claude)
# ---------------------------------------------------------------------------


class AnthropicLlm:
    def __init__(self, config: Settings) -> None:
        import anthropic

        self._anthropic = anthropic
        self.model = config.assistant_model or DEFAULT_ANTHROPIC_MODEL
        self._effort = config.assistant_effort or None
        self._max_tokens = config.assistant_max_tokens
        self._client = anthropic.Anthropic(api_key=config.assistant_api_key, timeout=120.0, max_retries=2)

    def _messages(self, turns: list[Turn]) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        for turn in turns:
            if turn.role == "user":
                messages.append({"role": "user", "content": turn.text})
            elif turn.role == "assistant":
                content = turn.raw if turn.raw is not None else turn.text
                messages.append({"role": "assistant", "content": content})
            else:
                messages.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": result.tool_call_id,
                                "content": result.content,
                                "is_error": result.is_error,
                            }
                            for result in turn.tool_results
                        ],
                    }
                )
        return messages

    def complete(self, *, system: str, context: str, tools: list[ToolSpec], turns: list[Turn]) -> LlmReply:
        anthropic = self._anthropic
        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self._max_tokens,
            # Herramientas y la parte fija del prompt quedan en caché (el orden es tools → system).
            "system": [
                {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": context},
            ],
            "tools": [
                {"name": tool.name, "description": tool.description, "input_schema": tool.parameters}
                for tool in tools
            ],
            "messages": self._messages(turns),
        }
        if self._effort:
            params["output_config"] = {"effort": self._effort}
        try:
            if self.model in _ANTHROPIC_FALLBACK_MODELS:
                # Si el modelo rechaza un pedido, el servidor lo reintenta con otro modelo.
                response = self._client.beta.messages.create(
                    **params, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
                )
            else:
                response = self._client.messages.create(**params)
        except anthropic.AuthenticationError as error:
            raise LlmError("La clave del asistente no es válida. Revisá ASSISTANT_API_KEY.") from error
        except anthropic.APIStatusError as error:
            body = error.body if isinstance(error.body, dict) else {}
            inner = body.get("error") if isinstance(body.get("error"), dict) else {}
            raise _provider_error(error.status_code, str(inner.get("message") or error)) from error
        except anthropic.APIConnectionError as error:
            raise LlmError("No se pudo conectar con el proveedor del asistente.") from error

        text = "".join(block.text for block in response.content if block.type == "text").strip()
        calls = [
            ToolCall(id=block.id, name=block.name, arguments=dict(block.input or {}))
            for block in response.content
            if block.type == "tool_use"
        ]
        stop_map = {"tool_use": "tool_use", "max_tokens": "max_tokens", "refusal": "refusal"}
        usage = response.usage
        input_tokens = (
            (usage.input_tokens or 0)
            + (getattr(usage, "cache_read_input_tokens", 0) or 0)
            + (getattr(usage, "cache_creation_input_tokens", 0) or 0)
        )
        return LlmReply(
            text=text,
            tool_calls=calls,
            stop=stop_map.get(response.stop_reason or "", "end"),  # type: ignore[arg-type]
            input_tokens=input_tokens,
            output_tokens=usage.output_tokens or 0,
            raw=response.content,
        )


# ---------------------------------------------------------------------------
# Compatibles con OpenAI Chat Completions
# ---------------------------------------------------------------------------


class OpenAICompatibleLlm:
    def __init__(self, config: Settings, *, transport: httpx.BaseTransport | None = None) -> None:
        if not config.assistant_base_url or not config.assistant_model:
            raise LlmError("Falta ASSISTANT_BASE_URL o ASSISTANT_MODEL para el proveedor compatible con OpenAI.")
        self.model = config.assistant_model
        self.max_tokens = config.assistant_max_tokens
        # La API de OpenAI rechaza `max_tokens` en sus modelos de razonamiento; el resto de los
        # compatibles (DeepSeek, Gemini, Mistral, Ollama) usa `max_tokens`.
        self._max_tokens_key = "max_completion_tokens" if "api.openai.com" in config.assistant_base_url else "max_tokens"
        headers = {"Authorization": f"Bearer {config.assistant_api_key}"} if config.assistant_api_key else {}
        self._http = httpx.Client(
            base_url=config.assistant_base_url.rstrip("/"), headers=headers, timeout=120.0, transport=transport
        )

    @staticmethod
    def _messages(system: str, turns: list[Turn]) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for turn in turns:
            if turn.role == "user":
                messages.append({"role": "user", "content": turn.text})
            elif turn.role == "assistant" and isinstance(turn.raw, dict):
                # Respuesta de este mismo pedido: se reenvía tal cual, con lo que el proveedor exija
                # (p. ej. `reasoning_content` de los modelos de razonamiento de DeepSeek).
                kept = {key: value for key, value in turn.raw.items() if value is not None or key == "content"}
                messages.append({**kept, "role": "assistant"})
            elif turn.role == "assistant":
                message: dict[str, Any] = {"role": "assistant", "content": turn.text or None}
                if turn.tool_calls:
                    message["tool_calls"] = [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
                        }
                        for call in turn.tool_calls
                    ]
                messages.append(message)
            else:
                messages.extend(
                    {"role": "tool", "tool_call_id": result.tool_call_id, "content": result.content}
                    for result in turn.tool_results
                )
        return messages

    def complete(self, *, system: str, context: str, tools: list[ToolSpec], turns: list[Turn]) -> LlmReply:
        body = {
            "model": self.model,
            self._max_tokens_key: self.max_tokens,
            "messages": self._messages(f"{system}\n\n{context}", turns),
            "tools": [
                {
                    "type": "function",
                    "function": {"name": tool.name, "description": tool.description, "parameters": tool.parameters},
                }
                for tool in tools
            ],
        }
        try:
            response = self._http.post("/chat/completions", json=body)
        except httpx.HTTPError as error:
            raise LlmError("No se pudo conectar con el proveedor del asistente.") from error
        if response.status_code == 401:
            raise LlmError("La clave del asistente no es válida. Revisá ASSISTANT_API_KEY.")
        if response.status_code >= 400:
            raise _provider_error(response.status_code, response.text)
        try:
            return self._reply(response.json())
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            # Cualquier forma inesperada (choices o message en null, tipos cambiados) es una falla del proveedor.
            raise LlmError("El proveedor del asistente devolvió una respuesta inesperada.") from error

    @staticmethod
    def _reply(data: dict[str, Any]) -> LlmReply:
        choice = data["choices"][0]
        message = choice["message"]
        if not isinstance(message, dict):
            raise TypeError("message no es un objeto")
        calls = []
        for raw_call in message.get("tool_calls") or []:
            function = raw_call.get("function") or {}
            try:
                arguments = json.loads(function.get("arguments") or "{}")
            except json.JSONDecodeError:
                arguments = {"_invalid_json": function.get("arguments")}
            calls.append(ToolCall(id=raw_call.get("id", ""), name=function.get("name", ""), arguments=arguments))
        finish = choice.get("finish_reason")
        stop = "tool_use" if calls else "max_tokens" if finish == "length" else "end"
        usage = data.get("usage") or {}
        return LlmReply(
            text=(message.get("content") or "").strip(),
            tool_calls=calls,
            stop=stop,  # type: ignore[arg-type]
            input_tokens=usage.get("prompt_tokens") or 0,
            output_tokens=usage.get("completion_tokens") or 0,
            raw={key: message.get(key) for key in ("role", "content", "tool_calls", "reasoning_content") if key in message},
        )


# ---------------------------------------------------------------------------
# Simulado (tests)
# ---------------------------------------------------------------------------


class FakeLlm:
    """Devuelve, en orden, las respuestas del guion. Guarda lo que recibió para inspeccionarlo."""

    model = "fake"

    def __init__(self, script: list[LlmReply] | None = None) -> None:
        self.script = list(script or [])
        self.calls: list[dict[str, Any]] = []

    def complete(self, *, system: str, context: str, tools: list[ToolSpec], turns: list[Turn]) -> LlmReply:
        self.calls.append({"system": system, "context": context, "tools": tools, "turns": list(turns)})
        if not self.script:
            return LlmReply(text="Listo.", tool_calls=[], stop="end")
        return self.script.pop(0)


def build_llm(config: Settings = settings) -> Llm | None:
    """El proveedor configurado, o None si el asistente está apagado."""
    if not config.assistant_enabled:
        return None
    if config.assistant_provider == "anthropic":
        return AnthropicLlm(config)
    return OpenAICompatibleLlm(config)


_llm: Llm | None = None
_llm_built = False


def get_llm() -> Llm | None:
    """Dependencia de FastAPI (los tests la reemplazan por un FakeLlm)."""
    global _llm, _llm_built
    if not _llm_built:
        _llm = build_llm()
        _llm_built = True
    return _llm
