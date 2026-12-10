# Ex. 9 - Servidor HTTP em socket puro, com validação das requisições e log estruturado
#
# Endpoints:
#   GET  /           página HTML com a lista de endpoints
#   GET  /status     estado do servidor em JSON
#   GET  /mensagens  lista as mensagens recebidas
#   POST /mensagens  grava uma mensagem: corpo JSON {"texto": "..."}
#   GET  /mensagens/<id>  uma mensagem (é o endereço que o POST devolve no header Location)
# HEAD funciona em todo endpoint que aceita GET: mesmos headers, sem corpo.
#
# Cada requisição gera uma linha JSON em logs/acessos.log com timestamp, IP, porta,
# método, endpoint e status.
# Uso: python3 servidor_http.py

import os
import json
import socket
from datetime import datetime
from email.utils import formatdate

HOST = "127.0.0.1"
PORTA = 8080
ARQUIVO_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "acessos.log")
TAMANHO_MAX_CABECALHO = 8192   # bytes
TAMANHO_MAX_CORPO = 1024       # bytes
TIMEOUT = 5                    # segundos esperando a requisição

METODOS_CONHECIDOS = ["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
ROTAS = {"/": ["GET", "HEAD"], "/status": ["GET", "HEAD"], "/mensagens": ["GET", "HEAD", "POST"],
         "/mensagens/<id>": ["GET", "HEAD"]}   # métodos aceitos por endpoint
MOTIVOS = {200: "OK", 201: "Created", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed",
           411: "Length Required", 413: "Payload Too Large", 501: "Not Implemented",
           505: "HTTP Version Not Supported"}

mensagens = []
inicio = datetime.now()
atendidas = 0


def montar_resposta(status, corpo, extras, metodo):
    # Texto vira HTML; dicionário vira JSON
    if isinstance(corpo, str):
        tipo = "text/html"
    else:
        tipo = "application/json"
        corpo = json.dumps(corpo, ensure_ascii=False)
    corpo = corpo.encode("utf-8")
    linhas = [f"HTTP/1.1 {status} {MOTIVOS[status]}",
              f"Date: {formatdate(usegmt=True)}",
              "Server: servidor-at/1.0",
              f"Content-Type: {tipo}; charset=utf-8",
              f"Content-Length: {len(corpo)}",
              "Connection: close"] + extras
    if metodo == "HEAD":
        corpo = b""   # resposta a HEAD tem os mesmos headers do GET, mas nunca corpo
    return ("\r\n".join(linhas) + "\r\n\r\n").encode("utf-8") + corpo


def erro(status, detalhe, metodo, endpoint, extras=None):
    # Resposta de erro padronizada em JSON
    return status, {"erro": MOTIVOS[status], "detalhe": detalhe}, metodo, endpoint, extras or []


def ler_requisicao(conn):
    # Lê até a linha em branco que termina os cabeçalhos (\r\n\r\n)
    dados = b""
    try:
        while b"\r\n\r\n" not in dados and len(dados) <= TAMANHO_MAX_CABECALHO:
            pedaco = conn.recv(1024)
            if not pedaco:
                break
            dados += pedaco
    except socket.timeout:
        pass
    return dados


def processar(conn, dados):
    # Devolve (status, corpo, método, endpoint, headers extras)
    if b"\r\n\r\n" not in dados:
        return erro(400, "requisição incompleta ou cabeçalho grande demais", "-", "-")
    cabecalho, corpo = dados.split(b"\r\n\r\n", 1)
    linhas = cabecalho.decode("utf-8", errors="replace").split("\r\n")

    # Linha de requisição: MÉTODO CAMINHO VERSÃO
    partes = linhas[0].split(" ")
    if len(partes) != 3:
        return erro(400, f"linha de requisição inválida: {linhas[0]!r}", partes[0] or "-", "-")
    metodo, caminho, versao = partes
    if versao not in ("HTTP/1.0", "HTTP/1.1"):
        return erro(505, f"versão {versao} não suportada", metodo, caminho)
    if metodo not in METODOS_CONHECIDOS:
        return erro(501, f"método {metodo} não implementado", metodo, caminho)

    # Cabeçalhos em um dicionário (nomes em minúsculo)
    headers = {}
    for linha in linhas[1:]:
        if ":" in linha:
            nome, valor = linha.split(":", 1)
            headers[nome.strip().lower()] = valor.strip()
    if versao == "HTTP/1.1" and "host" not in headers:
        return erro(400, "HTTP/1.1 exige o header Host", metodo, caminho)

    # Rota: ignora a query string (?a=1) e trata /mensagens/<número> como uma rota só
    rota = caminho.split("?", 1)[0]
    numero = ""
    if rota.startswith("/mensagens/"):
        numero = rota[len("/mensagens/"):]
        rota = "/mensagens/<id>"
    if rota not in ROTAS:
        return erro(404, f"{caminho} não existe", metodo, caminho)
    if metodo not in ROTAS[rota]:
        permitidos = ", ".join(ROTAS[rota])
        return erro(405, f"use {permitidos} em {caminho}", metodo, caminho, [f"Allow: {permitidos}"])

    if rota == "/mensagens/<id>":
        if numero.isascii() and numero.isdecimal() and 1 <= int(numero) <= len(mensagens):
            return 200, mensagens[int(numero) - 1], metodo, caminho, []
        return erro(404, f"mensagem {numero!r} não existe", metodo, caminho)
    if rota == "/":
        html = "<html><body><h1>Servidor do AT</h1><p>GET /status, GET /mensagens, POST /mensagens</p></body></html>"
        return 200, html, metodo, caminho, []
    if rota == "/status":
        return 200, {"status": "ok", "no_ar_desde": inicio.isoformat(timespec="seconds"),
                     "requisicoes_atendidas": atendidas, "mensagens": len(mensagens)}, metodo, caminho, []
    if metodo in ("GET", "HEAD"):
        return 200, {"mensagens": mensagens}, metodo, caminho, []

    # POST /mensagens: valida tamanho e conteúdo do corpo
    if "content-length" not in headers:
        return erro(411, "POST precisa do header Content-Length", metodo, caminho)
    # isascii + isdecimal: só dígitos 0-9 (isdigit aceitaria "²", que o int() não converte)
    if not (headers["content-length"].isascii() and headers["content-length"].isdecimal()):
        return erro(400, "Content-Length inválido", metodo, caminho)
    tamanho = int(headers["content-length"])
    if tamanho > TAMANHO_MAX_CORPO:
        return erro(413, f"corpo maior que {TAMANHO_MAX_CORPO} bytes", metodo, caminho)
    try:
        while len(corpo) < tamanho:
            pedaco = conn.recv(1024)
            if not pedaco:
                break
            corpo += pedaco
    except socket.timeout:
        pass
    if len(corpo) != tamanho:
        return erro(400, f"corpo com {len(corpo)} bytes, Content-Length diz {tamanho}", metodo, caminho)
    try:
        conteudo = json.loads(corpo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return erro(400, "corpo não é um JSON válido", metodo, caminho)
    if not isinstance(conteudo, dict) or not str(conteudo.get("texto", "")).strip():
        return erro(400, 'JSON precisa do campo "texto" preenchido', metodo, caminho)
    mensagens.append({"id": len(mensagens) + 1, "texto": conteudo["texto"]})
    return 201, mensagens[-1], metodo, caminho, [f"Location: /mensagens/{len(mensagens)}"]


def registrar(ip, porta, metodo, endpoint, status):
    entrada = {"timestamp": datetime.now().isoformat(timespec="milliseconds"), "ip": ip, "porta": porta,
               "metodo": metodo, "endpoint": endpoint, "status": status}
    with open(ARQUIVO_LOG, "a", encoding="utf-8") as arq:
        arq.write(json.dumps(entrada, ensure_ascii=False) + "\n")
    print(json.dumps(entrada, ensure_ascii=False), flush=True)


def encerrar(conn):
    # Avisa o fim da resposta e descarta o que o cliente ainda mandou antes de fechar
    # (fechar com dados não lidos faria o kernel mandar RST no lugar do FIN)
    try:
        conn.shutdown(socket.SHUT_WR)
        while conn.recv(1024):
            pass
    except OSError:
        pass


os.makedirs(os.path.dirname(ARQUIVO_LOG), exist_ok=True)
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as servidor:
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind((HOST, PORTA))
    servidor.listen(5)
    print(f"Servidor HTTP em http://{HOST}:{PORTA} (log em {ARQUIVO_LOG})", flush=True)
    while True:
        conn, (ip, porta) = servidor.accept()
        with conn:
            # Uma conexão com problema (cliente que cai, RST, pipe quebrado) não pode derrubar o servidor
            try:
                conn.settimeout(TIMEOUT)
                dados = ler_requisicao(conn)
                if not dados:
                    continue   # conexão aberta e fechada sem enviar nada
                status, corpo, metodo, endpoint, extras = processar(conn, dados)
                conn.sendall(montar_resposta(status, corpo, extras, metodo))
                atendidas += 1
                registrar(ip, porta, metodo, endpoint, status)
                encerrar(conn)
            except OSError as falha:
                print(f"conexão de {ip}:{porta} interrompida: {falha}", flush=True)
