#!/bin/bash
# Ex. 4 - Inspeção manual de serviço TCP com telnet
# Abre "telnet example.org 80" no terminal para a sessão ser feita à mão e, em segundo plano,
# identifica o socket com ss, netstat e lsof assim que a resposta do servidor aparece na sessão.
# Executar como root (para o ss e o lsof mostrarem o processo): sudo bash sessao_telnet.sh
#
# Na sessão, enviar (o example.org fecha a conexão se a requisição não chegar em 15 s):
#   GET / HTTP/1.1
#   Host: example.org
#   (Enter numa linha vazia: fim dos headers, o servidor responde)
# Depois que a resposta aparecer: Ctrl+] e "quit" (no teclado ABNT2: Ctrl + a tecla do "[").

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"
HOST="example.org"
PORTA=80
BRUTO="/tmp/sessao_telnet.raw"

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

# O socket da sessão é identificado pela porta local que o kernel escolheu para o telnet,
# assim outras conexões na porta 80 (por exemplo, um TIME-WAIT antigo) não entram na evidência.
inspecionar() {
    PID=$1
    LOCAL=$2
    echo "Ex. 4 - Estado do socket durante e depois da sessão telnet - $(date '+%d/%m/%Y %H:%M:%S')"
    echo "Processo telnet: pid $PID | porta local escolhida pelo kernel: $LOCAL"
    echo
    echo "===== 1. Durante a sessão (resposta já recebida, conexão ainda aberta) ====="
    rodar "ss -tanp '( sport = :$LOCAL and dport = :$PORTA )'"
    rodar "netstat -tnp | grep ':$LOCAL '"
    rodar "lsof -nP -a -p $PID -iTCP"
    rodar "pgrep -a telnet"
    echo "Resumo (netstat): porta local | IP:porta remoto | estado | PID/processo"
    netstat -tnp | awk -v l=":$LOCAL" '$4 ~ l"$" {print "   " $4 " | " $5 " | " $6 " | " $7}'
    echo
}

rm -f "$BRUTO"

# 1. Em segundo plano: espera a linha de status do servidor aparecer na sessão, inspeciona o socket,
#    espera o telnet terminar e verifica o que sobrou do socket depois do quit
(
    until grep -qE "HTTP/1\.[01] [0-9]{3}" "$BRUTO" 2>/dev/null; do sleep 0.2; done
    sleep 0.5
    PID=$(pgrep -n -x telnet)
    LOCAL=$(ss -tanpH "( dport = :$PORTA )" | grep "pid=$PID," | awk '{print $4}' | awk -F: '{print $NF}' | head -1)
    inspecionar "$PID" "$LOCAL" > "$EVID/estado_socket.txt" 2>&1
    while kill -0 "$PID" 2>/dev/null; do sleep 0.2; done
    sleep 1
    # Quem fecha a conexão primeiro fica com o TIME-WAIT: o telnet (quit) ou o servidor
    if grep -q "Connection closed by foreign host" "$BRUTO"; then
        QUEM="o servidor fechou a conexão primeiro"
    else
        QUEM="o telnet fechou a conexão primeiro, com o quit"
    fi
    {
        echo "===== 2. Depois do fim da sessão ($QUEM) ====="
        rodar "ss -tano '( sport = :$LOCAL )'"
        rodar "pgrep -l telnet || echo 'nenhum processo telnet em execução'"
    } >> "$EVID/estado_socket.txt" 2>&1
) &
INSPECAO=$!

# 2. Sessão telnet feita à mão. O script grava o terminal: o que é enviado e o que o servidor responde
echo "Depois do \"Connected\", envie as duas linhas abaixo e aperte Enter duas vezes"
echo "(o example.org fecha a conexão se a requisição completa não chegar em 15 s):"
echo
echo "GET / HTTP/1.1"
echo "Host: example.org"
echo
echo "Quando a resposta aparecer: Ctrl+]  e depois  quit"
echo "(no teclado ABNT2, o Ctrl+] é Ctrl + a tecla do [ , a segunda à direita do P)"
echo
read -r -p "Aperte Enter para abrir a conexão... "
script -q -f -c "telnet $HOST $PORTA" "$BRUTO"

# 3. Se a resposta não apareceu, não há o que inspecionar
if ! grep -qE "HTTP/1\.[01] [0-9]{3}" "$BRUTO" 2>/dev/null; then
    kill $INSPECAO 2>/dev/null
    echo "A resposta do servidor não apareceu na sessão; rode de novo."
    exit 1
fi
wait $INSPECAO

# Transcrição da sessão sem os \r do terminal
tr -d '\r' < "$BRUTO" > "$EVID/sessao_telnet.txt"
rm -f "$BRUTO"

echo
cat "$EVID/sessao_telnet.txt" "$EVID/estado_socket.txt"
