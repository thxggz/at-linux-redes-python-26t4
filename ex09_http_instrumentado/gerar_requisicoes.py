# Ex. 9 - Cliente de teste: envia requisições válidas e inválidas ao servidor HTTP
# e guarda a resposta recebida de cada uma (para conferir com o log e com a captura).
# Duas origens: 127.0.0.1 (cliente normal) e 127.0.0.2 (um "scanner" procurando arquivos).
# Qualquer endereço 127.x.x.x é do loopback, então dá para simular outro IP na mesma máquina.
# Uso: python3 gerar_requisicoes.py

import json
import socket

SERVIDOR = ("127.0.0.1", 8080)
ARQUIVO_SAIDA = "evidencias/respostas_cliente.json"
CLIENTE = "127.0.0.1"
SCANNER = "127.0.0.2"


def montar(metodo, caminho, corpo=None, versao="HTTP/1.1", com_tamanho=True, tamanho=None, com_host=True):
    # tamanho != None manda um Content-Length diferente do real (para testar a validação)
    linhas = [f"{metodo} {caminho} {versao}"]
    if com_host:
        linhas.append("Host: 127.0.0.1:8080")
    linhas.append("User-Agent: cliente-teste-at")
    corpo_bytes = b""
    if corpo is not None:
        corpo_bytes = corpo.encode("utf-8")
        linhas.append("Content-Type: application/json")
        if com_tamanho:
            linhas.append(f"Content-Length: {len(corpo_bytes) if tamanho is None else tamanho}")
    return ("\r\n".join(linhas) + "\r\n\r\n").encode("utf-8") + corpo_bytes


# (origem, requisição em bytes)
REQUISICOES = [
    (CLIENTE, montar("GET", "/")),
    (CLIENTE, montar("GET", "/status")),
    (CLIENTE, montar("GET", "/mensagens")),
    (CLIENTE, montar("POST", "/mensagens", '{"texto": "primeira mensagem"}')),
    (CLIENTE, montar("POST", "/mensagens", '{"texto": "segunda mensagem"}')),
    (CLIENTE, montar("GET", "/mensagens")),
    (CLIENTE, montar("GET", "/mensagens/1")),                                 # 200: o endereço do header Location
    (CLIENTE, montar("HEAD", "/status")),                                     # 200: só os headers, sem corpo
    (CLIENTE, montar("GET", "/status?formato=json")),                         # 200: a query string é ignorada
    (CLIENTE, montar("GET", "/mensagens/99")),                                # 404: mensagem que não existe
    (CLIENTE, montar("DELETE", "/mensagens")),                                # 405: método não permitido
    (CLIENTE, montar("PUT", "/status", '{"status": "desligar"}')),            # 405
    (CLIENTE, montar("BREW", "/cafe")),                                       # 501: método desconhecido
    (CLIENTE, montar("POST", "/mensagens", '{"texto": "x"}', com_tamanho=False)),  # 411: sem Content-Length
    (CLIENTE, montar("POST", "/mensagens", "isso nao e json")),              # 400: corpo inválido
    (CLIENTE, montar("POST", "/mensagens", '{"nome": "sem texto"}')),         # 400: JSON sem o campo texto
    (CLIENTE, montar("POST", "/mensagens", '{"texto": "abc"}', tamanho=5)),   # 400: Content-Length diferente do corpo
    (CLIENTE, montar("POST", "/mensagens", '{"texto": "abc"}', tamanho="²")),  # 400: Content-Length não numérico
    (CLIENTE, montar("POST", "/mensagens", '{"texto": "' + "a" * 2000 + '"}')),     # 413: corpo grande demais
    (CLIENTE, b"OLA SERVIDOR\r\n\r\n"),                                       # 400: linha de requisição inválida
    (CLIENTE, montar("GET", "/", versao="HTTP/2.0")),                         # 505: versão não suportada
    (CLIENTE, montar("GET", "/", com_host=False)),                            # 400: HTTP/1.1 sem o header Host
    (CLIENTE, montar("GET", "/status")),
    (SCANNER, montar("GET", "/admin")),                                       # 404 em sequência: varredura
    (SCANNER, montar("GET", "/wp-login.php")),
    (SCANNER, montar("GET", "/.env")),
    (SCANNER, montar("GET", "/backup.zip")),
    (SCANNER, montar("GET", "/config.php")),
    (SCANNER, montar("GET", "/phpmyadmin")),
]


def enviar(origem, requisicao):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(5)
        sock.bind((origem, 0))      # escolhe o IP de origem (a porta o sistema escolhe)
        sock.connect(SERVIDOR)
        porta_local = sock.getsockname()[1]
        sock.sendall(requisicao)
        resposta = b""
        while True:
            pedaco = sock.recv(4096)
            if not pedaco:
                break
            resposta += pedaco
    return porta_local, resposta


resultados = []
for origem, requisicao in REQUISICOES:
    porta_local, resposta = enviar(origem, requisicao)
    linha_pedido = requisicao.split(b"\r\n")[0].decode("utf-8")
    linha_status = resposta.split(b"\r\n")[0].decode("utf-8")
    partes = linha_pedido.split(" ")
    resultados.append({"ip": origem, "porta": porta_local, "metodo": partes[0],
                       "caminho": partes[1] if len(partes) == 3 else "-",
                       "status": int(linha_status.split(" ")[1])})
    print(f"{origem}:{porta_local:<6} {linha_pedido[:40]:<40} -> {linha_status}")

with open(ARQUIVO_SAIDA, "w", encoding="utf-8") as arq:
    json.dump(resultados, arq, indent=2, ensure_ascii=False)
print(f"\n{len(resultados)} requisições enviadas; respostas gravadas em {ARQUIVO_SAIDA}")
