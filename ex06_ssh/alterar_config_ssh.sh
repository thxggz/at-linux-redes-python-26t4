#!/bin/bash
# Ex. 6 - Alteração mínima e reversível na configuração do SSH: PasswordAuthentication no
# Faz backup, altera uma linha, valida, aplica, observa o efeito e executa o rollback planejado.
# Executar como root: sudo bash alterar_config_ssh.sh   (depois do preparar_ssh.sh)

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"

CONFIG="/etc/ssh/sshd_config"
BACKUP="/etc/ssh/sshd_config.bak_ex06"
USUARIO="kikea"
IP=$(ip -4 addr show eth0 | awk '/inet / {print $2}' | cut -d/ -f1)
SSH_WIN="/mnt/c/Windows/System32/OpenSSH/ssh.exe"
KNOWN='-o UserKnownHostsFile=C:\Users\kikea\.ssh\known_hosts_at_redes -o StrictHostKeyChecking=accept-new -o BatchMode=yes'
CHAVE='-i C:\Users\kikea\.ssh\at_redes_ed25519'

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

# Tenta entrar SEM chave: a mensagem de erro mostra os métodos de login que o servidor aceita
testar_metodos() {
    echo "\$ ssh.exe -o PubkeyAuthentication=no $USUARIO@$IP   (executado no Windows)"
    "$SSH_WIN" $KNOWN -o PubkeyAuthentication=no "$USUARIO@$IP" true 2>&1 | tr -d '\r'
    echo
}

# Entra COM a chave: prova que o acesso administrativo continua funcionando
testar_chave() {
    echo "\$ ssh.exe -i at_redes_ed25519 $USUARIO@$IP 'echo login com chave OK: \$(whoami)@\$(hostname)'   (executado no Windows)"
    "$SSH_WIN" $CHAVE $KNOWN "$USUARIO@$IP" 'echo login com chave OK: $(whoami)@$(hostname)' 2>&1 | tr -d '\r'
    echo
}

rollback() {
    cp -p "$BACKUP" "$CONFIG"
    sshd -t && systemctl reload ssh
}

executar() {
    echo "Ex. 6 - Alteração controlada do sshd_config - $(date '+%d/%m/%Y %H:%M:%S')"
    systemctl start ssh

    echo
    echo "===== 1. Antes da alteração ====="
    rodar "grep -n 'PasswordAuthentication' $CONFIG"
    rodar "sshd -T | grep -i '^passwordauthentication'"
    testar_metodos

    echo "===== 2. Backup do arquivo ====="
    rodar "cp -p $CONFIG $BACKUP"
    rodar "ls -l $CONFIG $BACKUP"
    rodar "sha256sum $CONFIG $BACKUP"
    echo "Rollback planejado (executado automaticamente se o script falhar em qualquer ponto):"
    echo "   1) cp -p $BACKUP $CONFIG"
    echo "   2) sshd -t                (valida a sintaxe antes de aplicar)"
    echo "   3) systemctl reload ssh   (reload não derruba as sessões abertas)"
    echo "   4) conferir com diff e sshd -T"
    trap rollback EXIT
    echo
    INICIO=$(date '+%Y-%m-%d %H:%M:%S')

    echo "===== 3. Alteração (uma linha) ====="
    rodar "sed -i 's/^#PasswordAuthentication yes/PasswordAuthentication no/' $CONFIG"
    rodar "diff $BACKUP $CONFIG"
    echo "\$ sshd -t"
    if ! sshd -t; then
        echo ">>> Configuração inválida: abortando (o trap restaura o backup)"
        exit 1
    fi
    echo "configuração válida"
    echo
    rodar "systemctl reload ssh"

    echo "===== 4. Efeito observado ====="
    rodar "sshd -T | grep -i '^passwordauthentication'"
    testar_metodos
    testar_chave
    rodar "journalctl -u ssh --since '$INICIO' --no-pager | grep -E 'Reload|Received SIGHUP'"

    echo "===== 5. Rollback ====="
    rodar "cp -p $BACKUP $CONFIG"
    rodar "sshd -t && echo 'configuração válida'"
    rodar "systemctl reload ssh"
    echo "Comparação com o backup:"
    if diff "$BACKUP" "$CONFIG"; then
        echo ">>> sshd_config IGUAL ao original (diff vazio)"
        rm "$BACKUP"
        trap - EXIT
    else
        echo ">>> ATENÇÃO: sshd_config diferente do backup"
    fi
    echo
    rodar "sshd -T | grep -i '^passwordauthentication'"
    testar_metodos
}

executar 2>&1 | tee "$EVID/alteracao_config_ssh.txt"
