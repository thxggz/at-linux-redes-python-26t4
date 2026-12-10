# Ex. 8 - Servidor UDP com confirmação explícita (ACK)
# Mensagem recebida: "id:tentativa:texto"   ->   resposta: "ACK:id"
# A tentativa 1 é o envio original; 2 em diante são retransmissões do cliente.
#
# O UDP não garante entrega, então quem garante é a aplicação: o servidor confirma cada ID
# e o cliente retransmite se o ACK não chegar. Para ter um cenário de perda controlado no
# loopback (onde o UDP quase nunca perde pacotes), o servidor pode simular perdas:
#   --perder 3       ignora a PRIMEIRA chegada da mensagem 3 (perda na ida)
#   --perder-ack 4   processa a mensagem 4 mas não envia o primeiro ACK (perda na volta)
# Uso: python3 servidor_udp.py [--perder 3] [--perder-ack 4]

import socket
import argparse
from datetime import datetime

HOST = "127.0.0.1"
PORTA = 5000


def log(texto):
    hora = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{hora}] {texto}", flush=True)


parser = argparse.ArgumentParser()
parser.add_argument("--perder", default="", help="IDs cuja primeira chegada será ignorada (ex.: 3,5)")
parser.add_argument("--perder-ack", default="", help="IDs cujo primeiro ACK não será enviado (ex.: 4)")
args = parser.parse_args()
perder = args.perder.split(",") if args.perder else []
perder_ack = args.perder_ack.split(",") if args.perder_ack else []

# Os conjuntos guardam (endereço do cliente, ID): o mesmo ID de outro cliente é outra mensagem
recebidos = set()          # mensagens já processadas (para reconhecer duplicatas)
msgs_perdidas = set()      # perdas simuladas na ida que já aconteceram (cada uma só uma vez)
acks_perdidos = set()      # perdas simuladas na volta que já aconteceram

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind((HOST, PORTA))
    log(f"Servidor UDP aguardando em {HOST}:{PORTA} (perder={perder} perder_ack={perder_ack})")
    while True:
        dados, addr = sock.recvfrom(1024)
        msg = dados.decode("utf-8", errors="replace")

        # Validação do formato "id:tentativa:texto"
        partes = msg.split(":", 2)
        if len(partes) != 3 or not partes[0].isdecimal() or not partes[1].isdecimal():
            log(f"Datagrama inválido de {addr}: {msg!r} (formato esperado id:tentativa:texto), descartado")
            continue
        msg_id, tentativa, texto = partes
        chave = (addr, msg_id)
        if tentativa == "1":
            envio = "envio original"
        else:
            envio = f"RETRANSMISSÃO, tentativa {tentativa}"
        origem = f"{addr[0]}:{addr[1]}"

        # Perda simulada na ida: finge que o datagrama não chegou
        if msg_id in perder and chave not in msgs_perdidas:
            msgs_perdidas.add(chave)
            log(f"ID {msg_id} ({envio}) recebido de {origem} -> DESCARTADO (perda simulada na ida, sem ACK)")
            continue

        if chave in recebidos:
            log(f"ID {msg_id} ({envio}) recebido de {origem} -> DUPLICADO (já processado), só reenvio o ACK")
        else:
            recebidos.add(chave)
            log(f"ID {msg_id} ({envio}) recebido de {origem}: {texto!r}")

        # Perda simulada na volta: processa mas o ACK "se perde"
        if msg_id in perder_ack and chave not in acks_perdidos:
            acks_perdidos.add(chave)
            log(f"ACK:{msg_id} NÃO enviado (perda simulada do ACK na volta)")
            continue

        sock.sendto(f"ACK:{msg_id}".encode("utf-8"), addr)
        log(f"ACK:{msg_id} enviado para {origem}")
