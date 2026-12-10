#!/bin/bash
# Ex. 1 - Executa as etapas do RUNBOOK.md, mostra o comando, a saída real e o resultado (PASSOU/FALHOU)
# Executar como root (para o ss mostrar o processo de cada porta): sudo bash executar_runbook.sh
# A saída completa fica em evidencias/execucao_runbook.txt

PASTA=$(cd "$(dirname "$0")" && pwd)
SAIDA="$PASTA/evidencias/execucao_runbook.txt"

# Valores usados nos testes
DOMINIO="example.org"
IP_EXTERNO="8.8.8.8"                  # DNS do Google, usado só para testar a rota (sem DNS)
IPV6_EXTERNO="2001:4860:4860::8888"   # mesmo servidor, em IPv6
PORTAS_ESPERADAS="22 53"              # SSH e DNS local (systemd-resolved / WSL)

PASSOU=0
FALHOU=0

# Mostra o comando e executa
rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

# Recebe o código do teste (0 = ok) e a explicação do critério
resultado() {
    if [ "$1" -eq 0 ]; then
        echo ">>> [PASSOU] $2"
        PASSOU=$((PASSOU + 1))
    else
        echo ">>> [FALHOU] $2"
        FALHOU=$((FALHOU + 1))
    fi
}

etapa() {
    echo
    echo "=================================================================="
    echo "Etapa $1 - $2"
    echo "=================================================================="
}

runbook() {
    echo "Runbook de conectividade - execução em $(date '+%d/%m/%Y %H:%M:%S')"
    echo "Host: $(hostname) | Kernel: $(uname -r)"

    # Descobre a interface e o gateway pela rota default
    INTERFACE=$(ip route show default | awk '{print $5}')
    GATEWAY=$(ip route show default | awk '{print $3}')
    IP_LOCAL=$(ip -4 addr show dev "$INTERFACE" | awk '/inet / {print $2}' | cut -d/ -f1)
    echo "Interface da rota default: $INTERFACE | IPv4: $IP_LOCAL | Gateway: $GATEWAY"

    etapa 1 "Hostname do host"
    rodar "hostname"
    rodar "hostnamectl"
    rodar "grep -w \$(hostname) /etc/hosts"
    rodar "getent ahostsv4 \$(hostname)"
    [ -n "$(hostname)" ] && getent ahostsv4 "$(hostname)" > /dev/null
    resultado $? "hostname definido e resolvido localmente para um IPv4"

    etapa 2 "Interface de rede e endereço IPv4"
    rodar "ip -br link"
    rodar "ip -4 addr show"
    ip link show "$INTERFACE" | grep -q "state UP" && ip -4 addr show dev "$INTERFACE" | grep -q "inet "
    resultado $? "$INTERFACE está UP e possui endereço IPv4"

    etapa 3 "Pilha TCP/IP local (ping no loopback e no próprio IP)"
    rodar "ping -c 2 -W 1 127.0.0.1"
    rodar "ping -c 2 -W 1 $IP_LOCAL"
    ping -c 2 -W 1 127.0.0.1 > /dev/null && ping -c 2 -W 1 "$IP_LOCAL" > /dev/null
    resultado $? "o host responde no loopback e no próprio IPv4 (0% de perda)"

    etapa 4 "IPv6 local (loopback ::1 e link-local fe80::)"
    rodar "ip -6 addr show"
    rodar "ping -6 -c 2 -W 1 ::1"
    ip -6 addr show dev lo | grep -q "::1/128" && ip -6 addr show dev "$INTERFACE" | grep -q "scope link" && ping -6 -c 2 -W 1 ::1 > /dev/null
    resultado $? "IPv6 habilitado: ::1 responde e $INTERFACE tem endereço link-local"

    etapa 5 "IPv6 global (endereço global, rota default IPv6 e saída para a internet)"
    rodar "ip -6 addr show scope global"
    rodar "ip -6 route show default"
    rodar "ping -6 -c 2 -W 2 $IPV6_EXTERNO"
    ip -6 addr show scope global | grep -q "inet6" && ip -6 route show default | grep -q "default" && ping -6 -c 2 -W 2 "$IPV6_EXTERNO" > /dev/null 2>&1
    resultado $? "existe IPv6 global, rota default IPv6 e o ping IPv6 externo responde"

    etapa 6 "Rota default"
    rodar "ip route"
    rodar "ip route show default"
    [ "$(ip route show default | wc -l)" -eq 1 ]
    resultado $? "existe exatamente uma rota default (via $GATEWAY dev $INTERFACE)"

    etapa 7 "Gateway alcançável"
    rodar "ping -c 2 -W 1 $GATEWAY"
    rodar "ip neigh show $GATEWAY"
    ping -c 2 -W 1 "$GATEWAY" > /dev/null || ip neigh show "$GATEWAY" | grep -q "lladdr"
    resultado $? "o gateway responde ao ping ou tem o MAC resolvido na tabela ARP (ip neigh)"

    etapa 8 "Saída para fora da rede usando só IP (sem DNS)"
    rodar "ping -c 2 -W 2 $IP_EXTERNO"
    ping -c 2 -W 2 "$IP_EXTERNO" > /dev/null
    resultado $? "$IP_EXTERNO responde: a rota default leva o tráfego para fora"

    etapa 9 "Configuração de DNS"
    # a linha search traz o domínio da VPN instalada no Windows; ele é ocultado na evidência
    rodar "sed -E 's/^search .*\\.ts\\.net/search [domínio da VPN do Windows ocultado]/' /etc/resolv.conf"
    rodar "resolvectl dns"
    grep -q "^nameserver" /etc/resolv.conf
    resultado $? "existe pelo menos um servidor DNS configurado"

    etapa 10 "Resolução DNS"
    rodar "dig +short $DOMINIO A"
    rodar "dig +short $DOMINIO AAAA"
    rodar "getent ahosts $DOMINIO"
    [ -n "$(dig +short $DOMINIO A)" ]
    resultado $? "o DNS devolve pelo menos um registro A para $DOMINIO"

    etapa 11 "Acesso por nome (DNS + rota + TCP juntos)"
    rodar "curl -s -o /dev/null --max-time 5 -w 'status HTTP: %{http_code} | IP remoto: %{remote_ip}\n' http://$DOMINIO/"
    CODIGO=$(curl -s -o /dev/null --max-time 5 -w "%{http_code}" "http://$DOMINIO/")
    [ "$CODIGO" -ge 200 ] && [ "$CODIGO" -lt 400 ]
    resultado $? "conexão TCP na porta 80 de $DOMINIO devolveu HTTP $CODIGO"

    etapa 12 "Portas TCP em escuta"
    rodar "ss -tlnp"
    PORTAS=$(ss -tlnH | awk '{print $4}' | sed 's/.*://' | sort -n -u | tr '\n' ' ')
    echo "Portas em escuta: $PORTAS"
    echo "Portas esperadas: $PORTAS_ESPERADAS"
    INESPERADAS=""
    for PORTA in $PORTAS; do
        echo " $PORTAS_ESPERADAS " | grep -q " $PORTA " || INESPERADAS="$INESPERADAS $PORTA"
    done
    echo "Portas inesperadas:${INESPERADAS:- nenhuma}"
    [ -z "$INESPERADAS" ]
    resultado $? "todas as portas em escuta são serviços esperados ($PORTAS_ESPERADAS)"

    echo
    echo "=================================================================="
    echo "RESUMO: $PASSOU etapas PASSARAM e $FALHOU FALHARAM"
    echo "=================================================================="
}

runbook 2>&1 | tee "$SAIDA"
