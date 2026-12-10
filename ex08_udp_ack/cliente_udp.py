# Ex. 8 - Cliente UDP com identificação de mensagens, ACK explícito,
# timeout configurável e retransmissão limitada
# Uso: python3 cliente_udp.py [--mensagens 5] [--timeout 1.0] [--tentativas 3]

import socket
import argparse
import time
from datetime import datetime

SERVIDOR = ("127.0.0.1", 5000)


def log(texto):
    hora = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{hora}] {texto}", flush=True)


def enviar_com_confirmacao(sock, msg_id, texto, timeout, tentativas):
    for tentativa in range(1, tentativas + 1):
        # O datagrama leva o número da tentativa, assim o servidor também sabe que é retransmissão
        pacote = f"{msg_id}:{tentativa}:{texto}".encode("utf-8")
        if tentativa == 1:
            log(f"ID {msg_id}: ENVIO ORIGINAL {pacote.decode()!r}")
        else:
            log(f"ID {msg_id}: RETRANSMISSÃO {tentativa - 1} (tentativa {tentativa} de {tentativas}) {pacote.decode()!r}")
        sock.sendto(pacote, SERVIDOR)
        # O timeout vale para a tentativa inteira: respostas ignoradas não reiniciam a espera
        limite = time.monotonic() + timeout
        try:
            # Espera o ACK deste ID; um ACK atrasado de outra mensagem é ignorado
            while True:
                restante = limite - time.monotonic()
                if restante <= 0:
                    raise socket.timeout
                sock.settimeout(restante)
                resposta, origem = sock.recvfrom(1024)
                if origem != SERVIDOR:
                    log(f"ID {msg_id}: datagrama de {origem} ignorado (não veio do servidor)")
                    continue
                resposta = resposta.decode("utf-8", errors="replace")
                if resposta == f"ACK:{msg_id}":
                    log(f"ID {msg_id}: CONFIRMAÇÃO RECEBIDA ({resposta}) na tentativa {tentativa}")
                    return tentativa
                log(f"ID {msg_id}: resposta ignorada {resposta!r} (não é o ACK deste ID)")
        except socket.timeout:
            log(f"ID {msg_id}: TIMEOUT ({timeout} s sem ACK)")
    log(f"ID {msg_id}: DESISTIU após {tentativas} tentativas sem confirmação")
    return 0


parser = argparse.ArgumentParser()
parser.add_argument("--mensagens", type=int, default=5, help="quantas mensagens enviar")
parser.add_argument("--timeout", type=float, default=1.0, help="segundos esperando o ACK")
parser.add_argument("--tentativas", type=int, default=3, help="máximo de envios por mensagem")
args = parser.parse_args()

log(f"Cliente UDP -> {SERVIDOR[0]}:{SERVIDOR[1]} | mensagens={args.mensagens} "
    f"timeout={args.timeout}s tentativas={args.tentativas}")
confirmadas = 0
retransmissoes = 0
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    for msg_id in range(1, args.mensagens + 1):
        tentativa = enviar_com_confirmacao(sock, msg_id, f"Mensagem {msg_id}", args.timeout, args.tentativas)
        if tentativa > 0:
            confirmadas += 1
            retransmissoes += tentativa - 1
        else:
            retransmissoes += args.tentativas - 1

log(f"Resumo: {args.mensagens} mensagens, {confirmadas} confirmadas, "
    f"{args.mensagens - confirmadas} sem confirmação, {retransmissoes} retransmissões")
