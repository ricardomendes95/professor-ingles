"""Banco SQLite: progresso, revisão espaçada, histórico e as anotações do professor.
É a 'memória de longo prazo' — o que impede de começar do zero a cada conversa."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS learner (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  xp INTEGER NOT NULL DEFAULT 0,
  streak INTEGER NOT NULL DEFAULT 0,
  best_streak INTEGER NOT NULL DEFAULT 0,
  last_day TEXT,
  unit_index INTEGER NOT NULL DEFAULT 0,
  missions_today INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chunk (
  id TEXT PRIMARY KEY,           -- ex: u01-3
  unit_id TEXT NOT NULL,
  en TEXT NOT NULL,
  pt TEXT NOT NULL,
  introduced_at TEXT,
  due TEXT,                      -- data da próxima revisão
  interval_days REAL NOT NULL DEFAULT 0,
  reps INTEGER NOT NULL DEFAULT 0,
  lapses INTEGER NOT NULL DEFAULT 0,
  best_score INTEGER NOT NULL DEFAULT 0,
  last_score INTEGER
);
CREATE TABLE IF NOT EXISTS attempt (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  chunk_id TEXT,
  expected TEXT,
  heard TEXT,
  score INTEGER,
  weak_words TEXT                -- json
);
CREATE TABLE IF NOT EXISTS note (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  text TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS mission (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  unit_id TEXT,
  xp_gained INTEGER NOT NULL DEFAULT 0,
  transcript TEXT               -- json: conversa do bloco de conversa
);
"""


def today() -> date:
    return date.today()


@contextmanager
def conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init(curriculum: dict):
    with conn() as c:
        c.executescript(SCHEMA)
        c.execute("INSERT OR IGNORE INTO learner (id) VALUES (1)")
        for unit in curriculum["units"]:
            for i, ch in enumerate(unit["chunks"]):
                c.execute(
                    "INSERT OR IGNORE INTO chunk (id, unit_id, en, pt) VALUES (?,?,?,?)",
                    (f"{unit['id']}-{i}", unit["id"], ch["en"], ch["pt"]),
                )
                # mantém o texto atualizado se o currículo for editado
                c.execute("UPDATE chunk SET en=?, pt=? WHERE id=?", (ch["en"], ch["pt"], f"{unit['id']}-{i}"))


def learner() -> dict:
    with conn() as c:
        return dict(c.execute("SELECT * FROM learner WHERE id=1").fetchone())


def touch_streak():
    """Chamado ao concluir uma missão. Sequência sobe 1 por dia; um dia perdido zera.
    (Sem punição além disso — TDAH + culpa = abandono.)"""
    lr = learner()
    t = today()
    last = date.fromisoformat(lr["last_day"]) if lr["last_day"] else None
    if last == t:
        streak, missions = lr["streak"], lr["missions_today"] + 1
    elif last == t - timedelta(days=1):
        streak, missions = lr["streak"] + 1, 1
    else:
        streak, missions = 1, 1
    with conn() as c:
        c.execute(
            "UPDATE learner SET streak=?, best_streak=MAX(best_streak, ?), last_day=?, missions_today=? WHERE id=1",
            (streak, streak, t.isoformat(), missions),
        )
    return streak


def add_xp(n: int):
    with conn() as c:
        c.execute("UPDATE learner SET xp = xp + ? WHERE id=1", (n,))


def set_unit_index(i: int):
    with conn() as c:
        c.execute("UPDATE learner SET unit_index=? WHERE id=1", (i,))


def chunks_due(limit: int) -> list[dict]:
    with conn() as c:
        rows = c.execute(
            "SELECT * FROM chunk WHERE introduced_at IS NOT NULL AND due <= ? "
            "ORDER BY last_score ASC, due ASC LIMIT ?",
            (today().isoformat(), limit),
        ).fetchall()
    return [dict(r) for r in rows]


def chunks_new(unit_id: str, limit: int) -> list[dict]:
    with conn() as c:
        rows = c.execute(
            "SELECT * FROM chunk WHERE unit_id=? AND introduced_at IS NULL ORDER BY rowid LIMIT ?",
            (unit_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def chunks_of_unit(unit_id: str) -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM chunk WHERE unit_id=? ORDER BY rowid", (unit_id,))]


def get_chunk(chunk_id: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM chunk WHERE id=?", (chunk_id,)).fetchone()
    return dict(r) if r else None


def save_chunk(ch: dict):
    with conn() as c:
        c.execute(
            "UPDATE chunk SET introduced_at=?, due=?, interval_days=?, reps=?, lapses=?, best_score=?, last_score=? WHERE id=?",
            (ch["introduced_at"], ch["due"], ch["interval_days"], ch["reps"], ch["lapses"],
             ch["best_score"], ch["last_score"], ch["id"]),
        )


def log_attempt(chunk_id, expected, heard, score, weak_words):
    with conn() as c:
        c.execute(
            "INSERT INTO attempt (at, chunk_id, expected, heard, score, weak_words) VALUES (?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), chunk_id, expected, heard, score, json.dumps(weak_words)),
        )


def recent_weak_words(limit_attempts: int = 40) -> list[str]:
    """Palavras que mais falharam nas últimas tentativas — vira contexto pro professor."""
    with conn() as c:
        rows = c.execute("SELECT weak_words FROM attempt ORDER BY id DESC LIMIT ?", (limit_attempts,)).fetchall()
    counts: dict[str, int] = {}
    for r in rows:
        for w in json.loads(r["weak_words"] or "[]"):
            counts[w] = counts.get(w, 0) + 1
    return [w for w, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:10]]


def active_notes(limit: int = 12) -> list[str]:
    with conn() as c:
        rows = c.execute("SELECT text FROM note WHERE active=1 ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [r["text"] for r in reversed(rows)]


def replace_notes(notes: list[str]):
    """O professor reescreve as anotações ao fim de cada missão (fica sempre curto e atual)."""
    now = datetime.now().isoformat(timespec="seconds")
    with conn() as c:
        c.execute("UPDATE note SET active=0 WHERE active=1")
        for n in notes[:12]:
            c.execute("INSERT INTO note (at, text) VALUES (?,?)", (now, n.strip()))


def start_mission(unit_id: str) -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO mission (started_at, unit_id) VALUES (?,?)",
            (datetime.now().isoformat(timespec="seconds"), unit_id),
        )
        return cur.lastrowid


def finish_mission(mission_id: int, xp: int, transcript: list):
    with conn() as c:
        c.execute(
            "UPDATE mission SET finished_at=?, xp_gained=?, transcript=? WHERE id=?",
            (datetime.now().isoformat(timespec="seconds"), xp, json.dumps(transcript, ensure_ascii=False), mission_id),
        )


def stats() -> dict:
    with conn() as c:
        learned = c.execute("SELECT COUNT(*) FROM chunk WHERE introduced_at IS NOT NULL").fetchone()[0]
        mastered = c.execute("SELECT COUNT(*) FROM chunk WHERE interval_days >= 7").fetchone()[0]
        total = c.execute("SELECT COUNT(*) FROM chunk").fetchone()[0]
        missions = c.execute("SELECT COUNT(*) FROM mission WHERE finished_at IS NOT NULL").fetchone()[0]
        due = c.execute(
            "SELECT COUNT(*) FROM chunk WHERE introduced_at IS NOT NULL AND due <= ?", (today().isoformat(),)
        ).fetchone()[0]
    return {"learned": learned, "mastered": mastered, "total": total, "missions": missions, "due": due}
