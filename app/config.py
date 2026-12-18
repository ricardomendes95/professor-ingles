"""Configuração central. Tudo pode ser trocado por variável de ambiente (arquivo .env opcional)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
MODELS_DIR = Path(os.getenv("MODELS_DIR", ROOT / "models"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "tts_cache").mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "progresso.db"
CURRICULUM_PATH = Path(__file__).resolve().parent / "curriculum.json"

# --- Reconhecimento de fala (faster-whisper) ---
# "small" é o melhor equilíbrio para RTX 3050 4GB ou CPU i7. "medium" se a GPU estiver funcionando bem.
# Multilíngue de propósito: na conversa você vai misturar português e inglês.
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")  # auto | cuda | cpu

# --- Voz do professor (Kokoro) ---
KOKORO_MODEL = MODELS_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES = MODELS_DIR / "voices-v1.0.bin"
VOICE_EN = os.getenv("VOICE_EN", "af_heart")   # voz americana
VOICE_PT = os.getenv("VOICE_PT", "pf_dora")    # voz brasileira
SPEED_EN = float(os.getenv("SPEED_EN", "0.85"))  # um pouco mais devagar para iniciante

# --- Cérebro (Claude via Agent SDK, usando o login da sua assinatura) ---
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "sonnet")  # "haiku" responde mais rápido
TUTOR_FAKE = os.getenv("TUTOR_FAKE", "0") == "1"    # modo de teste sem Claude

# --- Ritmo das missões (pensado para TDAH) ---
MISSION_MINUTES = int(os.getenv("MISSION_MINUTES", "15"))
NEW_CHUNKS_PER_MISSION = int(os.getenv("NEW_CHUNKS_PER_MISSION", "4"))
MAX_REVIEWS_PER_MISSION = int(os.getenv("MAX_REVIEWS_PER_MISSION", "8"))
