"""Servidor local. Rode com:  python -m app.server   e abra http://localhost:8765"""
import asyncio
import base64
import json
import logging
import random
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, db, prompts, srs, tutor
from .pronunciation import score_attempt

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

CURRICULUM = json.loads(config.CURRICULUM_PATH.read_text(encoding="utf-8"))
UNITS = CURRICULUM["units"]
db.init(CURRICULUM)

@asynccontextmanager
async def lifespan(_app):
    if not config.TUTOR_FAKE:
        asyncio.get_running_loop().run_in_executor(None, speech().warmup)
    yield
    await TUTOR.stop()


app = FastAPI(title="Professor de Inglês", lifespan=lifespan)
STATIC = config.ROOT / "app" / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

TUTOR = tutor.Tutor()
MISSION: dict = {}          # estado da missão em andamento (uso pessoal: um aluno só)


def speech():
    from . import speech as sp  # import tardio: os testes rodam sem os modelos
    return sp


def current_unit() -> tuple[int, dict]:
    """Avança de unidade automaticamente quando a atual está dominada."""
    idx = min(db.learner()["unit_index"], len(UNITS) - 1)
    while idx < len(UNITS) - 1 and srs.unit_complete(db.chunks_of_unit(UNITS[idx]["id"])):
        idx += 1
        db.set_unit_index(idx)
    return idx, UNITS[idx]


def public_chunk(c: dict) -> dict:
    return {"id": c["id"], "en": c["en"], "pt": c["pt"], "best": c["best_score"], "seen": c["introduced_at"] is not None}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    idx, unit = current_unit()
    units = []
    for i, u in enumerate(UNITS):
        chs = db.chunks_of_unit(u["id"])
        seen = [c for c in chs if c["introduced_at"]]
        units.append({
            "id": u["id"], "title": u["title"], "level": u["level"], "can_do": u["can_do"],
            "progress": round(100 * sum(c["best_score"] for c in chs) / (100 * len(chs))) if chs else 0,
            "seen": len(seen), "total": len(chs), "current": i == idx, "locked": i > idx,
        })
    lr = db.learner()
    streak_alive = lr["last_day"] in (date.today().isoformat(), date.fromordinal(date.today().toordinal() - 1).isoformat())
    return {
        "learner": {**lr, "streak": lr["streak"] if streak_alive else 0},
        "stats": db.stats(),
        "unit": {**unit, "chunks": [public_chunk(c) for c in db.chunks_of_unit(unit["id"])]},
        "units": units,
        "teacher": prompts.TEACHER_NAME,
        "mission_minutes": config.MISSION_MINUTES,
    }


@app.post("/api/mission/start")
async def mission_start():
    idx, unit = current_unit()
    reviews = db.chunks_due(config.MAX_REVIEWS_PER_MISSION)
    new = db.chunks_new(unit["id"], config.NEW_CHUNKS_PER_MISSION)
    if not new and idx < len(UNITS) - 1 and len(reviews) < 3:
        # unidade toda apresentada mas ainda não dominada: reforça as mais fracas dela
        weakest = sorted(db.chunks_of_unit(unit["id"]), key=lambda c: c["best_score"])[:4]
        reviews += [c for c in weakest if c["id"] not in {r["id"] for r in reviews}]
    pool = new + reviews
    challenge = random.sample(pool, k=min(6, len(pool))) if pool else []

    mission_id = db.start_mission(unit["id"])
    MISSION.clear()
    MISSION.update({"id": mission_id, "xp": 0, "attempts": [], "unit": unit})

    system = prompts.build_tutor_system(
        unit, unit["level"], db.chunks_of_unit(unit["id"]), new,
        db.recent_weak_words(), db.active_notes(),
    )
    MISSION["tutor_ready"] = asyncio.create_task(TUTOR.start(system))

    blocks = []
    if reviews:
        blocks.append({"type": "review", "title": "Aquecimento", "hint": "Ouça em português e fale em inglês",
                       "minutes": 2, "items": [public_chunk(c) for c in reviews]})
    if new:
        blocks.append({"type": "learn", "title": "Frases novas", "hint": "Ouça e repita junto (shadowing)",
                       "minutes": 4, "items": [public_chunk(c) for c in new]})
    blocks.append({"type": "talk", "title": f"Conversa com {prompts.TEACHER_NAME}", "hint": "Use as frases numa situação real",
                   "minutes": 5, "items": []})
    if challenge:
        blocks.append({"type": "challenge", "title": "Desafio relâmpago", "hint": "Responda rápido! Sem pensar demais",
                       "minutes": 2, "items": [public_chunk(c) for c in challenge]})
    return {"mission_id": mission_id, "unit": {"title": unit["title"], "can_do": unit["can_do"], "sounds": unit.get("sounds", [])},
            "blocks": blocks}


