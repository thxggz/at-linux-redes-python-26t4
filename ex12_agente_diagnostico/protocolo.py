# Ex. 12 - Protocolo entre o agente e o cliente: o mesmo framing do Ex. 7
# Cada mensagem = 4 bytes com o tamanho (inteiro sem sinal, big-endian, "!I") + JSON em UTF-8.
# Usado pelo servidor, pelo cliente e pelos testes (só biblioteca padrão, roda no Linux e no Windows).

import json
import socket
import struct
import time


def enviar_mensagem(sock, objeto):
    dados = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
    sock.sendall(struct.pack("!I", len(dados)) + dados)
    return len(dados)


def receber_exato(sock, quantidade, limite=None):
    # recv pode devolver menos bytes do que o pedido; repete até completar ou a conexão fechar.
    # limite = instante (time.monotonic) em que a espera acaba, somando todos os recv;
    # sem ele vale só o timeout do socket, que conta de novo a cada recv.
    dados = b""
    while len(dados) < quantidade:
        if limite is not None:
            restante = limite - time.monotonic()
            if restante <= 0:
                raise socket.timeout("prazo total esgotado")
            sock.settimeout(restante)
        pedaco = sock.recv(quantidade - len(dados))
        if not pedaco:
            break
        dados += pedaco
    return dados


def receber_mensagem(sock, limite, prazo=None):
    # Devolve os bytes da mensagem, ou None se a conexão fechou antes de chegar qualquer coisa.
    # prazo = segundos para a mensagem INTEIRA chegar (um cliente lento não segura a conexão).
    # Erros de protocolo viram ValueError; o timeout (socket.timeout) sobe para quem chamou.
    fim = time.monotonic() + prazo if prazo is not None else None
    cabecalho = receber_exato(sock, 4, fim)
    if not cabecalho:
        return None
    if len(cabecalho) < 4:
        raise ValueError(f"cabeçalho incompleto ({len(cabecalho)} de 4 bytes)")
    tamanho = struct.unpack("!I", cabecalho)[0]
    if tamanho == 0 or tamanho > limite:
        raise ValueError(f"tamanho declarado {tamanho} fora do limite (1 a {limite} bytes)")
    dados = receber_exato(sock, tamanho, fim)
    if len(dados) < tamanho:
        raise ValueError(f"mensagem incompleta ({len(dados)} de {tamanho} bytes)")
    return dados
