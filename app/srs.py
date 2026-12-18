"""Revisão espaçada simples (estilo Leitner/SM-2 leve).
A nota da pronúncia decide quando a frase volta: falou bem -> volta bem depois; travou -> volta amanhã."""
from datetime import date, timedelta

GOOD = 85   # acima disso, a frase está "dominada" nesta tentativa
OK = 60     # entre OK e GOOD: entendível, mas precisa de mais treino


def grade(chunk: dict, score: int, on: date | None = None) -> dict:
    on = on or date.today()
    ch = dict(chunk)
    first_time = ch.get("introduced_at") is None
    if first_time:
        ch["introduced_at"] = on.isoformat()

    interval = float(ch.get("interval_days") or 0)
    if score >= GOOD:
        interval = 1 if interval < 1 else round(interval * 2.5, 1)
        ch["reps"] = ch.get("reps", 0) + 1
    elif score >= OK:
        interval = 1 if interval < 1 else round(max(1, interval * 1.3), 1)
        ch["reps"] = ch.get("reps", 0) + 1
    else:
        if not first_time and interval >= 1:
            ch["lapses"] = ch.get("lapses", 0) + 1
        interval = 0  # volta ainda hoje (na próxima missão) / amanhã

    ch["interval_days"] = interval
    ch["due"] = (on + timedelta(days=int(round(interval)))).isoformat()
    ch["last_score"] = score
    ch["best_score"] = max(ch.get("best_score") or 0, score)
    return ch


def unit_complete(chunks: list[dict]) -> bool:
    """Unidade concluída quando todas as frases foram apresentadas e a média das melhores notas é boa."""
    if not chunks or any(c.get("introduced_at") is None for c in chunks):
        return False
    return sum(c["best_score"] for c in chunks) / len(chunks) >= 75
