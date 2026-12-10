# Ex. 9 - Coerência entre as três visões de cada requisição:
#   log do servidor (logs/acessos.log), resposta recebida pelo cliente (evidencias/respostas_cliente.json
#   e, para as feitas com curl, evidencias/respostas_curl.txt) e tráfego capturado (evidencias/trafego_http.pcap)
# A ligação entre elas é o par IP:porta de origem do cliente, que é único em cada conexão.
# Uso: python coerencia.py

import json
from scapy.all import rdpcap, IP, TCP, Raw

PORTA = 8080
ARQUIVO_LOG = "logs/acessos.log"
ARQUIVO_CLIENTE = "evidencias/respostas_cliente.json"
ARQUIVO_CURL = "evidencias/respostas_curl.txt"
ARQUIVO_PCAP = "evidencias/trafego_http.pcap"


def primeira_linha(dados):
    return dados.split(b"\r\n")[0].decode("utf-8", errors="replace").split(" ")


def ler_trafego():
    # Junta os dados de cada sentido de cada conexão (o dicionário por seq descarta as cópias do loopback)
    fluxos = {}
    for pkt in rdpcap(ARQUIVO_PCAP):
        if not pkt.haslayer(Raw):
            continue
        ip, tcp = pkt[IP], pkt[TCP]
        if tcp.dport == PORTA:
            chave, lado = (ip.src, tcp.sport), "pedido"
        else:
            chave, lado = (ip.dst, tcp.dport), "resposta"
        fluxos.setdefault(chave, {"pedido": {}, "resposta": {}})
        fluxos[chave][lado][tcp.seq] = bytes(pkt[Raw].load)

    trafego = {}
    for chave, fluxo in fluxos.items():
        pedido = b"".join(fluxo["pedido"][seq] for seq in sorted(fluxo["pedido"]))
        resposta = b"".join(fluxo["resposta"][seq] for seq in sorted(fluxo["resposta"]))
        linha_pedido = primeira_linha(pedido)
        linha_resposta = primeira_linha(resposta)
        trafego[chave] = {"metodo": linha_pedido[0],
                          "endpoint": linha_pedido[1] if len(linha_pedido) == 3 else "-",
                          "status": int(linha_resposta[1]) if len(linha_resposta) > 1 else None}
    return trafego


log = []
with open(ARQUIVO_LOG, encoding="utf-8") as arq:
    for linha in arq:
        if linha.strip():
            log.append(json.loads(linha))

with open(ARQUIVO_CLIENTE, encoding="utf-8") as arq:
    cliente = {(r["ip"], r["porta"]): r["status"] for r in json.load(arq)}

# O curl não mostra a porta de origem; as respostas dele estão na mesma ordem das requisições no log
with open(ARQUIVO_CURL, encoding="utf-8") as arq:
    status_curl = [int(linha.split(" ")[1]) for linha in arq if linha.startswith("HTTP/1.")]

trafego = ler_trafego()

print(f"{'hora':<12} {'cliente':<17} {'requisição (log)':<26} {'log':>4} {'pcap':>5} {'cliente':>8}  resultado")
coerentes = 0
for e in log:
    chave = (e["ip"], e["porta"])
    pacote = trafego.get(chave)
    if chave in cliente:
        visto_cliente = cliente[chave]
    else:
        visto_cliente = status_curl.pop(0) if status_curl else None   # requisição feita com curl
    ok = (pacote is not None
          and pacote["metodo"] == e["metodo"]
          and pacote["endpoint"] == e["endpoint"]
          and pacote["status"] == e["status"]
          and visto_cliente == e["status"])
    coerentes += ok
    status_pcap = pacote["status"] if pacote else "-"
    requisicao = f"{e['metodo']} {e['endpoint']}"
    print(f"{e['timestamp'][11:]:<12} {e['ip']}:{e['porta']:<7} {requisicao[:26]:<26} {e['status']:>4} "
          f"{status_pcap:>5} {str(visto_cliente):>8}  {'COERENTE' if ok else 'DIVERGENTE'}")

sem_log = [chave for chave in trafego if chave not in {(e["ip"], e["porta"]) for e in log}]
print(f"\n{coerentes} de {len(log)} requisições do log batem com o pcap (método, endpoint e status) "
      f"e com a resposta vista pelo cliente.")
print(f"Conexões com dados no pcap: {len(trafego)}; sem linha no log: {len(sem_log)} {sem_log if sem_log else ''}")
