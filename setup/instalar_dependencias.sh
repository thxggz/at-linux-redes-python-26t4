#!/bin/bash
# Instala as ferramentas usadas no AT e cria o ambiente virtual do Python
# Executar como root, a partir da raiz do projeto: sudo bash setup/instalar_dependencias.sh

apt-get update
# telnet (Ex 4), nmap (Ex 11), dig (dnsutils), netstat (net-tools), servidor SSH (Ex 6)
apt-get install -y inetutils-telnet nmap dnsutils net-tools openssh-server python3-venv

# ambiente virtual com dnspython, scapy, python-nmap e psutil
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# conferência
for programa in telnet nmap dig netstat lsof ss ip curl sshd; do
    printf "%-8s %s\n" "$programa" "$(command -v $programa || echo 'NAO ENCONTRADO')"
done
./venv/bin/python -c "import dns.resolver, scapy.all, nmap, psutil; print('bibliotecas Python: ok')"
