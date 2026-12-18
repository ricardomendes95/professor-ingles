#!/usr/bin/env bash
# Instalação única (WSL2/Ubuntu ou Linux). Rode:  bash setup.sh
set -e
cd "$(dirname "$0")"

echo "==> Criando ambiente Python (.venv)"
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip -q
pip install -r requirements.txt -q

echo "==> Baixando a voz da professora (Kokoro, ~350 MB, só uma vez)"
mkdir -p models
BASE=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
[ -f models/kokoro-v1.0.onnx ] || curl -L -o models/kokoro-v1.0.onnx "$BASE/kokoro-v1.0.onnx"
[ -f models/voices-v1.0.bin ]  || curl -L -o models/voices-v1.0.bin  "$BASE/voices-v1.0.bin"

if command -v nvidia-smi >/dev/null 2>&1; then
  echo "==> Placa NVIDIA detectada: instalando bibliotecas CUDA para o reconhecimento de voz rodar na GPU"
  pip install -q nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*" || echo "(sem problema: vai rodar na CPU)"
fi

echo
echo "Pronto! Falta só uma coisa: fazer login com sua conta Claude (uma vez só):"
echo "   npx @anthropic-ai/claude-code      -> dentro dele digite /login e entre com sua conta PRO pessoal"
echo "Depois rode:  bash start.sh"
