"""Avaliação de pronúncia local.

Como funciona (sendo honesto sobre o limite): o Whisper transcreve o que você disse SEM saber
a frase esperada. Depois alinhamos palavra por palavra com a frase alvo e usamos a confiança
do Whisper em cada palavra. Isso mede INTELIGIBILIDADE — se um ouvinte entenderia você —
que é exatamente o que importa para conversar. Não é uma análise de fonemas de laboratório.
"""
import re
from difflib import SequenceMatcher

CONF_OK = 0.70      # confiança mínima para considerar a palavra "clara"

_CONTRACTIONS = {
    "im": "i'm", "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "cant": "can't",
    "wont": "won't", "its": "it's", "thats": "that's", "id": "i'd", "ill": "i'll",
    "youre": "you're", "shes": "she's", "hes": "he's", "lets": "let's", "whats": "what's",
}
_NUMBERS = {
    "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
    "8": "eight", "9": "nine", "10": "ten", "13": "thirteen", "30": "thirty", "35": "thirty-five",
}


def norm_word(w: str) -> str:
    w = w.lower().strip().replace("’", "'")
    w = re.sub(r"[^a-z0-9'\-]", "", w).strip("'-")
    w = _NUMBERS.get(w, w)
    key = w.replace("'", "")
    return _CONTRACTIONS.get(key, w)


def score_attempt(expected: str, heard_words: list[tuple[str, float]]) -> dict:
    """expected: frase alvo. heard_words: [(palavra, probabilidade)] vindo do Whisper.
    Retorna nota 0-100 e o status de cada palavra alvo: ok | fraca | faltou."""
    exp_display = [w for w in re.split(r"\s+", expected.strip()) if w and w not in {"-", "..."}]
    exp = [norm_word(w) for w in exp_display]
    # remove itens que viraram vazios (pontuação solta), mantendo o display alinhado
    pairs = [(d, n) for d, n in zip(exp_display, exp) if n]
    exp_display, exp = [p[0] for p in pairs], [p[1] for p in pairs]

    heard: list[tuple[str, float]] = []
    for w, p in heard_words:
        for part in w.split():
            for sub in norm_word(part).split("-"):
                if sub:
                    heard.append((sub, p))
    # "thirty-five" aparece como 2 palavras no alvo também
    exp_flat, owner = [], []
    for i, n in enumerate(exp):
        for part in n.split("-"):
            exp_flat.append(part)
            owner.append(i)

    status = ["faltou"] * len(exp)
    conf = [0.0] * len(exp)
    sm = SequenceMatcher(a=exp_flat, b=[h[0] for h in heard], autojunk=False)
    matched_parts: dict[int, list[float]] = {}
    for block in sm.get_matching_blocks():
        for k in range(block.size):
            i_flat, j = block.a + k, block.b + k
            matched_parts.setdefault(owner[i_flat], []).append(heard[j][1])
    for i in range(len(exp)):
        parts_needed = sum(1 for o in owner if o == i)
        got = matched_parts.get(i, [])
        if len(got) == parts_needed:
            conf[i] = min(got)
            status[i] = "ok" if conf[i] >= CONF_OK else "fraca"

    # pontuação: palavra ok = 1, fraca = 0.6, faltou = 0; palavras extras pesam pouco
    pts = sum(1.0 if s == "ok" else 0.6 if s == "fraca" else 0.0 for s in status)
    extra = max(0, len(heard) - len(exp_flat))
    score = 0 if not exp else round(100 * pts / (len(exp) + 0.25 * extra))
    score = max(0, min(100, score))

    words = [{"word": d, "status": s, "conf": round(c, 2)} for d, s, c in zip(exp_display, status, conf)]
    weak = [norm_word(w["word"]) for w in words if w["status"] != "ok"]
    return {"score": score, "words": words, "weak_words": weak}
