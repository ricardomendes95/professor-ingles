"""Ouvido e voz, 100% locais.
- Ouvido: faster-whisper (GPU se disponível, senão CPU int8).
- Voz: Kokoro (inglês americano + português brasileiro)."""
import hashlib
import io
import logging
import threading

import numpy as np
import soundfile as sf

from . import config

log = logging.getLogger("speech")
_lock = threading.Lock()
_whisper = None
_kokoro = None


def _load_whisper():
    global _whisper
    if _whisper is not None:
        return _whisper
    from faster_whisper import WhisperModel

    tries = []
    if config.WHISPER_DEVICE in ("auto", "cuda"):
        tries.append(("cuda", "float16"))
    if config.WHISPER_DEVICE in ("auto", "cpu"):
        tries.append(("cpu", "int8"))
    last_err = None
    for device, ctype in tries:
        try:
            _whisper = WhisperModel(config.WHISPER_MODEL, device=device, compute_type=ctype,
                                    download_root=str(config.MODELS_DIR / "whisper"))
            # força um teste rápido (na GPU, erros de CUDA só aparecem na primeira inferência)
            silent = np.zeros(16000, dtype=np.float32)
            list(_whisper.transcribe(silent, language="en")[0])
            log.info("Whisper '%s' carregado em %s (%s)", config.WHISPER_MODEL, device, ctype)
            return _whisper
        except Exception as e:  # noqa: BLE001
            last_err = e
            log.warning("Whisper não carregou em %s: %s", device, e)
            _whisper = None
    raise RuntimeError(f"Não consegui carregar o Whisper: {last_err}")


def transcribe(audio_bytes: bytes, lang: str | None) -> dict:
    """lang='en' para exercícios de pronúncia; None para conversa (detecta pt/en sozinho).
    IMPORTANTE: não passamos a frase esperada pro Whisper, senão ele 'ouve' o que queria ouvir."""
    model = _load_whisper()
    with _lock:
        segments, info = model.transcribe(
            io.BytesIO(audio_bytes),
            language=lang,
            beam_size=5,
            temperature=0.0,
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        words, text = [], []
        for seg in segments:
            text.append(seg.text.strip())
            for w in seg.words or []:
                words.append((w.word.strip(), float(w.probability)))
    return {"text": " ".join(t for t in text if t), "words": words, "lang": info.language}


def _load_kokoro():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(config.KOKORO_MODEL), str(config.KOKORO_VOICES))
    return _kokoro


def synthesize(text: str, lang: str = "en", speed: float | None = None) -> bytes:
    """Gera WAV. Usa cache em disco: frases do currículo saem instantâneas na 2ª vez."""
    lang = "pt" if lang.startswith("pt") else "en"
    speed = speed or (config.SPEED_EN if lang == "en" else 1.0)
    key = hashlib.sha1(f"{lang}|{speed}|{text}".encode()).hexdigest()
    path = config.DATA_DIR / "tts_cache" / f"{key}.wav"
    if path.exists():
        return path.read_bytes()
    k = _load_kokoro()
    voice = config.VOICE_EN if lang == "en" else config.VOICE_PT
    code = "en-us" if lang == "en" else "pt-br"
    with _lock:
        samples, sr = k.create(text, voice=voice, speed=speed, lang=code)
    buf = io.BytesIO()
    sf.write(buf, samples, sr, format="WAV")
    data = buf.getvalue()
    path.write_bytes(data)
    return data


def warmup():
    """Carrega os modelos na inicialização para a primeira fala não demorar."""
    try:
        _load_kokoro()
        synthesize("Hi!", "en")
    except Exception as e:  # noqa: BLE001
        log.error("Kokoro falhou: %s", e)
    try:
        _load_whisper()
    except Exception as e:  # noqa: BLE001
        log.error("%s", e)
