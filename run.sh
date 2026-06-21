#!/usr/bin/env bash
# Sobe o Font Converter localmente.
# Cria um venv na primeira execucao, instala as dependencias e inicia o servidor.
#
#   ./run.sh                  # porta padrao 8080
#   ./run.sh 9000             # porta customizada
#
set -euo pipefail

cd "$(dirname "$0")"

PORT="${1:-8080}"
VENV=".venv"

# Considera o venv pronto apenas se o pip dele existir (o venv pode ser criado
# pela metade quando o pacote python3-venv/ensurepip nao esta instalado).
if [ ! -x "$VENV/bin/pip" ]; then
  echo "==> Criando ambiente virtual em $VENV"
  rm -rf "$VENV"
  python3 -m venv "$VENV" 2>/dev/null || true
  if [ ! -x "$VENV/bin/pip" ]; then
    rm -rf "$VENV"
    echo "ERRO: nao foi possivel criar o ambiente virtual." >&2
    echo "      Instale o pacote do venv e rode de novo:" >&2
    echo "        sudo apt install python3-venv" >&2
    exit 1
  fi
  echo "==> Instalando dependencias"
  "$VENV/bin/pip" install --quiet --upgrade pip
  "$VENV/bin/pip" install --quiet -r requirements.txt
fi

echo "==> Servidor em http://localhost:$PORT  (Ctrl+C para parar)"
exec "$VENV/bin/uvicorn" app.main:app --host 0.0.0.0 --port "$PORT"
