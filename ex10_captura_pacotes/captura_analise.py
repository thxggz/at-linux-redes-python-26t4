# Ex. 10 - Captura com Scapy (filtro definido e tempo limitado) e análise do tráfego capturado
#   filtro: "tcp or udp" na interface eth0 (ARP, ICMP e o resto ficam de fora)
#   análise: resumo, pares de comunicação, padrões repetitivos e uma anomalia com critério objetivo
# Uso (como root): python captura_analise.py [segundos]

import sys
from collections import Counter
from datetime import datetime
from scapy.all import sniff, wrpcap, get_if_addr, IP, TCP, UDP, DNS, DNSQR

INTERFACE = "eth0"
FILTRO = "tcp or udp"
SEGUNDOS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
ARQUIVO = "evidencias/captura_eth0.pcap"
LIMITE_REPETICAO = 3   # mesma conexão TCP ou mesma consulta DNS 3 vezes ou mais = padrão repetitivo
LIMITE_PORTAS = 10     # SYN para 10 ou mais portas diferentes do mesmo destino = varredura (anomalia)
TIPOS_DNS = {1: "A", 28: "AAAA", 5: "CNAME", 15: "MX", 16: "TXT"}

MEU_IP = get_if_addr(INTERFACE)


def hora(pkt):
    return datetime.fromtimestamp(float(pkt.time)).strftime("%H:%M:%S.%f")[:-3]


def iniciou():
    print(f"Capturando na interface {INTERFACE} ({MEU_IP}) com filtro '{FILTRO}' por {SEGUNDOS} segundos...",
          flush=True)


pacotes = sniff(iface=INTERFACE, filter=FILTRO, timeout=SEGUNDOS, started_callback=iniciou)
wrpcap(ARQUIVO, pacotes)
# Só pacotes IPv4 com cabeçalho TCP ou UDP (um fragmento IP que não seja o primeiro não tem as portas)
ipv4 = [p for p in pacotes if p.haslayer(IP) and (p.haslayer(TCP) or p.haslayer(UDP))]

# ---------- Resumo objetivo ----------
print(f"\n===== RESUMO ({ARQUIVO}) =====")
if not ipv4:
    print("Nenhum pacote IPv4 capturado.")
    sys.exit()
print(f"Pacotes capturados: {len(pacotes)} ({len(ipv4)} IPv4) entre {hora(ipv4[0])} e {hora(ipv4[-1])}")
print(f"Bytes no total: {sum(len(p) for p in ipv4)}")
tcp = [p for p in ipv4 if p.haslayer(TCP)]
udp = [p for p in ipv4 if p.haslayer(UDP)]
print(f"TCP: {len(tcp)} pacotes / {sum(len(p) for p in tcp)} bytes   "
      f"UDP: {len(udp)} pacotes / {sum(len(p) for p in udp)} bytes")
enviados = [p for p in ipv4 if p[IP].src == MEU_IP]
print(f"Enviados por {MEU_IP}: {len(enviados)}   recebidos: {len(ipv4) - len(enviados)}")

# Porta do serviço: nos pacotes que saem do host é a porta de destino; nos que chegam, a de origem
servicos = Counter()
for p in ipv4:
    camada = p[TCP] if p.haslayer(TCP) else p[UDP]
    porta = camada.dport if p[IP].src == MEU_IP else camada.sport
    servicos[f"{'TCP' if p.haslayer(TCP) else 'UDP'}/{porta}"] += 1
print("Serviços mais vistos: " + ", ".join(f"{s}={q}" for s, q in servicos.most_common(5)))

# ---------- Pares de comunicação ----------
# Cada conversa junta os dois sentidos (A -> B e B -> A) do mesmo par de IPs
print("\n===== PARES DE COMUNICAÇÃO (top 5 conversas por pacotes) =====")
pares = Counter()        # por sentido
conversas = Counter()    # os dois sentidos juntos
bytes_conversa = Counter()
for p in ipv4:
    pares[(p[IP].src, p[IP].dst)] += 1
    conversa = tuple(sorted((p[IP].src, p[IP].dst)))
    conversas[conversa] += 1
    bytes_conversa[conversa] += len(p)
for (a, b), qtd in conversas.most_common(5):
    print(f"  {a:>15} <-> {b:<15} {qtd:>4} pacotes {bytes_conversa[(a, b)]:>7} bytes"
          f"   ({pares[(a, b)]} enviados por {a} / {pares[(b, a)]} enviados por {b})")
print(f"  Total de conversas distintas: {len(conversas)}")

# ---------- Padrões repetitivos ----------
print(f"\n===== PADRÕES REPETITIVOS (mesma coisa {LIMITE_REPETICAO} vezes ou mais) =====")
# a) conexões TCP novas (SYN sem ACK) para o mesmo destino e porta
conexoes = Counter()
for p in tcp:
    if p[TCP].flags == "S":
        conexoes[(p[IP].dst, p[TCP].dport)] += 1
achou = False
for (destino, porta), qtd in conexoes.most_common():
    if qtd >= LIMITE_REPETICAO:
        achou = True
        print(f"  Conexão TCP repetida: {qtd} SYN para {destino}:{porta}")
# b) a mesma consulta DNS (nome + tipo) feita várias vezes
consultas = Counter()
for p in udp:
    if p.haslayer(DNS) and p[DNS].qr == 0 and p.haslayer(DNSQR):
        nome = p[DNSQR].qname.decode()
        tipo = TIPOS_DNS.get(p[DNSQR].qtype, str(p[DNSQR].qtype))
        consultas[(nome, tipo, p[IP].dst)] += 1
for (nome, tipo, servidor), qtd in consultas.most_common():
    if qtd >= LIMITE_REPETICAO:
        achou = True
        print(f"  Consulta DNS repetida: {qtd}x '{nome}' tipo {tipo} para o servidor {servidor}")
if not achou:
    print("  Nenhum padrão repetitivo acima do limite.")

# ---------- Anomalia ----------
print(f"\n===== ANOMALIA: SYN para {LIMITE_PORTAS} ou mais portas diferentes do mesmo destino (varredura) =====")
portas_por_par = {}
for p in tcp:
    if p[TCP].flags == "S":
        portas_por_par.setdefault((p[IP].src, p[IP].dst), set()).add(p[TCP].dport)
achou = False
for (origem, destino), portas in portas_por_par.items():
    if len(portas) >= LIMITE_PORTAS:
        achou = True
        syns = [p for p in tcp if p[TCP].flags == "S" and p[IP].src == origem and p[IP].dst == destino]
        # Respostas do destino: SYN+ACK = porta aberta, RST = porta fechada, nada = filtrada
        abertas = {p[TCP].sport for p in tcp if p[IP].src == destino and p[TCP].flags == "SA"}
        fechadas = {p[TCP].sport for p in tcp if p[IP].src == destino and "R" in str(p[TCP].flags)}
        print(f"  ANOMALIA: {origem} -> {destino}: {len(portas)} portas diferentes em "
              f"{float(syns[-1].time - syns[0].time):.1f} s ({hora(syns[0])} a {hora(syns[-1])})")
        print(f"  portas: {sorted(portas)}")
        print(f"  respostas: {len(abertas)} abertas (SYN+ACK) {sorted(abertas)}, "
              f"{len(fechadas)} fechadas (RST), {len(portas - abertas - fechadas)} sem resposta (filtradas)")
for (origem, destino), portas in portas_por_par.items():
    if len(portas) < LIMITE_PORTAS:
        print(f"  normal: {origem} -> {destino} usou {len(portas)} porta(s) {sorted(portas)}")
if not achou:
    print("  Nenhuma origem passou do limite.")
