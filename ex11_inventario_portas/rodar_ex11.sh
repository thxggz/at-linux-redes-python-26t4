#!/bin/bash
# Ex. 11 - Inventário de portas do próprio host, correlação com ss/lsof/netstat,
# exposição excessiva e mitigação (com nova varredura para comprovar)
# Executar como root: sudo bash rodar_ex11.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
PY="$PASTA/../venv/bin/python"
cd "$PASTA"
mkdir -p evidencias
IP_ETH0=$(ip -4 -o addr show eth0 | awk '{print $4}' | cut -d/ -f1)
CURL_WINDOWS=/mnt/c/Windows/System32/curl.exe

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

# Serviços do cenário: SSH (Ex. 6) e um servidor HTTP de desenvolvimento esquecido no ar,
# escutando em todas as interfaces (0.0.0.0) e servindo a pasta do exercício
systemctl start ssh
python3 -m http.server 8000 --directory "$PASTA" > /dev/null 2>&1 &
HTTP_PID=$!
sleep 1

{
    echo "===== 1. Portas em escuta antes da varredura ====="
    rodar "ss -tlnp"
    echo "===== 2. Varredura com python-nmap (loopback e IP da eth0) ====="
    "$PY" inventario_nmap.py 127.0.0.1 "$IP_ETH0"
} 2>&1 | tee evidencias/inventario_antes.txt

{
    echo "===== Correlação das portas 22 e 8000 com ss, lsof e netstat ====="
    rodar "ss -tlnp '( sport = :22 or sport = :8000 )'"
    rodar "lsof -nP -iTCP:22 -iTCP:8000 -sTCP:LISTEN"
    rodar "netstat -tlnp | grep -E ':(22|8000) '"
    rodar "pgrep -a sshd"
    rodar "pgrep -a -f http.server"
} 2>&1 | tee evidencias/correlacao.txt

{
    echo "===== Exposição: outra máquina (o Windows) acessa a porta 8000 pela rede e lista os arquivos ====="
    rodar "$CURL_WINDOWS -sS -m 3 http://$IP_ETH0:8000/ | tr -d '\r' | grep -E '<title>|<li>'"
    echo "(e baixa qualquer arquivo da pasta, sem senha:)"
    rodar "$CURL_WINDOWS -sS -m 3 http://$IP_ETH0:8000/rodar_ex11.sh | tr -d '\r' | head -4"
} 2>&1 | tee evidencias/exposicao.txt

# Mitigação: o servidor passa a escutar só no loopback
kill $HTTP_PID
sleep 1
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$PASTA" > /dev/null 2>&1 &
HTTP_PID=$!
sleep 1

{
    echo "===== Mitigação: http.server reiniciado com --bind 127.0.0.1 ====="
    rodar "ss -tlnp '( sport = :8000 )'"
    echo "===== Nova varredura no IP da eth0: só a porta 22 continua acessível pela rede ====="
    "$PY" inventario_nmap.py "$IP_ETH0"
    echo
    echo "===== Conferência das duas portas no IP da eth0 (8000 agora fechada) ====="
    "$PY" inventario_nmap.py "$IP_ETH0" --portas 22,8000
    echo
    echo "===== Uso local continua funcionando ====="
    "$PY" inventario_nmap.py 127.0.0.1 --portas 8000
    echo
    echo "===== O Windows não consegue mais acessar ====="
    rodar "$CURL_WINDOWS -sS -m 3 http://$IP_ETH0:8000/ 2>&1 | tr -d '\r'"
} 2>&1 | tee evidencias/inventario_depois.txt

kill $HTTP_PID
