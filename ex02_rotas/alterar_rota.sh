#!/bin/bash
# Ex. 2 - Alteração controlada de rotas
# Registra a tabela de rotas, adiciona uma rota manual de escopo restrito,
# comprova o efeito e remove a rota, provando o retorno ao estado original.
# Executar como root: sudo bash alterar_rota.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
EVID="$PASTA/evidencias"

if [ "$(id -u)" -ne 0 ]; then
    echo "Execute como root: sudo bash $0"
    exit 1
fi

# Rota de teste: um único endereço (/32) da faixa 203.0.113.0/24 (TEST-NET-3, RFC 5737),
# reservada para documentação e que não é usada por nenhum serviço real.
DESTINO="203.0.113.10"
VIZINHO="203.0.113.11"     # endereço da mesma faixa que NÃO pode ser afetado
ROTA="$DESTINO/32"

INTERFACE=$(ip route show default | awk '{print $5}')
GATEWAY=$(ip route show default | awk '{print $3}')

rodar() {
    echo "\$ $1"
    eval "$1"
    echo
}

executar() {
    echo "Ex. 2 - Alteração controlada de rotas - $(date '+%d/%m/%Y %H:%M:%S')"

    echo
    echo "===== 1. Estado atual da tabela de rotas ====="
    rodar "ip route"
    ip route > "$EVID/rotas_antes.txt"
    echo "Rota default .........: $(ip route show default)"
    echo "Interface utilizada ..: $INTERFACE (gateway $GATEWAY)"
    echo "Rotas específicas na tabela main (tudo que não é default):"
    ip route | grep -v "^default" | sed 's/^/   /'
    echo
    echo "Tabela local (rotas que o kernel cria para os próprios endereços do host):"
    ip route show table local | sed 's/^/   /'
    echo
    echo "Como o kernel decide hoje o caminho para o destino de teste e para o vizinho:"
    rodar "ip route get $DESTINO"
    rodar "ip route get $VIZINHO"

    echo "===== 2. Pré-condição e rollback planejado ====="
    if [ -n "$(ip route show $ROTA)" ]; then
        echo "A rota $ROTA já existe. Abortando para não mexer em configuração que não é minha."
        exit 1
    fi
    echo "A rota $ROTA não existe: posso adicionar."
    # Rollback automático: se o script for interrompido em qualquer ponto, a rota é removida
    trap 'ip route del $ROTA dev $INTERFACE 2>/dev/null' EXIT
    echo "Rollback armado (trap EXIT): ip route del $ROTA dev $INTERFACE"
    echo

    echo "===== 3. Alteração: rota manual de escopo restrito ====="
    rodar "ip route add $ROTA dev $INTERFACE scope link"
    if [ -z "$(ip route show $ROTA)" ]; then
        echo ">>> A rota não foi adicionada. Abortando."
        exit 1
    fi
    rodar "ip route"
    ip route > "$EVID/rotas_com_rota_manual.txt"
    echo "Diferença na tabela (antes x depois da alteração):"
    diff "$EVID/rotas_antes.txt" "$EVID/rotas_com_rota_manual.txt"
    echo
    echo "Efeito na decisão do kernel:"
    rodar "ip route get $DESTINO"
    rodar "ip route get $VIZINHO"
    echo "Prova de que o kernel usou a rota nova: com a rota on-link, ele tenta achar o MAC"
    echo "do destino direto na eth0 (ARP) em vez de mandar para o gateway."
    rodar "ping -c 1 -W 1 $DESTINO"
    rodar "ip neigh show $DESTINO"

    echo "===== 4. Rollback ====="
    rodar "ip route del $ROTA dev $INTERFACE"
    ip neigh del "$DESTINO" dev "$INTERFACE" 2>/dev/null   # limpa a entrada ARP criada pelo teste
    rodar "ip route"
    ip route > "$EVID/rotas_depois.txt"
    rodar "ip route get $DESTINO"
    rodar "ip route get $VIZINHO"
    echo "Comparação do estado original com o estado final:"
    if diff "$EVID/rotas_antes.txt" "$EVID/rotas_depois.txt"; then
        echo ">>> Tabela de rotas IGUAL ao estado original (diff vazio)"
    else
        echo ">>> ATENÇÃO: a tabela ficou diferente do original"
    fi
}

executar 2>&1 | tee "$EVID/alteracao_rota.txt"
