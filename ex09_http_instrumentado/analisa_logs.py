# Ex. 9 - Análise do log estruturado do servidor HTTP (logs/acessos.log, uma linha JSON por requisição)
#   1) endpoint mais acessado
#   2) métodos inválidos (405 = método não permitido no endpoint, 501 = método desconhecido,
#      e linhas de requisição malformadas, em que o primeiro campo nem é um método HTTP)
#   3) anomalia definida: um mesmo IP com 5 ou mais respostas 404 = varredura de caminhos
# Uso: python3 analisa_logs.py

import json
from collections import Counter

ARQUIVO_LOG = "logs/acessos.log"
LIMITE_404 = 5
METODOS_CONHECIDOS = ["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]


def motivo_invalido(e):
    if e["status"] == 405:
        return "método não permitido neste endpoint"
    if e["status"] == 501:
        return "método desconhecido pelo servidor"
    if e["metodo"] not in METODOS_CONHECIDOS + ["-"]:
        return "linha de requisição malformada"
    return ""

entradas = []
with open(ARQUIVO_LOG, encoding="utf-8") as arq:
    for linha in arq:
        if linha.strip():
            entradas.append(json.loads(linha))

print(f"Log: {ARQUIVO_LOG} - {len(entradas)} requisições "
      f"de {entradas[0]['timestamp']} até {entradas[-1]['timestamp']}")
por_status = Counter(e["status"] for e in entradas)
print("Respostas por status: " + ", ".join(f"{s}={q}" for s, q in sorted(por_status.items())))
por_ip = Counter(e["ip"] for e in entradas)
print("Requisições por IP:   " + ", ".join(f"{ip}={q}" for ip, q in por_ip.most_common()))

# 1. Endpoint mais acessado
print("\n1) Endpoints mais acessados")
por_endpoint = Counter(e["endpoint"] for e in entradas)
for endpoint, qtd in por_endpoint.most_common():
    print(f"   {qtd:>3}  {endpoint}")
mais_acessado, qtd = por_endpoint.most_common(1)[0]
print(f"   -> Mais acessado: {mais_acessado} ({qtd} de {len(entradas)} requisições)")

# 2. Métodos inválidos
print("\n2) Métodos inválidos")
invalidos = [e for e in entradas if motivo_invalido(e)]
for e in invalidos:
    print(f"   {e['timestamp']}  {e['ip']}  {e['metodo']:<7} {e['endpoint']:<11} -> {e['status']} ({motivo_invalido(e)})")
contagem = Counter(e["metodo"] for e in invalidos)
print(f"   -> {len(invalidos)} requisições com método inválido: "
      + ", ".join(f"{m}={q}" for m, q in contagem.most_common()))

# 3. Anomalia: varredura de caminhos (muitos 404 vindos do mesmo IP)
print(f"\n3) Anomalia: IP com {LIMITE_404} ou mais respostas 404 (tentando adivinhar caminhos)")
erros_404 = Counter(e["ip"] for e in entradas if e["status"] == 404)
encontrou = False
for ip, qtd in erros_404.items():
    if qtd >= LIMITE_404:
        encontrou = True
        tentativas = [e for e in entradas if e["ip"] == ip and e["status"] == 404]
        print(f"   ANOMALIA: {ip} recebeu {qtd} respostas 404 entre "
              f"{tentativas[0]['timestamp'][11:]} e {tentativas[-1]['timestamp'][11:]}")
        print("   caminhos tentados: " + ", ".join(e["endpoint"] for e in tentativas))
for ip, qtd in erros_404.items():
    if qtd < LIMITE_404:
        print(f"   {ip}: {qtd} resposta(s) 404, abaixo do limite (normal)")
if not encontrou:
    print("   Nenhum IP passou do limite.")
