"""HTTP views: GET /v1/models and POST /v1/chat/completions (OpenAI shape)."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from http import HTTPStatus
from typing import Any
import uuid

import aiohttp
from aiohttp import web

from homeassistant.components import conversation
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import EntityStateAttribute
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import chat_session, intent
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_AGENT_ID,
    CONF_LOCAL_FIRST,
    CONF_PC_SWITCH,
    CONF_RELAY_PREFIXES,
    CONF_RELAY_SECRET,
    CONF_RELAY_URL,
    DEFAULT_AGENT_ID,
    DEFAULT_LOCAL_FIRST,
    DEFAULT_RELAY_PREFIXES,
    DOMAIN,
    MODEL_ID,
    RELAY_TIMEOUT,
    REQUEST_TIMEOUT,
    URL_BASE,
)

_LOGGER = logging.getLogger(__name__)

# Same as Assist's "prefer local" in a pipeline: when the LLM can control
# the home, leave state questions and media search to it.
_LLM_INTENTS = (intent.INTENT_GET_STATE, "HassMediaSearchAndPlay")


def _llm_intent_filter(result: Any) -> bool:
    return result.intent.name in _LLM_INTENTS


def _openai_error(message: str, status: HTTPStatus) -> web.Response:
    return web.json_response(
        {"error": {"message": message, "type": "invalid_request_error"}},
        status=status,
    )


def _completion(text: str) -> dict[str, Any]:
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": MODEL_ID,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def _last_user_text(messages: Any) -> str:
    if not isinstance(messages, list):
        return ""
    for msg in reversed(messages):
        if not isinstance(msg, dict) or msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts = [
                p.get("text", "")
                for p in content
                if isinstance(p, dict) and p.get("type") == "text"
            ]
            return " ".join(parts).strip()
    return ""


def _speech(response: intent.IntentResponse) -> str:
    speech = (response.speech or {}).get("plain", {}).get("speech", "")
    if speech:
        return speech
    if response.response_type == intent.IntentResponseType.ACTION_DONE:
        return "완료했어요."
    return "응답이 없어요."


def _relay_text(text: str, prefixes: str) -> str | None:
    """Return the text without its prefix if it starts with one, else None."""
    names = [p.strip() for p in prefixes.split(",") if p.strip()]
    if not names:
        return None
    pattern = (
        r"^\s*(?:"
        + "|".join(re.escape(n) for n in names)
        + r")(?:야|아|님|씨)?(?:[\s,.!?:~]+|$)"
    )
    match = re.match(pattern, text, re.IGNORECASE)
    if not match:
        return None
    return text[match.end():].strip()


async def _async_ask_relay(
    hass: HomeAssistant, options: dict[str, Any], text: str
) -> str:
    """Send the question to the PC relay; turn the PC on if it can't be reached."""
    if not text:
        return "네, 무엇을 할까요? 클로드 다음에 말을 이어서 해 주세요."
    url = str(options.get(CONF_RELAY_URL, "")).rstrip("/") + "/ask"
    headers = {"Authorization": f"Bearer {options.get(CONF_RELAY_SECRET, '')}"}
    session = async_get_clientsession(hass)
    try:
        async with session.post(
            url,
            json={"text": text},
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=RELAY_TIMEOUT, connect=4),
        ) as resp:
            if resp.status == 403:
                return "PC 중계기가 비밀 키를 받지 않았어요. 설정을 확인해 주세요."
            if resp.status != 200:
                return "PC 중계기에서 오류가 났어요."
            data = await resp.json(content_type=None)
            return str(data.get("answer") or "응답이 없어요.")
    except TimeoutError:
        return "PC의 Claude가 너무 오래 걸려서 멈췄어요."
    except aiohttp.ClientConnectionError:
        pc_switch = options.get(CONF_PC_SWITCH)
        state = hass.states.get(pc_switch) if pc_switch else None
        if state is None:
            return "PC에 연결하지 못했어요."
        if state.domain == "button" or state.state == "off":
            domain = state.domain
            service = "press" if domain == "button" else "turn_on"
            await hass.services.async_call(
                domain, service, {"entity_id": pc_switch}, blocking=False
            )
            return "PC를 켜는 중이에요. 1분쯤 뒤에 다시 말해 주세요."
        return "PC는 켜져 있는데 Claude 중계기가 아직 준비되지 않았어요. 잠시 뒤에 다시 말해 주세요."


def _entry_options(hass: HomeAssistant) -> dict[str, Any] | None:
    data = hass.data.get(DOMAIN) or {}
    entry_id = data.get("entry_id")
    if not entry_id:
        return None
    entry = hass.config_entries.async_get_entry(entry_id)
    return dict(entry.options) if entry else None


