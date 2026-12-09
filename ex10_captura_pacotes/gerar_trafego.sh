#!/bin/bash
# Ex. 10 - Gera tráfego conhecido na eth0 enquanto a captura roda, para a análise ter o que encontrar:
# navegação normal, padrões repetitivos e uma anomalia (varredura no host Windows, que é a minha máquina).

GATEWAY=$(ip route show default | awk '{print $3}')

echo "== 1. Navegação normal: HTTPS para 3 sites =="
for site in https://example.org/ https://www.wikipedia.org/ https://www.google.com/; do
    curl -s -o /dev/null -w "$site -> HTTP %{http_code} via %{remote_ip}:%{remote_port}\n" "$site"
done

echo "== 2. Padrão repetitivo: mesma consulta DNS 4 vezes direto no 1.1.1.1 =="
# (o resolvedor padrão do WSL fica no lo, então a consulta é feita direto no 1.1.1.1 para passar pela eth0)
for i in 1 2 3 4; do
    echo "consulta $i: $(dig @1.1.1.1 +short example.org A | tr '\n' ' ')"
    sleep 1
done

echo "== 3. Padrão repetitivo: 5 conexões seguidas ao mesmo serviço (como um monitor de disponibilidade) =="
for i in 1 2 3 4 5; do
    curl -s -o /dev/null -w "conexão $i -> HTTP %{http_code} via %{remote_ip}:%{remote_port}\n" http://1.1.1.1/
    sleep 1
done

echo "== 4. Anomalia: tentativa de conexão em 20 portas do gateway $GATEWAY (varredura) =="
for porta in 21 22 23 25 53 80 110 135 139 143 443 445 993 995 1433 3306 3389 5432 5900 8080; do
    if timeout 0.3 bash -c "echo > /dev/tcp/$GATEWAY/$porta" 2>/dev/null; then
        echo "porta $porta: aberta"
    else
        echo "porta $porta: fechada ou sem resposta"
    fi
done
