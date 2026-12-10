# Ex. 5 - Lê arquivos gerados por "curl --trace-ascii" e extrai de cada requisição:
# método HTTP, host, status code, headers principais e o IP remoto usado na conexão.
# Uso: python3 analisa_traces.py evidencias/trace_sem_redirect.txt evidencias/trace_com_redirect.txt

import re
import sys

# Headers que vou mostrar: os da requisição (enviados pelo curl) e os da resposta
HEADERS_ENVIO = ["host", "user-agent", "accept"]
HEADERS_PRINCIPAIS = ["location", "content-type", "content-length", "server", "date", "cache-control", "connection"]


def ler_trace(caminho):
    requisicoes = []      # uma entrada por requisição HTTP encontrada
    ips_resolvidos = []   # IPs que o curl recebeu do DNS (linhas "* IPv4:" e "* IPv6:")
    falhas = []           # tentativas de conexão que falharam
    ip_atual = ""         # IP da última conexão aberta pelo curl
    porta_atual = ""
    atual = None          # requisição que está sendo montada
    bloco = ""            # "envio" ou "recebido": tipo do bloco de headers que estou lendo
    header_recebido = ""

    with open(caminho, "r", encoding="utf-8", errors="ignore") as arq:
        for linha in arq:
            linha = linha.rstrip("\n")

            # Começo de um novo bloco: antes, fecha o header recebido que estava sendo lido
            if not re.match(r"^[0-9a-f]{4}: ", linha):
                if header_recebido and atual is not None:
                    guardar_header(atual, header_recebido)
                header_recebido = ""
                bloco = ""

            # Linhas de informação do próprio curl começam com "*" (ou "== Info:" em versões antigas)
            if linha.startswith("*") or linha.startswith("== Info:"):
                texto = linha.lstrip("*= ").replace("Info: ", "")
                if texto.startswith("IPv4:") or texto.startswith("IPv6:"):
                    for ip in texto.split(":", 1)[1].split(","):
                        if ip.strip() not in ips_resolvidos:
                            ips_resolvidos.append(ip.strip())
                if "connect fail" in texto or "Failed to connect" in texto:
                    falhas.append(texto)
                # "Established connection to host (IP port N)" ou "Connected to host (IP) port N"
                conexao = re.search(r"\((\S+) port (\d+)\)", texto) or re.search(r"\((\S+)\) port (\d+)", texto)
                if conexao and ("Established" in texto or "Connected" in texto):
                    ip_atual = conexao.group(1)
                    porta_atual = conexao.group(2)
                continue

            if linha.startswith("=> Send header"):
                bloco = "envio"
                continue
            if linha.startswith("<= Recv header"):
                bloco = "recebido"
                continue

            # Linhas de dados do trace: "0000: texto"
            if bloco == "envio":
                texto = linha[6:]
                partes = texto.split(" ")
                # Linha de requisição: "GET / HTTP/1.1" (ou HTTP/2)
                if len(partes) == 3 and partes[2].startswith("HTTP/"):
                    atual = {"metodo": partes[0], "caminho": partes[1], "versao": partes[2],
                             "host": "", "status": "", "headers_envio": {}, "headers": {},
                             "ip_remoto": ip_atual, "porta_remota": porta_atual}
                    requisicoes.append(atual)
                elif ":" in texto and atual is not None:
                    nome, valor = texto.split(":", 1)
                    if nome.lower() in HEADERS_ENVIO:
                        atual["headers_envio"][nome.lower()] = valor.strip()
                    if nome.lower() == "host":
                        atual["host"] = valor.strip()
            elif bloco == "recebido":
                # Cada bloco "Recv header" tem um header só; o trace quebra linhas longas
                # a cada 64 bytes, então junto as partes antes de interpretar
                header_recebido += linha[6:]

    if header_recebido and atual is not None:
        guardar_header(atual, header_recebido)
    return requisicoes, ips_resolvidos, falhas


def guardar_header(requisicao, texto):
    # Linha de status: "HTTP/1.1 301 Moved Permanently" ou "HTTP/2 200"
    if texto.startswith("HTTP/"):
        requisicao["status"] = texto.split(" ")[1]
    elif ":" in texto:
        nome, valor = texto.split(":", 1)
        if nome.lower() in HEADERS_PRINCIPAIS:
            requisicao["headers"][nome.lower()] = valor.strip()


def mostrar(caminho):
    requisicoes, ips_resolvidos, falhas = ler_trace(caminho)
    print(f"===== {caminho} =====")
    print(f"IPs recebidos do DNS pelo curl: {', '.join(ips_resolvidos)}")
    for falha in falhas:
        print(f"Tentativa que falhou: {falha}")
    for numero, req in enumerate(requisicoes, start=1):
        print(f"\nRequisição {numero}")
        print(f"  Método ......: {req['metodo']}")
        print(f"  Host ........: {req['host']}")
        print(f"  Caminho .....: {req['caminho']} ({req['versao']})")
        print(f"  Status code .: {req['status']}")
        print(f"  IP remoto ...: {req['ip_remoto']} porta {req['porta_remota']}")
        print("  Headers principais da requisição:")
        for nome, valor in req["headers_envio"].items():
            print(f"     {nome}: {valor}")
        print("  Headers principais da resposta:")
        for nome, valor in req["headers"].items():
            print(f"     {nome}: {valor}")
    print()
    return requisicoes


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python3 analisa_traces.py <trace1> [trace2 ...]")
        sys.exit(1)
    for arquivo in sys.argv[1:]:
        mostrar(arquivo)
