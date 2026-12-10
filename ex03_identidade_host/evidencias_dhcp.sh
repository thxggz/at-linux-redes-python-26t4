#!/bin/bash
# Ex. 3 (parte 3) - Evidências de DHCP
# No Linux (WSL) verifica se existe lease/cliente DHCP; no host Windows lê a lease real
# recebida do roteador de casa (ipconfig /all, chamado de dentro do Linux pela integração do WSL).
# Executar como root: sudo bash evidencias_dhcp.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"
IPCONFIG="/mnt/c/Windows/System32/ipconfig.exe"
POWERSHELL="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

executar() {
    echo "Ex. 3 - Evidências de DHCP - $(date '+%d/%m/%Y %H:%M:%S')"

    echo
    echo "===== 1. Linux (WSL): de onde veio a configuração da eth0? ====="
    echo "Com systemd-networkd ou NetworkManager, um endereço obtido por DHCP aparece como 'dynamic'"
    echo "e com valid_lft em segundos. Aqui aparece 'valid_lft forever': o endereço foi configurado de forma fixa."
    rodar "ip addr show dev eth0"
    echo "Nenhum gerenciador de rede (systemd-networkd) controla as interfaces:"
    rodar "networkctl list"
    echo "Locais de lease dos clientes DHCP do Ubuntu (dhclient, NetworkManager, systemd-networkd):"
    rodar "ls -la /var/lib/dhcp /var/lib/dhcpcd /var/lib/NetworkManager /run/systemd/netif/leases"
    rodar "pgrep -l 'dhclient|dhcpcd|udhcpc|NetworkManager' || echo 'nenhum cliente DHCP em execução'"
    rodar "journalctl -b --no-pager | grep -i dhcp || echo 'nenhuma mensagem de DHCP no log desde o boot'"
    echo "Gateway e DNS do Linux foram entregues pelo próprio WSL, não por DHCP"
    echo "(uma rota default aprendida por DHCP apareceria com 'proto dhcp'; aqui ela é 'proto kernel'):"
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
    echo "Trecho do adaptador Wi-Fi (MAC, DUID e IPv6 temporários removidos; IPv6 global ocultado)."
    echo "O primeiro par 'Concessão' vem logo depois do IPv6 global: é a lease DHCPv6 desse endereço."
    echo "O segundo par vem depois do IPv4: é a lease DHCP do IPv4."
    echo "\$ ipconfig.exe /all"
    "$IPCONFIG" /all | iconv -f CP850 -t UTF-8 | tr -d '\r' \
        | sed -n '/Adaptador de Rede sem Fio Wi-Fi:/,/^Adaptador/p' | sed '$d' \
        | grep -v -E "Endereço Físico|Temporário|DUID|IAID" \
        | sed -E 's/^(   Endereço IPv6 \.[ .]*: ).*$/\1[IPv6 global ocultado]/' \
        | sed -E 's/fe80::[0-9a-f:]+%[0-9]+$/fe80::[link-local do roteador ocultado]/'
    echo
    echo "Duração da lease IPv4 e tempos de renovação, guardados pelo cliente DHCP do Windows no registro"
    echo "(Lease em segundos; os horários são Unix time, convertidos com date; só a lease ainda válida):"
    echo "\$ powershell.exe Get-ItemProperty HKLM:\\SYSTEM\\CurrentControlSet\\Services\\Tcpip\\Parameters\\Interfaces\\* (interface com DhcpIPAddress)"
    "$POWERSHELL" -NoProfile -Command "Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces' | ForEach-Object { Get-ItemProperty \$_.PSPath } | Where-Object { \$_.DhcpIPAddress -and \$_.DhcpIPAddress -ne '0.0.0.0' -and \$_.Lease } | ForEach-Object { \$_.DhcpIPAddress + ' ' + \$_.DhcpServer + ' ' + \$_.Lease + ' ' + \$_.LeaseObtainedTime + ' ' + \$_.T1 + ' ' + \$_.T2 + ' ' + \$_.LeaseTerminatesTime }" \
        | tr -d '\r' | while read ip servidor lease obtida t1 t2 expira; do
            [ "$expira" -lt "$(date +%s)" ] && continue   # ignora leases antigas de outras redes, já vencidas
            echo "   Endereço ........................: $ip (servidor DHCP $servidor)"
            echo "   Lease ...........................: $lease s ($((lease / 60)) min)"
            echo "   Obtida/renovada pela última vez .: $(date -d @$obtida '+%d/%m/%Y %H:%M:%S')"
            echo "   T1 (renovação, 50% da lease) ....: $(date -d @$t1 '+%d/%m/%Y %H:%M:%S')"
            echo "   T2 (rebind, 87,5% da lease) .....: $(date -d @$t2 '+%d/%m/%Y %H:%M:%S')"
            echo "   Expira ..........................: $(date -d @$expira '+%d/%m/%Y %H:%M:%S')"
        done
}

executar 2>&1 | tee "$EVID/evidencias_dhcp.txt"
