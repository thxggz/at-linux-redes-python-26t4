#!/bin/bash
# Ex. 12 - Demonstração do agente de diagnóstico: requisições válidas (do Windows e local),
# entradas inválidas tratadas, IP fora da lista, testes de protocolo e encerramento correto
# Executar como root (a captura precisa): sudo bash rodar_ex12.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
PY="$PASTA/../venv/bin/python"
PYTHON_WINDOWS=${PYTHON_WINDOWS:-/mnt/c/Python312/python.exe}   # Python do Windows (pode trocar pela variável)
cd "$PASTA"
mkdir -p evidencias relatorios
rm -f relatorios/*.json
IP_ETH0=$(ip -4 -o addr show eth0 | awk '{print $4}' | cut -d/ -f1)
GATEWAY=$(ip route show default | awk '{print $3}')

systemctl start ssh    # o SSH do Ex. 6 em escuta, para aparecer no relatório

# Agente em segundo plano. Clientes aceitos: o próprio host e o Windows
# (no WSL as conexões vindas do Windows chegam com o IP do gateway)
"$PY" -u agente_servidor.py --porta 9500 --permitidos "127.0.0.1,$GATEWAY" > evidencias/log_agente.txt 2>&1 &
AGENTE=$!
for i in $(seq 40); do grep -q "aguardando" evidencias/log_agente.txt 2>/dev/null && break; sleep 0.5; done
grep -q "aguardando" evidencias/log_agente.txt || { echo "o agente não subiu:"; cat evidencias/log_agente.txt; exit 1; }

{
    echo "===== 1. Requisição válida feita do Windows (consulta remota ao agente no WSL) ====="
    echo "\$ python.exe agente_cliente.py $IP_ETH0 --dominio example.org --portas 20-1024"
    $PYTHON_WINDOWS -X utf8 agente_cliente.py "$IP_ETH0" --dominio example.org --portas 20-1024 | tr -d '\r'
    echo "código de saída: ${PIPESTATUS[0]}"
} 2>&1 | tee evidencias/1_valida_windows.txt

{
    echo "===== 2. Requisição válida local, com outros parâmetros ====="
    echo "\$ python3 agente_cliente.py 127.0.0.1 --dominio wikipedia.org --portas 1-100"
    python3 agente_cliente.py 127.0.0.1 --dominio wikipedia.org --portas 1-100
    echo "código de saída: $?"
    echo
    echo "===== 3. Domínio com formato válido mas inexistente: a coleta de DNS falha e o resto continua ====="
    echo "\$ python3 agente_cliente.py 127.0.0.1 --dominio nao-existe-at-redes.invalid --portas 20-30"
    python3 agente_cliente.py 127.0.0.1 --dominio nao-existe-at-redes.invalid --portas 20-30
    echo "código de saída: $?"
} 2>&1 | tee evidencias/2_valida_local_e_falha_dns.txt

{
    echo "===== 4. Parâmetros inválidos (recusados pela validação do agente) ====="
    for opcoes in "--dominio example.org;ls" "--portas 1-70000" "--portas 1-5000" "--portas abc" "--comando shell"; do
        echo "\$ python3 agente_cliente.py 127.0.0.1 $opcoes"
        python3 agente_cliente.py 127.0.0.1 $opcoes
        echo "código de saída: $?"
        echo
    done
    echo "===== 5. Cliente fora da lista de IPs permitidos (o WSL conectando pelo IP da eth0) ====="
    echo "\$ python3 agente_cliente.py $IP_ETH0"
    python3 agente_cliente.py "$IP_ETH0"
    echo "código de saída: $?"
} 2>&1 | tee evidencias/3_entradas_invalidas.txt

{
    echo "===== 6. Testes de protocolo: JSON inválido, tamanho acima do limite, timeout ====="
    python3 -u testes_invalidos.py 127.0.0.1 9500
} 2>&1 | tee evidencias/4_testes_protocolo.txt

# O kill e o wait ficam fora de "{ } | tee": o pipe roda em um subshell, e o wait só funciona
# no shell que criou o processo do agente
ENCERRAMENTO=evidencias/5_encerramento.txt
{
    echo "===== 7. Encerramento correto ====="
    echo "\$ ss -tlnp '( sport = :9500 )'   (agente escutando)"
    ss -tlnp '( sport = :9500 )'
    echo
    echo "\$ ss -tanp state established '( sport = :9500 or dport = :9500 )'   (nenhuma conexão presa)"
    ss -tanp state established '( sport = :9500 or dport = :9500 )'
    echo
    echo "\$ ss -tanp state close-wait '( sport = :9500 or dport = :9500 )'   (nenhum socket esquecido sem close)"
    ss -tanp state close-wait '( sport = :9500 or dport = :9500 )'
    echo
    echo "Conexões já encerradas em TIME-WAIT (fechamento normal do TCP): $(ss -Htan state time-wait '( sport = :9500 or dport = :9500 )' | wc -l)"
    echo
    echo "\$ kill -TERM $AGENTE"
} > "$ENCERRAMENTO" 2>&1
kill -TERM $AGENTE
wait $AGENTE
echo "agente terminou com código $?" >> "$ENCERRAMENTO"
{
    echo
    echo "\$ ss -tlnp '( sport = :9500 )'   (depois: porta liberada)"
    ss -tlnp '( sport = :9500 )'
    echo
    echo "\$ python3 agente_cliente.py 127.0.0.1   (agente fora do ar)"
    python3 agente_cliente.py 127.0.0.1
    echo "código de saída: $?"
    echo
    echo "\$ ls -l relatorios/"
    ls -l relatorios/
} >> "$ENCERRAMENTO" 2>&1
cat "$ENCERRAMENTO"

echo
echo "===== Log do agente ====="
cat evidencias/log_agente.txt
