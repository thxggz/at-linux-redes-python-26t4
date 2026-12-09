# Ex. 9 - Captura com Scapy do tráfego HTTP do servidor (porta 8080 no loopback)
# Mostra uma linha por segmento com dados (a primeira linha do HTTP) e grava tudo em um .pcap
# Uso (como root): python captura_http.py [segundos]

import sys
from datetime import datetime
from scapy.all import sniff, wrpcap, IP, TCP, Raw

INTERFACE = "lo"
PORTA = 8080
SEGUNDOS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
ARQUIVO = "evidencias/trafego_http.pcap"

vistos = set()   # no loopback cada pacote aparece duas vezes; mostra só a primeira


def mostrar(pkt):
    if not pkt.haslayer(Raw):
        return
    ip, tcp = pkt[IP], pkt[TCP]
    chave = (ip.src, tcp.sport, tcp.dport, tcp.seq)
    if chave in vistos:
        return
    vistos.add(chave)
    dados = bytes(pkt[Raw].load)
    primeira_linha = dados.split(b"\r\n")[0].decode("utf-8", errors="replace")
    sentido = "pedido  " if tcp.dport == PORTA else "resposta"
    hora = datetime.fromtimestamp(float(pkt.time)).strftime("%H:%M:%S.%f")[:-3]
    print(f"  [{hora}] {sentido} {ip.src}:{tcp.sport} -> {ip.dst}:{tcp.dport}  "
          f"{len(dados):>4} bytes  {primeira_linha[:50]}", flush=True)


def iniciou():
    print(f"Capturando na interface '{INTERFACE}' com filtro 'tcp port {PORTA}' por {SEGUNDOS} segundos...", flush=True)


pacotes = sniff(iface=INTERFACE, filter=f"tcp port {PORTA}", timeout=SEGUNDOS,
                prn=mostrar, started_callback=iniciou)
wrpcap(ARQUIVO, pacotes)
conexoes = {(p[IP].src, p[TCP].sport) for p in pacotes if p[TCP].flags == "S"}
print(f"Captura finalizada: {len(pacotes)} pacotes ({len(vistos)} segmentos com dados, "
      f"{len(conexoes)} conexões abertas) gravados em {ARQUIVO}")
