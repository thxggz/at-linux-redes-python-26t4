#!/bin/bash
# Ex. 8 - Três cenários de UDP com ACK, com o log do cliente e do servidor em evidencias/
# Uso: bash rodar_ex08.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
cd "$PASTA"

echo "===== Cenário A: perda simulada da mensagem 3 (ida) e do ACK da mensagem 4 (volta) ====="
python3 -u servidor_udp.py --perder 3 --perder-ack 4 > evidencias/a_servidor.txt 2>&1 &
SERVIDOR=$!
sleep 1
python3 -u cliente_udp.py --mensagens 5 --timeout 1.0 --tentativas 3 | tee evidencias/a_cliente.txt
sleep 0.5
kill $SERVIDOR
echo "--- log do servidor ---"
cat evidencias/a_servidor.txt

echo
echo "===== Cenário B: servidor fora do ar no início e ligado durante as retransmissões (como na aula) ====="
python3 -u cliente_udp.py --mensagens 2 --timeout 1.0 --tentativas 5 > evidencias/b_cliente.txt 2>&1 &
CLIENTE=$!
sleep 2.5
python3 -u servidor_udp.py > evidencias/b_servidor.txt 2>&1 &
SERVIDOR=$!
wait $CLIENTE
sleep 0.5
kill $SERVIDOR
cat evidencias/b_cliente.txt
echo "--- log do servidor ---"
cat evidencias/b_servidor.txt

echo
echo "===== Cenário C: servidor desligado o tempo todo (retransmissão limitada) ====="
{
    echo "\$ ss -ulnp '( sport = :5000 )'   (nada escutando na porta 5000)"
    ss -ulnp '( sport = :5000 )'
    echo
    python3 -u cliente_udp.py --mensagens 1 --timeout 0.5 --tentativas 3
} 2>&1 | tee evidencias/c_cliente.txt