class EvenModelsView(HomeAssistantView):
    """GET /api/even_agent/v1/models (Even App calls it on Save)."""

    url = f"{URL_BASE}/models"
    name = "api:even_agent:models"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        return web.json_response(
            {
                "object": "list",
                "data": [
                    {
                        "id": MODEL_ID,
                        "object": "model",
                        "created": 0,
                        "owned_by": "home-assistant",
                    }
                ],
            }
        )


class EvenChatView(HomeAssistantView):
    """POST /api/even_agent/v1/chat/completions."""

    url = f"{URL_BASE}/chat/completions"
    name = "api:even_agent:chat"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        options = _entry_options(hass)
        if options is None:
            return _openai_error("Even Agent is not set up", HTTPStatus.SERVICE_UNAVAILABLE)

        try:
            body = await request.json()
        except ValueError:
            return _openai_error("Body must be JSON", HTTPStatus.BAD_REQUEST)
        text = _last_user_text(body.get("messages") if isinstance(body, dict) else None)
        if not text:
            return _openai_error("No user message", HTTPStatus.BAD_REQUEST)

        if options.get(CONF_RELAY_URL) and (
            relay_text := _relay_text(
                text, options.get(CONF_RELAY_PREFIXES, DEFAULT_RELAY_PREFIXES)
            )
        ) is not None:
            try:
                reply = await _async_ask_relay(hass, options, relay_text)
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Even Agent relay request failed")
                reply = "PC의 Claude에 묻다가 오류가 났어요."
            return web.json_response(_completion(reply))

        user = request["hass_user"]
        # One conversation per access token: the Even guide asks for one
        # continuing session per saved connection. HA ends a conversation
        # after 5 idle minutes and then starts a new one by itself.
        session_key = request.get("hass_refresh_token_id") or user.id
        sessions: dict[str, str | None] = hass.data[DOMAIN]["sessions"]

        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                reply, conversation_id = await _async_process(
                    hass,
                    text,
                    sessions.get(session_key),
                    Context(user_id=user.id),
                    options.get(CONF_AGENT_ID, DEFAULT_AGENT_ID),
                    options.get(CONF_LOCAL_FIRST, DEFAULT_LOCAL_FIRST),
                )
        except TimeoutError:
            reply = "시간이 너무 걸려서 멈췄어요. 다시 말해 주세요."
        except conversation.ConversationBusyError:
            reply = "앞의 말을 아직 처리하고 있어요. 잠시 뒤에 다시 말해 주세요."
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Even Agent request failed")
            reply = "Home Assistant에서 오류가 났어요."
        else:
            sessions[session_key] = conversation_id
        return web.json_response(_completion(reply))


async def _async_process(
    hass: HomeAssistant,
    text: str,
    conversation_id: str | None,
    context: Context,
    agent_id: str,
    local_first: bool,
) -> tuple[str, str]:
    """Run one turn the way an Assist pipeline with "prefer local" does."""
    user_input = conversation.ConversationInput(
        text=text,
        context=context,
        conversation_id=conversation_id,
        device_id=None,
        satellite_id=None,
        language=hass.config.language,
        agent_id=agent_id,
    )
    with (
        chat_session.async_get_chat_session(
            hass, user_input.conversation_id, context=context
        ) as session,
        conversation.async_get_chat_log(hass, session, user_input) as chat_log,
    ):
        response: intent.IntentResponse | None = None
        handled_by = agent_id
        if agent_id != conversation.HOME_ASSISTANT_AGENT:
            # The user's own sentence triggers (automations) come first.
            if (
                trigger_text := await conversation.async_handle_sentence_triggers(
                    hass, user_input, chat_log
                )
            ) is not None:
                response = intent.IntentResponse(user_input.language)
                response.async_set_speech(trigger_text)
                handled_by = "sentence_trigger"
            elif local_first:
                intent_filter = None
                state = hass.states.get(agent_id)
                if state and (
                    state.attributes.get(EntityStateAttribute.SUPPORTED_FEATURES, 0)
                    & conversation.ConversationEntityFeature.CONTROL
                ):
                    intent_filter = _llm_intent_filter
                response = await conversation.async_handle_intents(
                    hass, user_input, chat_log, intent_filter=intent_filter
                )
                if response is not None:
                    handled_by = conversation.HOME_ASSISTANT_AGENT

        if response is not None:
            reply = _speech(response)
            # Keep it in the conversation so the LLM sees it next turn.
            chat_log.async_add_assistant_content_without_tools(
                conversation.AssistantContent(agent_id=handled_by, content=reply)
            )
            return reply, session.conversation_id

        result = await conversation.async_converse(
            hass=hass,
            text=text,
            conversation_id=session.conversation_id,
            context=context,
            language=user_input.language,
            agent_id=agent_id,
        )
        reply = _speech(result.response)
        if chat_log.content and chat_log.content[-1].role == "user" and reply:
            chat_log.async_add_assistant_content_without_tools(
                conversation.AssistantContent(agent_id=agent_id, content=reply)
            )
        return reply, result.conversation_id
