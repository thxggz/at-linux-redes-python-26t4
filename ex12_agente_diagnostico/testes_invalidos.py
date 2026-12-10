# Ex. 12 - Testes de entradas inválidas no nível do protocolo (o que o cliente normal nunca enviaria)
# Cada teste abre uma conexão nova, manda algo errado e mostra a resposta de erro do agente.
# Uso: python3 testes_invalidos.py [ip] [porta]

import json
import socket
import struct
import sys
import time

from protocolo import receber_mensagem

AGENTE = (sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1", int(sys.argv[2]) if len(sys.argv) > 2 else 9500)


def frame(dados):
    return struct.pack("!I", len(dados)) + dados


TESTES = [
    ("corpo não é JSON", frame(b"isto nao e json")),
    ("JSON que não é objeto", frame(b"[1, 2, 3]")),
    ("campo extra não permitido", frame(json.dumps({"comando": "diagnostico", "executar": "rm -rf /"}).encode())),
    ("domínio com espaço e barra", frame(json.dumps({"comando": "diagnostico", "dominio": "example.org /etc"}).encode())),
    ("portas fora de ordem", frame(json.dumps({"comando": "diagnostico", "portas": "1024-20"}).encode())),
    ("portas com dígito Unicode (²)", frame(json.dumps({"comando": "diagnostico", "portas": "1-²"}).encode())),
    ("tamanho declarado acima do limite (100000 bytes)", struct.pack("!I", 100000) + b"{}"),
    ("cabeçalho incompleto (2 bytes) e silêncio", b"\x00\x00"),
    ("declara 50 bytes, envia 10 e espera", struct.pack("!I", 50) + b'{"comando"'),
]

def mostrar_resposta(sock, inicio):
    try:
        resposta = receber_mensagem(sock, 1024 * 1024)
    except socket.timeout:
        print("    sem resposta (timeout do teste)")
        return
    if resposta is None:
        print(f"    o agente fechou a conexão sem responder ({time.time() - inicio:.1f} s)")
    else:
        print(f"    resposta em {time.time() - inicio:.1f} s: {json.loads(resposta)}")


for descricao, envio in TESTES:
    print(f"--- {descricao}")
    print(f"    enviado: {envio!r}")
    inicio = time.time()
    with socket.create_connection(AGENTE, timeout=5) as sock:
        sock.settimeout(15)
        sock.sendall(envio)
        mostrar_resposta(sock, inicio)

# Cliente lento: cada byte chega antes de 5 s, mas a requisição inteira não.
# O prazo de 5 s vale para a requisição toda, então o agente responde TIMEOUT aos 5 s.
print("--- cliente lento: declara 50 bytes e envia 1 byte a cada 2 s")
inicio = time.time()
with socket.create_connection(AGENTE, timeout=5) as sock:
    sock.settimeout(15)
    sock.sendall(struct.pack("!I", 50))
    for posicao, byte in enumerate(b"{\"c"):
        if posicao > 0:
            time.sleep(2)
        sock.sendall(bytes([byte]))
        print(f"    enviado 1 byte em {time.time() - inicio:.1f} s")
    mostrar_resposta(sock, inicio)

print("--- conecta e fecha sem enviar nada")
with socket.create_connection(AGENTE, timeout=5) as sock:
    pass
print("    conexão fechada pelo cliente (o agente deve só registrar e seguir)")
