"""Testes da lógica (rodam sem GPU, sem modelos e sem Claude):  python -m pytest -q"""
import os
import sys
import tempfile
import types
from datetime import date, timedelta
from pathlib import Path

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["TUTOR_FAKE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import srs  # noqa: E402
from app.pronunciation import score_attempt  # noqa: E402
from app.tutor import parse_notes, split_segments  # noqa: E402


def w(text, p=0.95):
    return [(x, p) for x in text.split()]


def test_perfect():
    r = score_attempt("I'm from Brazil.", w("I'm from Brazil."))
    assert r["score"] == 100 and all(x["status"] == "ok" for x in r["words"])


def test_missing_and_weak():
    heard = [("My", 0.9), ("name", 0.4), ("Ricardo.", 0.95)]
    r = score_attempt("My name is Ricardo.", heard)
    st = {x["word"]: x["status"] for x in r["words"]}
    assert st["is"] == "faltou" and st["name"] == "fraca" and st["My"] == "ok"
    assert 40 < r["score"] < 80
    assert "is" in r["weak_words"]


def test_numbers_and_contractions():
    assert score_attempt("I'm thirty-five years old.", w("Im 35 years old"))["score"] == 100
    assert score_attempt("It's nine o'clock.", w("It's 9 o'clock."))["score"] == 100


def test_nothing_heard():
    assert score_attempt("Hello, how are you?", [])["score"] == 0


def test_srs_progression():
    ch = {"introduced_at": None, "interval_days": 0, "reps": 0, "lapses": 0, "best_score": 0}
    d = date(2026, 1, 1)
    a = srs.grade(ch, 90, d)
    assert a["interval_days"] == 1 and a["due"] == "2026-01-02"
    b = srs.grade(a, 90, d + timedelta(days=1))
    assert b["interval_days"] == 2.5
    c = srs.grade(b, 30, d + timedelta(days=4))
    assert c["interval_days"] == 0 and c["lapses"] == 1 and c["best_score"] == 90


def test_segments():
    s = split_segments("Muito bem! Diga [en]Nice to meet you.[/en] **agora**")
    assert [x["lang"] for x in s] == ["pt", "en", "pt"] and s[2]["text"] == "agora"


def test_parse_notes():
    assert parse_notes('Aqui: ["a", "b"]') == ["a", "b"]
    assert parse_notes("sem json") == []


def test_full_mission_flow(monkeypatch):
    from fastapi.testclient import TestClient
    from app import server

    fake = types.SimpleNamespace(
        transcribe=lambda data, lang: {"text": "Hi!", "words": [("Hi!", 0.9)], "lang": "en"},
        synthesize=lambda text, lang="en", speed=None: b"RIFFfake",
        warmup=lambda: None,
    )
    monkeypatch.setattr(server, "speech", lambda: fake)
    c = TestClient(server.app)

    st = c.get("/api/state").json()
    assert st["unit"]["id"] == "u01" and st["stats"]["learned"] == 0

    plan = c.post("/api/mission/start").json()
    types_ = [b["type"] for b in plan["blocks"]]
    assert types_ == ["learn", "talk", "challenge"]  # primeira vez: nada para revisar
    first = plan["blocks"][0]["items"][0]
    assert first["en"] == "Hi!"

    r = c.post("/api/attempt", data={"chunk_id": first["id"], "mode": "repeat"},
               files={"audio": ("a.webm", b"x", "audio/webm")}).json()
    assert r["score"] == 100 and r["xp"] > 0

    t = c.post("/api/talk", data={"text": "__start__"}).json()
    assert t["segments"] and any(s["lang"] == "en" for s in t["segments"])
    t2 = c.post("/api/talk", data={"text": "My name is Ricardo"}).json()
    assert t2["heard"] == "My name is Ricardo"

    fin = c.post("/api/mission/finish").json()
    assert fin["streak"] == 1 and fin["xp"] >= 30
    st2 = c.get("/api/state").json()
    assert st2["stats"]["learned"] == 1 and st2["stats"]["missions"] == 1
