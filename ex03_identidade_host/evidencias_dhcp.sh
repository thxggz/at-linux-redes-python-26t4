#!/bin/bash
# Ex. 3 (parte 3) - Evidências de DHCP
# No Linux (WSL) verifica se existe lease/cliente DHCP; no host Windows lê a lease real
# recebida do roteador de casa (ipconfig /all, chamado de dentro do Linux pela integração do WSL).
# Executar como root: sudo bash evidencias_dhcp.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"
IPCONFIG="/mnt/c/Windows/System32/ipconfig.exe"

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

executar() {
    echo "Ex. 3 - Evidências de DHCP - $(date '+%d/%m/%Y %H:%M:%S')"

    echo
    echo "===== 1. Linux (WSL): de onde veio a configuração da eth0? ====="
    echo "Endereço obtido por DHCP aparece como 'dynamic' e com valid_lft em segundos."
    echo "Aqui aparece 'valid_lft forever': o endereço foi configurado de forma fixa."
    rodar "ip addr show dev eth0"
    echo "Nenhum gerenciador de rede (systemd-networkd) controla as interfaces:"
    rodar "networkctl list"
    echo "Locais de lease dos clientes DHCP do Ubuntu (dhclient, NetworkManager, systemd-networkd):"
    rodar "ls -la /var/lib/dhcp /var/lib/NetworkManager /run/systemd/netif/leases"
    rodar "pgrep -l 'dhclient|dhcpcd|udhcpc|NetworkManager' || echo 'nenhum cliente DHCP em execução'"
    rodar "journalctl -b --no-pager | grep -i dhcp || echo 'nenhuma mensagem de DHCP no log desde o boot'"
    echo "Gateway e DNS do Linux foram entregues pelo próprio WSL, não por DHCP:"
    rodar "ip route show default"
    rodar "head -4 /etc/resolv.conf"
    echo "Teste: um DHCPDISCOVER em broadcast na eth0 para ver se existe servidor DHCP na rede do WSL."
    echo "(o script só pergunta e mostra as ofertas; o aviso 'No targets' é normal porque não é uma varredura de hosts)"
    rodar "nmap --script broadcast-dhcp-discover -e eth0 | tee /tmp/dhcp_discover.txt"
    if grep -q "IP Offered" /tmp/dhcp_discover.txt; then
        echo ">>> Um servidor DHCP respondeu com uma oferta (ver acima)"
    else
        echo ">>> Nenhuma oferta DHCP recebida: não existe servidor DHCP na rede virtual do WSL"
    fi
    echo

    echo "===== 2. Host Windows: lease DHCP real recebida do roteador de casa ====="
    echo "Trecho do adaptador Wi-Fi (sem MAC e sem os IPv6 globais do host):"
    echo "\$ ipconfig.exe /all"
    "$IPCONFIG" /all | iconv -f CP850 -t UTF-8 | tr -d '\r' \
        | sed -n '/Adaptador de Rede sem Fio Wi-Fi:/,/^Adaptador/p' | sed '$d' \
        | grep -v -E "Endereço Físico|Endereço IPv6 \.|Temporário|DUID|IAID"
}

executar 2>&1 | tee "$EVID/evidencias_dhcp.txt"