@app.post("/api/attempt")
async def attempt(chunk_id: str = Form(...), mode: str = Form("repeat"), audio: UploadFile = File(...)):
    ch = db.get_chunk(chunk_id)
    if not ch:
        raise HTTPException(404, "frase não encontrada")
    data = await audio.read()
    heard = await asyncio.get_running_loop().run_in_executor(None, speech().transcribe, data, "en")
    result = score_attempt(ch["en"], heard["words"])
    score = result["score"]

    graded_before = ch["id"] in {a["chunk_id"] for a in MISSION.get("attempts", [])}
    if graded_before:
        # já avaliada nesta missão: só atualiza a nota (sem inflar o intervalo da revisão)
        ch["last_score"] = score
        ch["best_score"] = max(ch["best_score"], score)
        db.save_chunk(ch)
    else:
        # repetir logo após ouvir é mais fácil que lembrar sozinho: vale um pouco menos
        effective = score if mode != "repeat" else min(score, 84)
        db.save_chunk({**srs.grade(ch, effective), "best_score": max(ch["best_score"], score), "last_score": score})
    db.log_attempt(ch["id"], ch["en"], heard["text"], score, result["weak_words"])

    xp = 2 + score // 10 + (5 if score >= srs.GOOD else 0)
    db.add_xp(xp)
    if MISSION:
        MISSION["xp"] += xp
        MISSION["attempts"].append({"chunk_id": ch["id"], "en": ch["en"], "score": score, "weak": result["weak_words"]})
    return {**result, "heard": heard["text"], "xp": xp}


async def _speak(text: str) -> list[dict]:
    segs = tutor.split_segments(text)
    loop = asyncio.get_running_loop()
    for s in segs:
        wav = await loop.run_in_executor(None, speech().synthesize, s["text"], s["lang"])
        s["audio"] = base64.b64encode(wav).decode()
    return segs


@app.post("/api/talk")
async def talk(text: str = Form(""), audio: UploadFile | None = File(None)):
    if MISSION.get("tutor_ready"):
        try:
            await MISSION.pop("tutor_ready")
        except Exception as e:  # noqa: BLE001
            log.exception("Falha ao iniciar o Claude")
            raise HTTPException(503, f"Não consegui falar com o Claude. Você fez 'claude login'? Detalhe: {e}")
    heard_text, unclear = text.strip(), []
    if audio is not None:
        data = await audio.read()
        heard = await asyncio.get_running_loop().run_in_executor(None, speech().transcribe, data, None)
        heard_text = heard["text"]
        if heard["lang"] == "en":
            unclear = sorted({w for w, p in heard["words"] if p < 0.5})
    if not heard_text:
        return {"heard": "", "segments": await _speak("Não consegui te ouvir. Pode falar de novo, um pouco mais perto do microfone?")}

    msg = heard_text if heard_text == "__start__" else (
        f"[Ricardo disse — transcrição automática]: {heard_text}"
        + (f"\n[palavras pouco claras]: {', '.join(unclear)}" if unclear else "")
    )
    try:
        reply = await TUTOR.say(msg)
    except Exception as e:  # noqa: BLE001
        log.exception("Erro no Claude")
        raise HTTPException(503, f"O Claude não respondeu: {e}")
    if MISSION and heard_text != "__start__":
        MISSION["xp"] += 5
        db.add_xp(5)
    return {"heard": "" if heard_text == "__start__" else heard_text, "reply": reply, "segments": await _speak(reply)}


class TTSReq(BaseModel):
    text: str
    lang: str = "en"
    slow: bool = False


@app.post("/api/tts")
async def tts(req: TTSReq):
    speed = 0.65 if req.slow else None
    wav = await asyncio.get_running_loop().run_in_executor(None, speech().synthesize, req.text, req.lang, speed)
    return Response(wav, media_type="audio/wav")


async def _update_notes(attempts: list, transcript: list):
    try:
        raw = await tutor.one_shot(prompts.NOTES_PROMPT.format(
            old_notes="\n".join(f"- {n}" for n in db.active_notes()) or "(nenhuma)",
            attempts="\n".join(f'"{a["en"]}" -> {a["score"]} -> {", ".join(a["weak"]) or "-"}' for a in attempts) or "(nenhuma)",
            transcript="\n".join(f'{t["role"]}: {t["text"]}' for t in transcript) or "(sem conversa)",
        ))
        notes = tutor.parse_notes(raw)
        if notes:
            db.replace_notes(notes)
            log.info("Anotações atualizadas: %s", notes)
    except Exception:  # noqa: BLE001
        log.exception("Não consegui atualizar as anotações")


@app.post("/api/mission/finish")
async def mission_finish():
    if not MISSION:
        raise HTTPException(400, "nenhuma missão em andamento")
    bonus = 30
    db.add_xp(bonus)
    xp_total = MISSION["xp"] + bonus
    streak = db.touch_streak()
    transcript = list(TUTOR.transcript)
    attempts = list(MISSION["attempts"])
    db.finish_mission(MISSION["id"], xp_total, transcript)
    await TUTOR.stop()
    asyncio.create_task(_update_notes(attempts, transcript))
    scores = [a["score"] for a in attempts]
    best = max(attempts, key=lambda a: a["score"])["en"] if attempts else None
    MISSION.clear()
    return {"xp": xp_total, "streak": streak, "avg": round(sum(scores) / len(scores)) if scores else None,
            "best_phrase": best, "learner": db.learner()}


@app.get("/api/notes")
def notes():
    return {"notes": db.active_notes()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765)
