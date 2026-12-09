#!/bin/bash
# Ex. 6 - Executa a preparação, a validação e a alteração controlada, gravando as evidências
# Executar como root: sudo bash rodar_ex06.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
cd "$PASTA"

bash preparar_ssh.sh 2>&1 | tee evidencias/preparacao_ssh.txt
bash validar_ssh.sh
bash alterar_config_ssh.sh
