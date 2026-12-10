#!/bin/bash
# Ex. 9 - Sobe o servidor HTTP, captura o tráfego, gera requisições válidas e inválidas
# e depois analisa o log e confere a coerência entre log, respostas e tráfego.
# Executar como root (a captura precisa): sudo bash rodar_ex09.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
PY="$PASTA/../venv/bin/python"
cd "$PASTA"
mkdir -p evidencias logs
rm -f logs/acessos.log    # começa com o log limpo para a evidência ficar só com esta execução

# 1. Servidor e captura em segundo plano
python3 -u servidor_http.py > evidencias/saida_servidor.txt 2>&1 &
SERVIDOR=$!
"$PY" -u captura_http.py 25 > evidencias/saida_captura.txt 2>&1 &
CAPTURA=$!
for i in $(seq 40); do grep -q "Capturando" evidencias/saida_captura.txt 2>/dev/null && break; sleep 0.5; done
grep -q "Capturando" evidencias/saida_captura.txt || { echo "a captura não iniciou:"; cat evidencias/saida_captura.txt; kill $SERVIDOR 2>/dev/null; exit 1; }
sleep 1

# 2. Algumas respostas completas (cabeçalhos + corpo) com curl
rodar() {
    echo "\$ $1"
    eval "$1" | tr -d '\r'
    echo; echo
}
{
    rodar "curl -s -i http://127.0.0.1:8080/status"
    rodar "curl -s -i -X POST -H 'Content-Type: application/json' -d '{\"texto\": \"enviada pelo curl\"}' http://127.0.0.1:8080/mensagens"
    rodar "curl -s -i -X DELETE http://127.0.0.1:8080/mensagens"
    rodar "curl -s -i http://127.0.0.1:8080/nao-existe"
} | tee evidencias/respostas_curl.txt

# 3. Requisições válidas e inválidas, de dois IPs de origem
python3 gerar_requisicoes.py | tee evidencias/saida_cliente.txt

# 4. Fim da captura, encerra o servidor e analisa
wait $CAPTURA
kill $SERVIDOR
echo
echo "===== Análise do log ====="
python3 analisa_logs.py | tee evidencias/analise_logs.txt
echo
echo "===== Coerência log x respostas x tráfego ====="
"$PY" coerencia.py | tee evidencias/coerencia.txt
