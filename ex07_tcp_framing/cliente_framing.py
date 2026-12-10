# Ex. 7 - Cliente TCP com framing por prefixo de tamanho
# Executa três cenários, cada um numa conexão:
#   normal : três mensagens corretas na mesma conexão
#   maior  : declara 5 bytes a MAIS do que envia (o servidor espera, dá timeout e responde erro)
#   menor  : declara 10 bytes a MENOS do que envia (o resto vira um cabeçalho falso e o fluxo se perde)
# Uso: python3 cliente_framing.py [normal|maior|menor]   (sem argumento roda os três)

import socket
import sys
import json
from struct import pack, unpack

HOST = "127.0.0.1"
PORTA = 9000


def receber_exato(sock, quantidade):
    dados = b""
    while len(dados) < quantidade:
        pedaco = sock.recv(quantidade - len(dados))
        if not pedaco:
            break
        dados += pedaco
    return dados


def receber_resposta(sock):
    # A resposta também vem com framing: 4 bytes de tamanho + JSON
    cabecalho = receber_exato(sock, 4)
    if len(cabecalho) < 4:
        return None
    tamanho = unpack("!I", cabecalho)[0]
    try:
        return json.loads(receber_exato(sock, tamanho).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"status": "erro", "codigo": "RESPOSTA_FORA_DO_PROTOCOLO"}


def enviar(sock, texto, ajuste=0):
    # ajuste != 0 gera de propósito um tamanho declarado diferente do real
    dados = texto.encode("utf-8")
    declarado = len(dados) + ajuste
    sock.sendall(pack("!I", declarado) + dados)
    print(f"  enviado: declarado={declarado} real={len(dados)} texto={texto!r}")


def cenario(nome, mensagens):
    print(f"\n=== Cenário {nome} ===")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(10)
        sock.connect((HOST, PORTA))
        print(f"  conectado de {sock.getsockname()[0]}:{sock.getsockname()[1]} para {HOST}:{PORTA}")
        for texto, ajuste in mensagens:
            enviar(sock, texto, ajuste)
            resposta = receber_resposta(sock)
            print(f"  resposta: {resposta}")
        # Avisa o servidor que não há mais mensagens (fecha só o envio; ainda dá para receber)
        sock.shutdown(socket.SHUT_WR)
        # No cenário "menor" o servidor ainda manda mais uma resposta (o erro do cabeçalho falso)
        while True:
            resposta = receber_resposta(sock)
            if resposta is None:
                break
            print(f"  resposta extra: {resposta}")
    print("  conexão encerrada")


CENARIOS = {
    "normal": [("Primeira mensagem", 0),
               ("Segunda mensagem, com acentuação", 0),
               ("Terceira e última", 0)],
    "maior": [("Mensagem correta antes do erro", 0),
              ("Ola servidor com framing!", 5)],
    "menor": [("Mensagem correta antes do erro", 0),
              ("Esta mensagem declara menos bytes do que envia", -10)],
}

escolhidos = sys.argv[1:] if len(sys.argv) > 1 else ["normal", "maior", "menor"]
for nome in escolhidos:
    try:
        cenario(nome, CENARIOS[nome])
    except ConnectionRefusedError:
        print(f"  erro: nada escutando em {HOST}:{PORTA} (o servidor está rodando?)")
        sys.exit(1)
    except socket.timeout:
        print("  erro: o servidor não respondeu em 10 s")
    except KeyError:
        print(f"cenário desconhecido: {nome} (use normal, maior ou menor)")
        sys.exit(1)
