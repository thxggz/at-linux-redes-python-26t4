# Ex. 12 - Cliente do agente de diagnóstico: consulta o agente remotamente e salva o relatório em arquivo
# Só usa a biblioteca padrão (roda no Linux e no Windows).
# Uso: python agente_cliente.py <ip_do_agente> [--porta 9500] [--comando diagnostico]
#                               [--dominio example.org] [--portas 20-1024] [--pasta relatorios]

import argparse
import json
import os
import socket
import sys
from datetime import datetime

from protocolo import enviar_mensagem, receber_mensagem

TIMEOUT_CONEXAO = 5      # segundos para conectar
TIMEOUT_RESPOSTA = 30    # segundos esperando o relatório (a coleta leva alguns segundos)
TAMANHO_MAX_RESPOSTA = 1024 * 1024

parser = argparse.ArgumentParser()
parser.add_argument("agente")
parser.add_argument("--porta", type=int, default=9500)
parser.add_argument("--comando", default="diagnostico")
parser.add_argument("--dominio", default="example.org")
parser.add_argument("--portas", default="20-1024")
parser.add_argument("--pasta", default="relatorios")
args = parser.parse_args()

pedido = {"comando": args.comando, "dominio": args.dominio, "portas": args.portas}
print(f"Consultando o agente {args.agente}:{args.porta} com {pedido}")

try:
    with socket.create_connection((args.agente, args.porta), timeout=TIMEOUT_CONEXAO) as sock:
        print(f"Conectado de {sock.getsockname()[0]}:{sock.getsockname()[1]}")
        sock.settimeout(TIMEOUT_RESPOSTA)
        enviar_mensagem(sock, pedido)
        dados = receber_mensagem(sock, TAMANHO_MAX_RESPOSTA)
except ConnectionRefusedError:
    print("Falha: conexão recusada (o agente não está rodando nessa porta)")
    sys.exit(1)
except socket.timeout:
    print("Falha: tempo esgotado (o agente não respondeu a tempo)")
    sys.exit(1)
except ValueError as e:
    print(f"Falha: resposta fora do protocolo ({e})")
    sys.exit(1)
except OSError as e:
    print(f"Falha de rede: {e}")
    sys.exit(1)

if dados is None:
    print("Falha: o agente fechou a conexão sem responder")
    sys.exit(1)
try:
    resposta = json.loads(dados.decode("utf-8"))
except (UnicodeDecodeError, json.JSONDecodeError):
    print("Falha: a resposta não é um JSON válido")
    sys.exit(1)

if not isinstance(resposta, dict) or not isinstance(resposta.get("relatorio", {}), dict):
    print("Falha: a resposta não está no formato esperado")
    sys.exit(1)
if resposta.get("status") != "ok":
    print(f"Agente recusou a requisição: {resposta.get('codigo')} - {resposta.get('detalhe')}")
    sys.exit(2)

# Salva o relatório completo
os.makedirs(args.pasta, exist_ok=True)
nome = f"relatorio_{args.agente}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
caminho = os.path.join(args.pasta, nome)
with open(caminho, "w", encoding="utf-8") as arq:
    json.dump(resposta, arq, indent=2, ensure_ascii=False)
print(f"Relatório recebido ({len(dados)} bytes) e salvo em {caminho}")

# Resumo na tela, seção por seção (uma coleta que falhou aparece com a chave "erro")
for secao, valor in resposta.get("relatorio", {}).items():
    if isinstance(valor, list):
        print(f"  {secao}:")
        for item in valor:
            print(f"      {json.dumps(item, ensure_ascii=False)}")
    elif isinstance(valor, dict):
        print(f"  {secao}:")
        for chave, item in valor.items():
            print(f"      {chave}: {json.dumps(item, ensure_ascii=False)}")
    else:
        print(f"  {secao}: {valor}")
