# Ex. 7 - Captura com Scapy o tráfego do protocolo de framing (porta 9000 no loopback)
# Grava os pacotes num arquivo .pcap para o analisador (analisa_framing.py).
# Uso (precisa de root para acessar a placa de rede): sudo ../venv/bin/python captura_framing.py [segundos]

import sys
from scapy.all import sniff, wrpcap, TCP, Raw

PORTA_SERVIDOR = 9000
INTERFACE = "lo"
ARQUIVO = "evidencias/trafego_framing.pcap"
SEGUNDOS = int(sys.argv[1]) if len(sys.argv) > 1 else 20


def mostrar(pkt):
    # Uma linha por pacote: sentido, flags TCP e quantos bytes de dados ele carrega
    tcp = pkt[TCP]
    tamanho = len(pkt[Raw].load) if pkt.haslayer(Raw) else 0
    sentido = "cliente->servidor" if tcp.dport == PORTA_SERVIDOR else "servidor->cliente"
    print(f"  {tcp.sport:>5} -> {tcp.dport:<5} {sentido}  flags={str(tcp.flags):<3} seq={tcp.seq:<10} dados={tamanho} bytes")


def iniciou():
    # Chamado pelo Scapy quando a captura já está ativa (só então é seguro rodar o cliente)
    print(f"Capturando na interface '{INTERFACE}' com filtro 'tcp port {PORTA_SERVIDOR}' por {SEGUNDOS} segundos...", flush=True)


pacotes = sniff(iface=INTERFACE, filter=f"tcp port {PORTA_SERVIDOR}", timeout=SEGUNDOS,
                prn=mostrar, started_callback=iniciou)
wrpcap(ARQUIVO, pacotes)
print(f"Captura finalizada: {len(pacotes)} pacotes gravados em {ARQUIVO}")
