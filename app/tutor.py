"""O cérebro: Claude via Claude Agent SDK, autenticado com o login da sua assinatura (claude login).
Sem ferramentas, sem acesso a arquivos — só conversa."""
import json
import logging
import os
import re

from . import config

log = logging.getLogger("tutor")

_EN = re.compile(r"\[en\](.*?)\[/en\]", re.S | re.I)


def split_segments(text: str) -> list[dict]:
    """'Diga [en]Hi![/en] agora' -> [{pt:'Diga'}, {en:'Hi!'}, {pt:'agora'}] para escolher a voz certa."""
    segs, pos = [], 0
    for m in _EN.finditer(text):
        before = text[pos:m.start()].strip()
        if before:
            segs.append({"lang": "pt", "text": before})
        inner = m.group(1).strip()
        if inner:
            segs.append({"lang": "en", "text": inner})
        pos = m.end()
    rest = text[pos:].strip()
    if rest:
        segs.append({"lang": "pt", "text": rest})
    # limpa sobras de markdown que atrapalham a voz
    for s in segs:
        s["text"] = re.sub(r"[*_#`>]", "", s["text"]).strip()
    return [s for s in segs if s["text"]]


def _options(system_prompt: str):
    from claude_agent_sdk import ClaudeAgentOptions
    return ClaudeAgentOptions(
        system_prompt=system_prompt,
        model=config.CLAUDE_MODEL,
        tools=[],                 # nenhuma ferramenta: o professor só conversa
        setting_sources=[],       # não carrega CLAUDE.md/configs do seu PC
        thinking={"type": "disabled"},  # resposta mais rápida para conversa por voz
        cwd=str(config.DATA_DIR),
    )


def _ensure_subscription_auth():
    """Se ANTHROPIC_API_KEY estiver definida, o SDK cobra pela API em vez de usar a assinatura."""
    if os.environ.pop("ANTHROPIC_API_KEY", None):
        log.warning("ANTHROPIC_API_KEY removida deste processo para usar o login da assinatura.")


async def _collect(client_or_iter) -> str:
    from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock
    parts = []
    async for msg in client_or_iter:
        if isinstance(msg, AssistantMessage):
            for b in msg.content:
                if isinstance(b, TextBlock):
                    parts.append(b.text)
        elif isinstance(msg, ResultMessage):
            if msg.is_error:
                raise RuntimeError(f"Claude retornou erro: {msg.result or msg.subtype}")
            break
    return "".join(parts).strip()


class Tutor:
    """Uma sessão de conversa (dura um bloco de conversa da missão)."""

    def __init__(self):
        self.client = None
        self.transcript: list[dict] = []

    async def start(self, system_prompt: str):
        await self.stop()
        self.transcript = []
        if config.TUTOR_FAKE:
            return
        _ensure_subscription_auth()
        from claude_agent_sdk import ClaudeSDKClient
        self.client = ClaudeSDKClient(options=_options(system_prompt))
        await self.client.connect()

    async def say(self, user_text: str) -> str:
        if user_text != "__start__":
            self.transcript.append({"role": "aluno", "text": user_text})
        if config.TUTOR_FAKE:
            reply = "Vamos praticar! Imagine que você está numa conferência. [en]Hi! I'm Emma. What's your name?[/en]"
        else:
            if self.client is None:
                raise RuntimeError("Conversa não iniciada.")
            await self.client.query(user_text)
            reply = await _collect(self.client.receive_response())
        self.transcript.append({"role": "professora", "text": reply})
        return reply

    async def stop(self):
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:  # noqa: BLE001
                pass
            self.client = None


async def one_shot(prompt: str) -> str:
    if config.TUTOR_FAKE:
        return '["Primeira aula concluída."]'
    _ensure_subscription_auth()
    from claude_agent_sdk import query
    return await _collect(query(prompt=prompt, options=_options("Você é uma professora de inglês experiente.")))


def parse_notes(raw: str) -> list[str]:
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    return [str(x).strip() for x in data if str(x).strip()][:8]
