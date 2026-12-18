#!/usr/bin/env bash
# Sobe o professor. Depois abra no navegador do Windows:  http://localhost:8765
cd "$(dirname "$0")"
source .venv/bin/activate
[ -f .env ] && set -a && source .env && set +a

# Se instalou as bibliotecas CUDA pelo pip, aponta pra elas (GPU no WSL)
NV=$(python -c "import nvidia, os; print(os.path.dirname(nvidia.__path__[0]))" 2>/dev/null)
if [ -n "$NV" ]; then
  export LD_LIBRARY_PATH="$NV/nvidia/cublas/lib:$NV/nvidia/cudnn/lib:$LD_LIBRARY_PATH"
fi

# Garante que vai usar a sua assinatura, e não cobrança por API
unset ANTHROPIC_API_KEY

echo "Abrindo em http://localhost:8765  (a 1a vez demora um pouco: baixa o modelo de reconhecimento de voz)"
python -m app.server
