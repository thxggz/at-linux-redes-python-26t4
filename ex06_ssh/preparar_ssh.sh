#!/bin/bash
# Ex. 6 - Preparação: sobe o servidor SSH e autoriza uma chave criada no Windows para o usuário do Linux
# Executar como root: sudo bash preparar_ssh.sh
# (o openssh-server já foi instalado pelo setup/instalar_dependencias.sh)

USUARIO="kikea"
# Chave dedicada ao AT, criada no Windows (não mexe nas chaves que já existem lá)
CHAVE_WIN='C:\Users\kikea\.ssh\at_redes_ed25519'
CHAVE_PUB="/mnt/c/Users/kikea/.ssh/at_redes_ed25519.pub"
SSH_KEYGEN_WIN="/mnt/c/Windows/System32/OpenSSH/ssh-keygen.exe"

echo "Ex. 6 - Preparação do SSH - $(date '+%d/%m/%Y %H:%M:%S')"
echo

# 1. Sobe o servidor SSH (mesmo comando da aula)
echo "\$ systemctl start ssh && systemctl is-active ssh"
systemctl start ssh
systemctl is-active ssh

# 2. Cria o par de chaves no Windows, se ainda não existir
if [ ! -f "$CHAVE_PUB" ]; then
    "$SSH_KEYGEN_WIN" -q -t ed25519 -N "" -C "at-redes-ex06" -f "$CHAVE_WIN"
fi
echo "Chave pública do Windows: $(tr -d '\r' < "$CHAVE_PUB")"

# 3. Autoriza a chave para o usuário do Linux (permissões que o sshd exige: 700 na pasta e 600 no arquivo)
PASTA_SSH="/home/$USUARIO/.ssh"
install -d -m 700 -o "$USUARIO" -g "$USUARIO" "$PASTA_SSH"
touch "$PASTA_SSH/authorized_keys"
if ! grep -qF "$(tr -d '\r' < "$CHAVE_PUB")" "$PASTA_SSH/authorized_keys"; then
    tr -d '\r' < "$CHAVE_PUB" >> "$PASTA_SSH/authorized_keys"
fi
chown "$USUARIO:$USUARIO" "$PASTA_SSH/authorized_keys"
chmod 600 "$PASTA_SSH/authorized_keys"
ls -la "$PASTA_SSH"
