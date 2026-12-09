#!/bin/bash
# Ex. 5 - Executa tudo em sequência e grava as saídas em evidencias/
# Uso: bash rodar_ex05.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
PY="$PASTA/../venv/bin/python"
cd "$PASTA"

bash gerar_traces.sh | tee evidencias/saida_gerar_traces.txt
"$PY" analisa_traces.py evidencias/trace_sem_redirect.txt evidencias/trace_com_redirect.txt | tee evidencias/saida_analisa_traces.txt
"$PY" resolucao_dns.py www.wikipedia.org | tee evidencias/saida_resolucao_dns.txt
"$PY" compara_ips.py evidencias/trace_sem_redirect.txt evidencias/trace_com_redirect.txt | tee evidencias/saida_compara_ips.txt
