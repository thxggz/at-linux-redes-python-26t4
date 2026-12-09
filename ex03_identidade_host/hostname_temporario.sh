#!/bin/bash
# Ex. 3 (parte 1) - Hostname temporário
# Troca o hostname só no kernel (sem gravar no /etc/hostname), registra antes/depois e volta ao original.
# Executar como root: sudo bash hostname_temporario.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"

NOVO_NOME="at-redes-lab"
ORIGINAL=$(hostname)

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

executar() {
    echo "Ex. 3 - Hostname temporário - $(date '+%d/%m/%Y %H:%M:%S')"

    echo
    echo "===== 1. Antes da alteração ====="
    rodar "hostname"
    rodar "hostnamectl status"
    rodar "cat /etc/hostname"

    # Rollback garantido: se o script parar no meio, o nome original volta
    trap 'hostname "$ORIGINAL"' EXIT

    echo "===== 2. Alteração temporária ====="
    # O comando hostname muda o nome só na memória do kernel: some no próximo boot
    rodar "hostname $NOVO_NOME"

    echo "===== 3. Depois da alteração ====="
    rodar "hostname"
    rodar "uname -n"
    rodar "hostnamectl status | head -3"
    echo "O /etc/hostname (nome permanente) não mudou, então a alteração é temporária:"
    rodar "cat /etc/hostname"
    echo "Efeito colateral: o nome novo não existe no /etc/hosts nem no DNS"
    rodar "getent ahostsv4 $NOVO_NOME || echo 'nome $NOVO_NOME NÃO resolvido'"

    echo "===== 4. Volta ao nome original ====="
    rodar "hostname $ORIGINAL"
    rodar "hostname"
    rodar "hostnamectl status | head -3"
    if [ "$(hostname)" = "$ORIGINAL" ]; then
        echo ">>> hostname voltou ao original ($ORIGINAL)"
    else
        echo ">>> ATENÇÃO: hostname diferente do original"
    fi
}

executar 2>&1 | tee "$EVID/hostname_temporario.txt"
