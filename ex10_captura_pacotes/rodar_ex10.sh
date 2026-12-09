#!/bin/bash
# Ex. 10 - Inicia a captura (30 s), gera o tráfego durante ela e mostra a análise
# Executar como root (a captura precisa): sudo bash rodar_ex10.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
PY="$PASTA/../venv/bin/python"
cd "$PASTA"
mkdir -p evidencias

"$PY" -u captura_analise.py 30 > evidencias/saida_captura_analise.txt 2>&1 &
CAPTURA=$!
until grep -q "Capturando" evidencias/saida_captura_analise.txt 2>/dev/null; do sleep 0.5; done
sleep 1

bash gerar_trafego.sh | tee evidencias/trafego_gerado.txt
echo
echo "Aguardando o fim da captura..."
wait $CAPTURA
cat evidencias/saida_captura_analise.txt
