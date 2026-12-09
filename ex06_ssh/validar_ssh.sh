#!/bin/bash
# Ex. 6 - Valida o serviço SSH (estado, porta, processo) e faz uma conexão remota a partir do Windows
# Executar como root: sudo bash validar_ssh.sh   (depois do preparar_ssh.sh)

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"

USUARIO="kikea"
IP=$(ip -4 addr show eth0 | awk '/inet / {print $2}' | cut -d/ -f1)
# Cliente SSH do Windows: a conexão sai de outra máquina (o host Windows) e chega no Linux pela rede do WSL
SSH_WIN="/mnt/c/Windows/System32/OpenSSH/ssh.exe"
OPCOES='-i C:\Users\kikea\.ssh\at_redes_ed25519 -o UserKnownHostsFile=C:\Users\kikea\.ssh\known_hosts_at_redes -o StrictHostKeyChecking=accept-new -o BatchMode=yes'

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

executar() {
    echo "Ex. 6 - Validação do serviço SSH - $(date '+%d/%m/%Y %H:%M:%S')"
    systemctl start ssh

    echo
    echo "===== 1. Estado do serviço ====="
    rodar "systemctl status ssh --no-pager | head -12"
    rodar "systemctl status ssh.socket --no-pager | head -6"

    echo "===== 2. Porta em escuta ====="
    rodar "ss -tlnp '( sport = :22 )'"
    rodar "netstat -tlnp | grep ':22 '"

    echo "===== 3. Processo associado ====="
    rodar "pgrep -a sshd"
    rodar "lsof -nP -iTCP:22 -sTCP:LISTEN"

    echo "===== 4. Conexão remota controlada (Windows -> Linux $IP) ====="
    echo "\$ ssh.exe -i at_redes_ed25519 $USUARIO@$IP '<comandos>'   (executado no Windows)"
    INICIO=$(date '+%Y-%m-%d %H:%M:%S')
    # O comando remoto termina com sleep para dar tempo de ver a conexão aberta no servidor
    "$SSH_WIN" $OPCOES "$USUARIO@$IP" 'echo === saida do comando remoto ===; hostname; whoami; id; uptime; echo SSH_CONNECTION=$SSH_CONNECTION; sleep 4' 2>&1 | tr -d '\r' &
    sleep 2
    echo
    echo "Lado do servidor, com a sessão aberta:"
    rodar "ss -tnp '( sport = :22 )'"
    wait
    echo
    echo "Log do servidor SSH:"
    rodar "journalctl -u ssh --since '$INICIO' --no-pager | grep -E 'Accepted|session opened|Disconnected|closed'"
}

executar 2>&1 | tee "$EVID/validacao_ssh.txt"
