"""Semana 7: asistente de AI con un modelo simulado (no llama a ningún proveedor)."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import Settings, settings
from app.main import app
from app.services.assistant import llm as llm_module
from app.services.assistant.llm import (
    AnthropicLlm,
    FakeLlm,
    LlmError,
    LlmReply,
    OpenAICompatibleLlm,
    ToolCall,
    ToolResult,
    ToolSpec,
    Turn,
    get_llm,
)
from tests.test_relations import _client, _history, _property


def _call(name, **arguments):
    return ToolCall(id=f"call-{name}", name=name, arguments=arguments)


def _tools(*calls):
    return LlmReply(text="", tool_calls=list(calls), stop="tool_use", input_tokens=100, output_tokens=10)


def _say(text):
    return LlmReply(text=text, tool_calls=[], stop="end", input_tokens=50, output_tokens=5)


@pytest.fixture()
def fake(client):
    """Modelo simulado. Se carga el guion en `fake.script` antes de mandar el mensaje."""
    model = FakeLlm()
    app.dependency_overrides[get_llm] = lambda: model
    return model


def _send(api, content, conversation_id=None):
    body = {"content": content}
    if conversation_id is not None:
        body["conversation_id"] = conversation_id
    return api.post("/api/assistant/messages", json=body)


def _tool_results(fake_model, call_index=1):
    """Resultados de herramientas que recibió el modelo en su llamada número `call_index`."""
    return fake_model.calls[call_index]["turns"][-1].tool_results


# ---------------------------------------------------------------------------
# Estado y configuración
# ---------------------------------------------------------------------------


def test_disabled_assistant(client):
    app.dependency_overrides[get_llm] = lambda: None
    status = client.get("/api/assistant/status").json()
    assert status["enabled"] is False and status["used_today"] == 0
    response = _send(client, "Hola")
    assert response.status_code == 503
    assert "no está configurado" in response.json()["detail"]


def test_requires_login(anon_client):
    assert anon_client.get("/api/assistant/status").status_code == 401
    assert anon_client.post("/api/assistant/messages", json={"content": "Hola"}).status_code == 401


def test_enabled_by_settings():
    assert Settings(_env_file=None, secret_key="x" * 40).assistant_enabled is False
    assert Settings(_env_file=None, secret_key="x" * 40, assistant_provider="anthropic").assistant_enabled is False
    assert Settings(_env_file=None, secret_key="x" * 40, assistant_provider="anthropic", assistant_api_key="k").assistant_enabled
    assert not Settings(_env_file=None, secret_key="x" * 40, assistant_provider="openai", assistant_model="m").assistant_enabled
    assert Settings(
        _env_file=None,
        secret_key="x" * 40, assistant_provider="openai", assistant_model="m", assistant_base_url="http://x/v1"
    ).assistant_enabled


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------


def test_read_tool_runs_and_answers(client, fake):
    person = _client(client, "Juan", "Gómez")
    fake.script = [_tools(_call("search_clients", q="Juan")), _say("Encontré a Juan Gómez.")]

    response = _send(client, "¿Tengo un cliente Juan?")
    assert response.status_code == 200, response.text
    body = response.json()
    assert [message["role"] for message in body["messages"]] == ["user", "assistant"]
    assert body["messages"][1]["content"] == "Encontré a Juan Gómez."
    assert body["messages"][1]["actions"] == []
    assert body["conversation"]["title"] == "¿Tengo un cliente Juan?"

    (result,) = _tool_results(fake)
    assert not result.is_error
    data = json.loads(result.content)
    assert data["items"][0]["id"] == person["id"] and data["total"] == 1
    # El contexto lleva la fecha y el usuario; el prompt fijo, no (se cachea).
    assert "Admin" in fake.calls[0]["context"] and "Hoy es" in fake.calls[0]["context"]
    assert "Hoy es" not in fake.calls[0]["system"]


def test_read_tool_respects_visibility(client, employee_client, fake):
    person = _client(client, "Secreto")
    app.dependency_overrides[get_llm] = lambda: fake
    fake.script = [_tools(_call("get_client", client_id=person["id"])), _say("No lo encuentro.")]
    assert _send(employee_client, "Mostrame el cliente").status_code == 200
    (result,) = _tool_results(fake)
    assert result.is_error and "no encontrado" in result.content.lower()


def test_unknown_tool_and_invalid_arguments(client, fake):
    fake.script = [
        _tools(_call("drop_database"), _call("search_properties", bedrooms_min=-1)),
        _say("Perdón."),
    ]
    assert _send(client, "Hacé algo raro").status_code == 200
    unknown, invalid = _tool_results(fake)
    assert unknown.is_error and "No existe" in unknown.content
    assert invalid.is_error and "Argumentos inválidos" in invalid.content


def test_dates_are_local_in_results(client, fake):
    person, prop = _client(client), _property(client)
    scheduled = datetime.now(UTC).replace(hour=19, minute=0, second=0, microsecond=0) + timedelta(days=2)
    response = client.post(
        "/api/visits",
        json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": scheduled.isoformat()},
    )
    assert response.status_code == 201
    day = (scheduled - timedelta(hours=3)).date().isoformat()
    fake.script = [_tools(_call("list_visits", day_from=day, day_to=day)), _say("Tenés una visita.")]
    assert _send(client, "¿Qué visitas tengo?").status_code == 200
    data = json.loads(_tool_results(fake)[0].content)
    assert data["total"] == 1
    assert data["items"][0]["scheduled_at"].endswith("T16:00-03:00")
    assert "cover_thumb" not in json.dumps(data)


# ---------------------------------------------------------------------------
# Acciones con confirmación
# ---------------------------------------------------------------------------


def test_write_tool_waits_for_confirmation(client, fake):
    fake.script = [
        _tools(_call("create_client", first_name="Lucía", last_name="Paz", phone="1155554444", client_type="inquilino")),
        _say("Te dejé para confirmar el alta de Lucía Paz."),
    ]
    body = _send(client, "Cargá a Lucía Paz, inquilina, tel 1155554444").json()
    (action,) = body["messages"][1]["actions"]
    assert action["status"] == "pending" and action["tool"] == "create_client"
    assert "Lucía Paz" in action["summary"] and "inquilino" in action["summary"]
    assert "pendiente de confirmación" in _tool_results(fake)[0].content
    # Todavía no existe.
    assert client.get("/api/clients", params={"q": "Lucía"}).json()["total"] == 0

    confirmed = client.post(f"/api/assistant/actions/{action['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    data = confirmed.json()
    assert data["status"] == "confirmed" and data["target_type"] == "client"
    assert data["result"] == "Cliente creado: Lucía Paz."
    created = client.get(f"/api/clients/{data['target_id']}").json()
    assert created["client_type"] == "inquilino"
    assert any(item["kind"] == "cliente_creado" for item in _history(client, client_id=created["id"]))

    # No se puede confirmar dos veces.
    assert client.post(f"/api/assistant/actions/{action['id']}/confirm").status_code == 409
    assert client.post(f"/api/assistant/actions/{action['id']}/reject").status_code == 409


def test_reject_action(client, fake):
    fake.script = [_tools(_call("create_property", address="Florida 100", operation_type="venta", property_type="local"))]
    action = _send(client, "Cargá un local en Florida 100").json()["messages"][1]["actions"][0]
    rejected = client.post(f"/api/assistant/actions/{action['id']}/reject").json()
    assert rejected["status"] == "rejected"
    assert client.get("/api/properties", params={"q": "Florida"}).json()["total"] == 0


def test_invalid_write_is_reported_and_not_saved(client, fake):
    fake.script = [_tools(_call("create_client", first_name="Sin teléfono")), _say("Necesito el teléfono.")]
    body = _send(client, "Cargá a un cliente").json()
    assert body["messages"][1]["actions"] == []
    result = _tool_results(fake)[0]
    assert result.is_error and "phone" in result.content


def test_schedule_visit_uses_local_time(client, fake):
    person, prop = _client(client), _property(client)
    day = (datetime.now(UTC) + timedelta(days=3)).date().isoformat()
    fake.script = [
        _tools(_call("schedule_visit", client_id=person["id"], property_id=prop["id"], scheduled_at=f"{day}T16:00")),
        _say("Queda para confirmar."),
    ]
    action = _send(client, "Agendá una visita a las 16").json()["messages"][1]["actions"][0]
    assert f"16:00" in action["summary"] and "responsable: Admin" in action["summary"]
    data = client.post(f"/api/assistant/actions/{action['id']}/confirm").json()
    # El enlace lleva al cliente, cuya pestaña Visitas muestra todas (la agenda, solo las propias).
    assert data["status"] == "confirmed" and data["target_type"] == "client" and data["target_id"] == person["id"]
    (visit,) = client.get("/api/visits", params={"client_id": person["id"]}).json()["items"]
    assert visit["scheduled_at"].startswith(f"{day}T19:00")


def test_overlapping_visit_fails_with_reason(client, fake):
    person, prop = _client(client), _property(client)
    when = (datetime.now(UTC) + timedelta(days=4)).replace(hour=18, minute=0, second=0, microsecond=0)
    assert client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": when.isoformat()}
    ).status_code == 201
    fake.script = [
        _tools(_call("schedule_visit", client_id=person["id"], property_id=prop["id"], scheduled_at=when.isoformat()))
    ]
    action = _send(client, "Otra visita a la misma hora").json()["messages"][1]["actions"][0]
    data = client.post(f"/api/assistant/actions/{action['id']}/confirm").json()
    assert data["status"] == "failed"
    assert "ya tiene una visita" in data["result"] and data["target_id"] is None


def test_overlap_override_is_visible_in_summary(client, fake):
    person, prop = _client(client), _property(client)
    day = (datetime.now(UTC) + timedelta(days=5)).date().isoformat()
    fake.script = [
        _tools(
            _call("schedule_visit", client_id=person["id"], property_id=prop["id"], scheduled_at=f"{day}T10:00", allow_overlap=True)
        )
    ]
    action = _send(client, "Agendala igual").json()["messages"][1]["actions"][0]
    assert "aunque se superponga" in action["summary"]


def test_update_visit_ignores_null_date(client, fake):
    person, prop = _client(client), _property(client)
    when = (datetime.now(UTC) + timedelta(days=6)).replace(hour=15, minute=0, second=0, microsecond=0)
    visit = client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": when.isoformat()}
    ).json()
    fake.script = [_tools(_call("update_visit", visit_id=visit["id"], scheduled_at=None, feedback="Le gustó")), _say("Ok.")]
    body = _send(client, "Le gustó la visita")
    assert body.status_code == 200, body.text
    action = body.json()["messages"][1]["actions"][0]
    assert client.post(f"/api/assistant/actions/{action['id']}/confirm").json()["status"] == "confirmed"
    assert client.get(f"/api/visits/{visit['id']}").json()["feedback"] == "Le gustó"


def test_unexpected_error_leaves_action_failed_not_confirmed(client, fake, monkeypatch):
    from app.services.assistant import tools as tools_module

    fake.script = [_tools(_call("create_client", first_name="Roto", phone="1122223333"))]
    action = _send(client, "Cargá a Roto").json()["messages"][1]["actions"][0]

    def boom(*_args, **_kwargs):
        raise RuntimeError("caída")

    monkeypatch.setattr("app.api.routes.assistant.execute_action", boom)
    data = client.post(f"/api/assistant/actions/{action['id']}/confirm").json()
    assert data["status"] == "failed" and "error inesperado" in data["result"]
    assert client.get("/api/clients", params={"q": "Roto"}).json()["total"] == 0
    assert tools_module  # el módulo real no se tocó


def test_summary_shows_every_saved_field(client, fake):
    fake.script = [
        _tools(
            _call(
                "create_client", first_name="Ana", phone="1155550001", email="ana@example.com", notes="Busca cochera"
            ),
            _call(
                "create_property", address="Mitre 100", operation_type="venta", property_type="casa",
                status="reservada", area_m2=120, description="Con patio",
            ),
        ),
        _say("Ok."),
    ]
    first, second = _send(client, "Cargá todo").json()["messages"][1]["actions"]
    assert "ana@example.com" in first["summary"] and "Busca cochera" in first["summary"]
    assert "origen: web" in first["summary"] and "property_ids" not in first["summary"]
    assert all(text in second["summary"] for text in ("reservada", "120", "Con patio"))


def test_update_ignores_nulls_the_endpoint_ignores(client, fake):
    person = _client(client, "Nulos")
    fake.script = [
        _tools(
            _call("update_client", client_id=person["id"], phone=None),
            _call("update_client", client_id=person["id"], phone=None, email=None, status="activo"),
        ),
        _say("Ok."),
    ]
    body = _send(client, "Sacale el teléfono").json()
    (action,) = body["messages"][1]["actions"]
    # El primero no cambia nada: no se propone. El segundo muestra solo lo que de verdad cambia.
    assert "No indicaste ningún cambio" in _tool_results(fake)[0].content
    assert "teléfono" not in action["summary"] and "email: (vacío)" in action["summary"]
    assert client.post(f"/api/assistant/actions/{action['id']}/confirm").json()["status"] == "confirmed"
    assert client.get(f"/api/clients/{person['id']}").json()["phone"] == person["phone"]


def test_note_only_updates_are_audited(client, fake):
    person, prop = _client(client, "Notas"), _property(client)
    when = (datetime.now(UTC) + timedelta(days=8)).replace(hour=14, minute=0, second=0, microsecond=0)
    visit = client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": when.isoformat()}
    ).json()
    proposal = client.post(
        "/api/proposals", json={"client_id": person["id"], "property_id": prop["id"], "amount": 1000}
    ).json()
    fake.script = [
        _tools(
            _call("update_visit", visit_id=visit["id"], notes="Llevar llaves"),
            _call("update_proposal", proposal_id=proposal["id"], notes="Espera respuesta"),
        ),
        _say("Ok."),
    ]
    for action in _send(client, "Anotá esto").json()["messages"][1]["actions"]:
        assert client.post(f"/api/assistant/actions/{action['id']}/confirm").json()["status"] == "confirmed"
    history = _history(client, client_id=person["id"])
    for kind in ("visita_actualizada", "propuesta_actualizada"):
        (entry,) = [item for item in history if item["kind"] == kind]
        assert "notas actualizadas" in entry["description"]
        assert "Llevar llaves" not in entry["description"] and "Espera respuesta" not in entry["description"]


def test_long_texts_are_shortened_before_dropping_records():
    from app.services.assistant.tools import MAX_RESULT_CHARS, to_json

    rows = [{"id": index, "notes": "x" * 5000} for index in range(10)]
    text = to_json({"items": rows, "total": 10})
    assert len(text) < MAX_RESULT_CHARS + 200
    assert all(f'"id": {index}' in text for index in range(10))
    assert "textos largos" in text
    assert to_json({"notes": "corta"}) == '{"notes": "corta"}'


def test_client_edit_through_assistant_is_audited(client, fake):
    person = _client(client, "Audita")
    fake.script = [_tools(_call("update_client", client_id=person["id"], phone="1199998888"))]
    action = _send(client, "Cambiale el teléfono").json()["messages"][1]["actions"][0]
    assert client.post(f"/api/assistant/actions/{action['id']}/confirm").json()["status"] == "confirmed"
    (entry,) = [item for item in _history(client, client_id=person["id"]) if item["kind"] == "cliente_actualizado"]
    assert entry["description"] == "Audita Pérez: cambió teléfono."
    assert "1199998888" not in entry["description"]


def test_action_fails_if_data_changed(client, fake):
    person, prop = _client(client), _property(client)
    fake.script = [_tools(_call("create_proposal", client_id=person["id"], property_id=prop["id"], amount=100000))]
    action = _send(client, "Ofreció 100 mil").json()["messages"][1]["actions"][0]
    assert "USD 100.000" in action["summary"]
    assert client.delete(f"/api/clients/{person['id']}").status_code == 204
    data = client.post(f"/api/assistant/actions/{action['id']}/confirm").json()
    assert data["status"] == "failed" and "no existe" in data["result"]


def test_employee_cannot_propose_forbidden_change(client, employee_client, fake):
    prop = _property(client, "Del admin 500")
    app.dependency_overrides[get_llm] = lambda: fake
    fake.script = [_tools(_call("update_property", property_id=prop["id"], price=1)), _say("No podés.")]
    body = _send(employee_client, "Bajale el precio").json()
    assert body["messages"][1]["actions"] == []
    result = _tool_results(fake)[0]
    assert result.is_error
    assert client.get(f"/api/properties/{prop['id']}").json()["price"] == 120000


def test_update_and_log_actions(client, fake):
    person, prop = _client(client), _property(client)
    fake.script = [
        _tools(
            _call("update_property", property_id=prop["id"], status="reservada"),
            _call("log_activity", kind="llamada", description="Llamó para reservar", client_id=person["id"]),
            _call("add_interest", client_id=person["id"], property_id=prop["id"], level="alto"),
        ),
        _say("Tres cambios para confirmar."),
    ]
    actions = _send(client, "Reservala y anotá la llamada").json()["messages"][1]["actions"]
    assert [action["tool"] for action in actions] == ["update_property", "log_activity", "add_interest"]
    assert "estado: reservada" in actions[0]["summary"]
    for action in actions:
        data = client.post(f"/api/assistant/actions/{action['id']}/confirm").json()
        assert data["status"] == "confirmed", data
    assert client.get(f"/api/properties/{prop['id']}").json()["status"] == "reservada"
    kinds = {item["kind"] for item in _history(client, client_id=person["id"])}
    assert {"llamada", "interes_agregado"} <= kinds


# ---------------------------------------------------------------------------
# Conversaciones, límites y aislamiento entre usuarios
# ---------------------------------------------------------------------------


def test_history_includes_previous_turns_and_action_status(client, fake):
    fake.script = [
        _tools(_call("create_client", first_name="Eva", phone="1144443333")),
        _say("Para confirmar."),
    ]
    first = _send(client, "Cargá a Eva").json()
    conversation_id = first["conversation"]["id"]
    action = first["messages"][1]["actions"][0]
    client.post(f"/api/assistant/actions/{action['id']}/reject")

    fake.calls.clear()
    fake.script = [_say("Ok.")]
    assert _send(client, "¿Y?", conversation_id).status_code == 200
    turns = fake.calls[0]["turns"]
    assert [turn.role for turn in turns] == ["user", "assistant", "user"]
    assert "[rejected]" in turns[1].text and "Eva" in turns[1].text

    conversation = client.get(f"/api/assistant/conversations/{conversation_id}").json()
    assert len(conversation["messages"]) == 4
    assert conversation["messages"][1]["actions"][0]["status"] == "rejected"
    assert [item["id"] for item in client.get("/api/assistant/conversations").json()] == [conversation_id]


def test_conversations_are_private(client, employee_client, fake):
    fake.script = [_tools(_call("create_client", first_name="Privada", phone="1133332222"))]
    body = _send(client, "Cargá a Privada").json()
    conversation_id = body["conversation"]["id"]
    action_id = body["messages"][1]["actions"][0]["id"]
    app.dependency_overrides[get_llm] = lambda: fake

    assert employee_client.get("/api/assistant/conversations").json() == []
    assert employee_client.get(f"/api/assistant/conversations/{conversation_id}").status_code == 404
    assert _send(employee_client, "Hola", conversation_id).status_code == 404
    assert employee_client.post(f"/api/assistant/actions/{action_id}/confirm").status_code == 404
    assert employee_client.delete(f"/api/assistant/conversations/{conversation_id}").status_code == 404

    assert client.delete(f"/api/assistant/conversations/{conversation_id}").status_code == 204
    assert client.get("/api/assistant/conversations").json() == []


def test_daily_limit(client, fake, monkeypatch):
    monkeypatch.setattr(settings, "assistant_daily_limit", 2)
    assert _send(client, "uno").status_code == 200
    assert _send(client, "dos").status_code == 200
    response = _send(client, "tres")
    assert response.status_code == 429
    assert "límite de 2 mensajes" in response.json()["detail"]
    assert client.get("/api/assistant/status").json()["used_today"] == 2
    # Borrar las conversaciones no devuelve cupo.
    for item in client.get("/api/assistant/conversations").json():
        assert client.delete(f"/api/assistant/conversations/{item['id']}").status_code == 204
    assert _send(client, "cuatro").status_code == 429


def test_usage_records_tokens(client, fake, db):
    from app.models.assistant import AssistantUsage

    fake.script = [_tools(_call("list_users")), _say("Listo.")]
    assert _send(client, "¿Quiénes trabajan?").status_code == 200
    (usage,) = db.query(AssistantUsage).all()
    assert (usage.model, usage.input_tokens, usage.output_tokens) == ("fake", 150, 15)


def test_step_limit(client, fake, monkeypatch):
    monkeypatch.setattr(settings, "assistant_max_steps", 2)
    fake.script = [_tools(_call("list_users")), _tools(_call("list_users")), _tools(_call("list_users"))]
    body = _send(client, "Loop").json()
    assert "demasiadas consultas" in body["messages"][1]["content"]
    assert len(fake.calls) == 2


def test_provider_error_saves_nothing(client):
    class Broken:
        model = "roto"

        def complete(self, **_kwargs):
            raise LlmError("No se pudo conectar con el proveedor del asistente.")

    app.dependency_overrides[get_llm] = lambda: Broken()
    response = _send(client, "Hola")
    assert response.status_code == 502
    assert client.get("/api/assistant/conversations").json() == []
    # Si el proveedor falla no se cobra el mensaje.
    assert client.get("/api/assistant/status").json()["used_today"] == 0


def test_refusal(client, fake):
    fake.script = [LlmReply(text="", tool_calls=[], stop="refusal")]
    body = _send(client, "Algo prohibido").json()
    assert body["messages"][1]["content"] == "No puedo ayudarte con ese pedido."


# ---------------------------------------------------------------------------
# Traducción a cada proveedor
# ---------------------------------------------------------------------------

SPEC = ToolSpec("search_clients", "Busca clientes", {"type": "object", "properties": {"q": {"type": "string"}}})


def test_openai_compatible_translation():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {"id": "c1", "type": "function", "function": {"name": "search_clients", "arguments": '{"q": "Ana"}'}}
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 8},
            },
        )

    config = Settings(
        _env_file=None,
        secret_key="x" * 40,
        assistant_provider="openai",
        assistant_model="modelo-barato",
        assistant_base_url="https://proveedor.example/v1/",
        assistant_api_key="clave",
    )
    provider = OpenAICompatibleLlm(config, transport=httpx.MockTransport(handler))
    turns = [
        Turn(role="user", text="Buscá a Ana"),
        Turn(role="assistant", text="", tool_calls=[ToolCall("c0", "search_clients", {"q": "A"})]),
        Turn(role="tool", tool_results=[ToolResult("c0", "[]")]),
    ]
    reply = provider.complete(system="Fijo", context="Hoy", tools=[SPEC], turns=turns)

    assert seen["url"] == "https://proveedor.example/v1/chat/completions"
    assert seen["auth"] == "Bearer clave"
    body = seen["body"]
    assert body["model"] == "modelo-barato"
    assert body["max_tokens"] == config.assistant_max_tokens
    assert body["messages"][0] == {"role": "system", "content": "Fijo\n\nHoy"}
    assert body["messages"][2]["tool_calls"][0]["function"] == {"name": "search_clients", "arguments": '{"q": "A"}'}
    assert body["messages"][3] == {"role": "tool", "tool_call_id": "c0", "content": "[]"}
    assert body["tools"][0]["function"]["name"] == "search_clients"
    assert reply.stop == "tool_use"
    assert reply.tool_calls == [ToolCall("c1", "search_clients", {"q": "Ana"})]
    assert (reply.input_tokens, reply.output_tokens) == (120, 8)
    # La respuesta se reenvía tal cual en el mismo pedido (DeepSeek exige reasoning_content).
    resent = OpenAICompatibleLlm._messages("s", [Turn(role="assistant", raw={"content": None, "reasoning_content": "pienso", "tool_calls": [{"id": "c1"}]})])
    assert resent[1] == {"content": None, "reasoning_content": "pienso", "tool_calls": [{"id": "c1"}], "role": "assistant"}


def test_openai_api_uses_max_completion_tokens():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "Hola"}}]})

    config = Settings(
        _env_file=None,
        secret_key="x" * 40, assistant_provider="openai", assistant_model="gpt-6-luna", assistant_base_url="https://api.openai.com/v1"
    )
    OpenAICompatibleLlm(config, transport=httpx.MockTransport(handler)).complete(
        system="", context="", tools=[], turns=[Turn(role="user", text="hola")]
    )
    assert "max_tokens" not in seen["body"] and seen["body"]["max_completion_tokens"] == config.assistant_max_tokens


def test_openai_compatible_errors():
    config = Settings(
        _env_file=None,
        secret_key="x" * 40, assistant_provider="openai", assistant_model="m", assistant_base_url="http://x/v1"
    )
    provider = OpenAICompatibleLlm(config, transport=httpx.MockTransport(lambda _r: httpx.Response(401)))
    with pytest.raises(LlmError, match="clave"):
        provider.complete(system="", context="", tools=[], turns=[Turn(role="user", text="hola")])

    # Sin saldo (OpenAI lo informa como 429 insufficient_quota) no es "demasiados pedidos".
    no_quota = {"error": {"code": "insufficient_quota", "message": "You exceeded your current quota"}}
    daily = {"errors": [{"message": "you have used up your daily free allocation of 10,000 neurons"}]}
    for status_code, body, expected in (
        (429, no_quota, "no tiene saldo"),
        (429, daily, "cupo gratis del día"),
        (429, {}, "demasiados pedidos"),
    ):
        provider = OpenAICompatibleLlm(
            config, transport=httpx.MockTransport(lambda _r, s=status_code, b=body: httpx.Response(s, json=b))
        )
        with pytest.raises(LlmError, match=expected):
            provider.complete(system="", context="", tools=[], turns=[Turn(role="user", text="hola")])

    # Un 200 con forma inválida también es una falla del proveedor (502 y no consume cupo).
    for body in ({"choices": None}, {"choices": [{"message": None}]}, {"choices": [None]}, []):
        provider = OpenAICompatibleLlm(
            config, transport=httpx.MockTransport(lambda _r, body=body: httpx.Response(200, json=body))
        )
        with pytest.raises(LlmError, match="inesperada"):
            provider.complete(system="", context="", tools=[], turns=[Turn(role="user", text="hola")])


class _FakeMessages:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def test_anthropic_translation():
    response = SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text="Busco."),
            SimpleNamespace(type="tool_use", id="tu1", name="search_clients", input={"q": "Ana"}),
        ],
        stop_reason="tool_use",
        usage=SimpleNamespace(input_tokens=10, cache_read_input_tokens=900, cache_creation_input_tokens=0, output_tokens=20),
    )
    config = Settings(_env_file=None, secret_key="x" * 40, assistant_provider="anthropic", assistant_api_key="k")
    provider = AnthropicLlm(config)
    beta = _FakeMessages(response)
    provider._client = SimpleNamespace(beta=SimpleNamespace(messages=beta), messages=_FakeMessages(response))

    previous = ["bloques originales"]
    turns = [
        Turn(role="user", text="Buscá a Ana"),
        Turn(role="assistant", raw=previous),
        Turn(role="tool", tool_results=[ToolResult("tu0", "[]", is_error=True)]),
    ]
    reply = provider.complete(system="Fijo", context="Hoy", tools=[SPEC], turns=turns)

    sent = beta.kwargs
    assert sent["model"] == "claude-opus-5-5"
    assert sent["fallbacks"] == "default" and sent["betas"] == ["server-side-fallback-2026-07-01"]
    assert sent["output_config"] == {"effort": "medium"}
    assert sent["system"][0] == {"type": "text", "text": "Fijo", "cache_control": {"type": "ephemeral"}}
    assert sent["system"][1] == {"type": "text", "text": "Hoy"}
    assert sent["tools"][0]["input_schema"] == SPEC.parameters
    # La respuesta anterior se reenvía tal cual (con sus bloques de razonamiento).
    assert sent["messages"][1] == {"role": "assistant", "content": previous}
    assert sent["messages"][2]["content"][0] == {"type": "tool_result", "tool_use_id": "tu0", "content": "[]", "is_error": True}
    assert reply.text == "Busco." and reply.stop == "tool_use"
    assert reply.tool_calls == [ToolCall("tu1", "search_clients", {"q": "Ana"})]
    assert reply.input_tokens == 910 and reply.raw is response.content


def test_anthropic_other_model_skips_fallbacks():
    response = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Hola")],
        stop_reason="end_turn",
        usage=SimpleNamespace(input_tokens=5, output_tokens=1),
    )
    config = Settings(
        _env_file=None,
        secret_key="x" * 40, assistant_provider="anthropic", assistant_api_key="k", assistant_model="claude-haiku-5-5"
    )
    provider = AnthropicLlm(config)
    plain = _FakeMessages(response)
    provider._client = SimpleNamespace(messages=plain)
    reply = provider.complete(system="", context="", tools=[], turns=[Turn(role="user", text="hola")])
    assert plain.kwargs["model"] == "claude-haiku-5-5" and "fallbacks" not in plain.kwargs
    assert reply.stop == "end" and reply.text == "Hola"


def test_anthropic_without_credit_says_so():
    import anthropic

    class NoCredit:
        def create(self, **_kwargs):
            request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
            raise anthropic.BadRequestError(
                "credit",
                response=httpx.Response(400, request=request),
                body={"type": "error", "error": {"type": "invalid_request_error", "message": "Your credit balance is too low to access the Anthropic API."}},
            )

    config = Settings(
        _env_file=None,
        secret_key="x" * 40, assistant_provider="anthropic", assistant_api_key="k", assistant_model="claude-haiku-5-5"
    )
    provider = AnthropicLlm(config)
    provider._client = SimpleNamespace(messages=NoCredit())
    with pytest.raises(LlmError, match="no tiene saldo"):
        provider.complete(system="", context="", tools=[], turns=[Turn(role="user", text="hola")])


def test_build_llm_from_settings():
    assert llm_module.build_llm(Settings(_env_file=None, secret_key="x" * 40)) is None
    built = llm_module.build_llm(
        Settings(_env_file=None, secret_key="x" * 40, assistant_provider="openai", assistant_model="m", assistant_base_url="http://x/v1")
    )
    assert isinstance(built, OpenAICompatibleLlm) and built.model == "m"
