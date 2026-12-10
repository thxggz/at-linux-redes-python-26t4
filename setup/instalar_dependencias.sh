#!/bin/bash
# Instala as ferramentas usadas no AT e cria o ambiente virtual do Python
# Executar como root: sudo bash setup/instalar_dependencias.sh

set -e
cd "$(dirname "$0")/.."    # raiz do projeto, de onde quer que o script seja chamado

apt-get update
# telnet (Ex 4), nmap (Ex 11), dig (dnsutils), netstat (net-tools), lsof, curl, servidor SSH (Ex 6)
apt-get install -y inetutils-telnet nmap dnsutils net-tools lsof curl openssh-server python3-venv

# ambiente virtual com dnspython, scapy, python-nmap e psutil
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# conferência
set +e
for programa in telnet nmap dig netstat lsof ss ip curl sshd; do
    printf "%-8s %s\n" "$programa" "$(command -v $programa || echo 'NAO ENCONTRADO')"
done
./venv/bin/python -c "import dns.resolver, scapy.all, nmap, psutil; print('bibliotecas Python: ok')"
