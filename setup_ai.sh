#!/usr/bin/env sh
set -eu

if ! command -v ollama >/dev/null 2>&1; then
    echo "Instale e abra o Ollama em https://ollama.com/download antes de continuar." >&2
    exit 1
fi

echo "Baixando qwen2.5:3b para as sugestoes locais..."
ollama pull qwen2.5:3b
echo "Modelo pronto. Inicie o VoxBridge e abra http://127.0.0.1:8000."
