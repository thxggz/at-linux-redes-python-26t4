#!/bin/bash
# Ex. 3 (parte 2) - Override controlado no /etc/hosts
# Faz backup, força example.org para 127.0.0.1, comprova o efeito na resolução e restaura o arquivo.
# Executar como root: sudo bash override_hosts.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"

NOME="example.org"
IP_OVERRIDE="127.0.0.1"
BACKUP="/etc/hosts.bak_ex03"

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

executar() {
    echo "Ex. 3 - Override no /etc/hosts - $(date '+%d/%m/%Y %H:%M:%S')"

    echo
    echo "===== 1. Antes: como $NOME é resolvido ====="
    echo "Ordem de consulta de nomes do sistema (files = /etc/hosts, depois dns):"
    rodar "grep '^hosts' /etc/nsswitch.conf"
    rodar "cat /etc/hosts"
    rodar "getent ahostsv4 $NOME"
    rodar "ping -c 1 -W 2 $NOME"

    echo "===== 2. Backup do arquivo ====="
    echo "Hash do arquivo original (para provar no final que ele voltou igual):"
    rodar "sha256sum /etc/hosts"
    HASH_ORIGINAL=$(sha256sum < /etc/hosts)
    rodar "cp -p /etc/hosts $BACKUP"
    rodar "ls -l /etc/hosts $BACKUP"
    # Rollback garantido: se o script parar no meio, o arquivo original volta
    trap 'cp -p "$BACKUP" /etc/hosts 2>/dev/null' EXIT

    echo "===== 3. Override ====="
    echo "$IP_OVERRIDE   $NOME   # override temporario do Ex. 3" >> /etc/hosts
    rodar "tail -2 /etc/hosts"
    rodar "sha256sum /etc/hosts"

    echo "===== 4. Efeito na resolução ====="
    rodar "getent ahostsv4 $NOME"
    rodar "ping -c 1 -W 2 $NOME"
    echo "O dig pergunta direto ao servidor DNS e não lê o /etc/hosts: o DNS continua igual."
    echo "Ou seja, o override só vale para este host."
    rodar "dig +short $NOME A"

    echo "===== 5. Reversão ====="
    rodar "cp -p $BACKUP /etc/hosts"
    rodar "tail -2 /etc/hosts"
    rodar "sha256sum /etc/hosts"
    if [ "$(sha256sum < /etc/hosts)" = "$HASH_ORIGINAL" ]; then
        echo ">>> /etc/hosts IGUAL ao original (mesmo sha256 de antes do override)"
        rm "$BACKUP"
        trap - EXIT
    else
        echo ">>> ATENÇÃO: /etc/hosts diferente do original"
    fi
    echo
    rodar "getent ahostsv4 $NOME"
    rodar "ping -c 1 -W 2 $NOME"
}

executar 2>&1 | tee "$EVID/override_hosts.txt"
