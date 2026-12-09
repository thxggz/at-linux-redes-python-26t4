#!/bin/bash
# Ex. 5 - Gera os dois traces do curl, variando uma única condição: seguir ou não o redirecionamento.
# Uso: bash gerar_traces.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"
URL="http://www.wikipedia.org/"      # responde 301 mandando para https://www.wikipedia.org/

echo "Trace 1 - sem seguir redirecionamento:"
echo "\$ curl --trace-ascii trace_sem_redirect.txt -o /dev/null $URL"
curl -s --trace-ascii "$EVID/trace_sem_redirect.txt" -o /dev/null \
     -w "   status: %{http_code} | IP remoto: %{remote_ip}:%{remote_port} | redirecionamentos seguidos: %{num_redirects} | URL final: %{url_effective}\n" "$URL"

echo
echo "Trace 2 - seguindo o redirecionamento (-L):"
echo "\$ curl -L --trace-ascii trace_com_redirect.txt -o /dev/null $URL"
curl -s -L --trace-ascii "$EVID/trace_com_redirect.txt" -o /dev/null \
     -w "   status: %{http_code} | IP remoto: %{remote_ip}:%{remote_port} | redirecionamentos seguidos: %{num_redirects} | URL final: %{url_effective}\n" "$URL"

echo
ls -l "$EVID"/trace_*.txt
