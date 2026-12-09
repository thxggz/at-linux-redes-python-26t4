#!/bin/bash
# Ex. 4 - Inspeção manual de serviço TCP com telnet
# Abre uma sessão telnet com example.org na porta 80 (o mesmo teste feito em aula), digita uma
# requisição HTTP e, com a conexão ainda aberta, identifica o socket com ss, netstat e lsof.
# Executar como root (para ver o processo dono do socket): sudo bash sessao_telnet.sh
#
# Para fazer à mão, em dois terminais:
#   terminal 1: telnet example.org 80  -> digitar as 3 linhas abaixo (a última é um Enter vazio)
#   terminal 2: sudo ss -tanp '( dport = :80 )' ; sudo netstat -tnp ; sudo lsof -nP -iTCP:80

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"
HOST="example.org"
PORTA=80

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

# O que é "digitado" no telnet, com pausas como numa digitação manual.
# Enter = \n (o telnet converte para CRLF, que é o que o HTTP espera).
# No fim, Ctrl+] (\035) abre o prompt do telnet e o quit encerra a conexão.
digitar() {
    sleep 2
    printf 'GET / HTTP/1.1\n';   sleep 0.5
    printf 'Host: example.org\n'; sleep 0.5
    printf '\n'                   # linha em branco = fim dos headers, o servidor responde
    sleep 6                       # a conexão continua aberta (keep-alive) enquanto inspeciono
    printf '\035';                sleep 0.5
    printf 'quit\n';              sleep 1
}

inspecionar() {
    echo "Ex. 4 - Estado do socket durante e depois da sessão telnet - $(date '+%d/%m/%Y %H:%M:%S')"
    echo
    echo "===== 1. Durante a sessão (resposta já recebida, conexão ainda aberta) ====="
    rodar "ss -tanp '( dport = :$PORTA )'"
    rodar "netstat -tnp | grep ':$PORTA '"
    rodar "lsof -nP -iTCP:$PORTA -sTCP:ESTABLISHED"
    rodar "pgrep -a telnet"
    echo "Resumo (netstat): porta local | IP:porta remoto | estado | PID/processo"
    netstat -tnp | awk -v p=":$PORTA" '$5 ~ p"$" {print "   " $4 " | " $5 " | " $6 " | " $7}'
    echo
}

# 0. Começa sem conexões antigas na porta 80 (um TIME-WAIT dura 60 s e confundiria a evidência)
while [ -n "$(ss -tanH '( dport = :'$PORTA' )')" ]; do
    echo "aguardando conexões antigas na porta $PORTA terminarem..."
    sleep 5
done

# 1. Sessão telnet: o script cria um terminal (pty) para o telnet, assim o que é digitado
#    aparece na transcrição igual a uma sessão manual
digitar | script -q -E always -c "telnet $HOST $PORTA" /tmp/sessao_telnet.raw > /dev/null &

# 2. Enquanto a sessão está aberta, inspeciona o estado local
sleep 5
inspecionar > "$EVID/estado_socket.txt" 2>&1

# 3. Espera o quit e verifica o que sobrou do socket depois do fechamento
wait
sleep 1
{
    echo "===== 2. Depois do quit (o telnet fechou a conexão primeiro) ====="
    rodar "ss -tano '( dport = :$PORTA )'"
    rodar "pgrep -l telnet || echo 'nenhum processo telnet em execução'"
} >> "$EVID/estado_socket.txt" 2>&1

# Transcrição da sessão sem os \r do terminal
tr -d '\r' < /tmp/sessao_telnet.raw > "$EVID/sessao_telnet.txt"
rm -f /tmp/sessao_telnet.raw

cat "$EVID/sessao_telnet.txt" "$EVID/estado_socket.txt"
