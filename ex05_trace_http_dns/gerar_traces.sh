#!/bin/bash
# Ex. 5 - Gera os dois traces do curl, variando uma única condição: seguir ou não o redirecionamento.
# Uso: bash gerar_traces.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"
URL="http://www.wikipedia.org/"      # responde 301 mandando para https://www.wikipedia.org/
# -w imprime um resumo de cada execução: status, IP:porta remotos, redirecionamentos e URL final
FORMATO='   status: %{http_code} | IP remoto: %{remote_ip}:%{remote_port} | redirecionamentos seguidos: %{num_redirects} | URL final: %{url_effective}\n'

echo "Trace 1 - sem seguir redirecionamento:"
echo "\$ curl -s --trace-ascii trace_sem_redirect.txt -o /dev/null -w '$FORMATO' $URL"
curl -s --trace-ascii "$EVID/trace_sem_redirect.txt" -o /dev/null -w "$FORMATO" "$URL"

echo
echo "Trace 2 - seguindo o redirecionamento (-L):"
echo "\$ curl -s -L --trace-ascii trace_com_redirect.txt -o /dev/null -w '$FORMATO' $URL"
curl -s -L --trace-ascii "$EVID/trace_com_redirect.txt" -o /dev/null -w "$FORMATO" "$URL"

# O servidor devolve o IP público da minha casa (x-client-ip) e a localização (cookie GeoIP).
# Como o repositório é público, esses dois valores são ocultados nos traces antes da análise.
sed -i -E 's/(x-client-ip: ).*/\1[IP público ocultado]/I; s/(GeoIP=[A-Z]{2}):[^;]*/\1:[localização ocultada]/' \
    "$EVID"/trace_*.txt
echo
echo "IP público e localização ocultados nos traces: $(grep -ciE 'ocultad' "$EVID"/trace_com_redirect.txt) linha(s) no trace 2"

echo
ls -l "$EVID"/trace_*.txt
