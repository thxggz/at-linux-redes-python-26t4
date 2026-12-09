# Ex. 12 - Coletas de diagnóstico do agente (cada função coleta uma parte do relatório)

import errno
import socket
import subprocess
import threading
import time
from collections import Counter

import dns.resolver
import dns.exception
import psutil
from scapy.all import AsyncSniffer, IP, TCP, UDP

ALVO_VARREDURA = "127.0.0.1"   # escopo: a varredura só acontece no próprio host
INTERFACE_CAPTURA = "lo"
FILTRO_CAPTURA = "tcp or udp"
TEMPO_CAPTURA = 5              # segundos (limite da captura)
MAX_PACOTES = 10000            # limite de pacotes guardados na captura


def hostname():
    return socket.gethostname()


def enderecos():
    resultado = {}
    for interface, lista in psutil.net_if_addrs().items():
        resultado[interface] = {
            "ipv4": [a.address for a in lista if a.family == socket.AF_INET],
            "ipv6": [a.address for a in lista if a.family == socket.AF_INET6],
        }
    return resultado


def rota_padrao():
    # Comandos com lista fixa de argumentos (sem shell): nada vindo do cliente entra aqui
    ipv4 = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True, timeout=5).stdout.strip()
    ipv6 = subprocess.run(["ip", "-6", "route", "show", "default"], capture_output=True, text=True, timeout=5).stdout.strip()
    partes = ipv4.split()
    return {
        "ipv4": ipv4 or "sem rota padrão",
        "gateway": partes[partes.index("via") + 1] if "via" in partes else None,
        "interface": partes[partes.index("dev") + 1] if "dev" in partes else None,
        "ipv6": ipv6 or "sem rota padrão IPv6",
    }


def nome_processo(pid):
    try:
        return f"{psutil.Process(pid).name()} (pid {pid})"
    except psutil.Error:
        return f"pid {pid}"


def portas_em_escuta():
    # Associa cada porta em escuta aos processos donos do socket
    portas = {}
    for c in psutil.net_connections(kind="inet"):
        if c.type == socket.SOCK_STREAM and c.status == psutil.CONN_LISTEN:
            protocolo = "tcp"
        elif c.type == socket.SOCK_DGRAM and not c.raddr:
            protocolo = "udp"
        else:
            continue
        chave = (c.laddr.port, protocolo, c.laddr.ip)
        if chave not in portas:
            portas[chave] = {"porta": c.laddr.port, "protocolo": protocolo, "endereco": c.laddr.ip, "processos": []}
        if c.pid is not None and nome_processo(c.pid) not in portas[chave]["processos"]:
            portas[chave]["processos"].append(nome_processo(c.pid))
    for porta in portas.values():
        if not porta["processos"]:
            porta["processos"].append("sem processo visível (socket do sistema)")
    return [portas[chave] for chave in sorted(portas)]


def testar_porta(ip, porta):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        codigo = s.connect_ex((ip, porta))
    return "conectou" if codigo == 0 else f"falhou ({errno.errorcode.get(codigo, codigo)})"


def testes_tcp_locais(portas, porta_agente):
    # Tenta conectar em cada porta TCP IPv4 em escuta (menos a do próprio agente) e numa porta sem serviço
    testes = []
    for p in portas:
        if p["protocolo"] != "tcp" or ":" in p["endereco"] or p["porta"] == porta_agente:
            continue
        ip = "127.0.0.1" if p["endereco"] == "0.0.0.0" else p["endereco"]
        testes.append({"destino": f"{ip}:{p['porta']}", "resultado": testar_porta(ip, p["porta"])})
    testes.append({"destino": "127.0.0.1:9", "resultado": testar_porta("127.0.0.1", 9),
                   "obs": "porta sem serviço, teste de controle"})
    return testes


def consultar_dns(dominio):
    resolvedor = dns.resolver.Resolver()
    resolvedor.lifetime = 3   # timeout total de cada consulta
    resultado = {"dominio": dominio, "servidores": [str(s) for s in resolvedor.nameservers]}
    for tipo in ("A", "AAAA"):
        try:
            resposta = resolvedor.resolve(dominio, tipo)
            resultado[tipo] = [r.to_text() for r in resposta]
        except dns.exception.DNSException as e:
            resultado[tipo] = f"erro: {type(e).__name__}"
    return resultado


def varredura(inicio, fim):
    abertas = []
    for porta in range(inicio, fim + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.2)
            if s.connect_ex((ALVO_VARREDURA, porta)) == 0:
                abertas.append(porta)
    return {"alvo": ALVO_VARREDURA, "faixa": f"{inicio}-{fim}", "portas_testadas": fim - inicio + 1,
            "abertas": abertas}


def parar_captura(sniffer):
    if sniffer.running:
        sniffer.stop()


def iniciar_captura():
    sniffer = AsyncSniffer(iface=INTERFACE_CAPTURA, filter=FILTRO_CAPTURA, count=MAX_PACOTES)
    sniffer.start()
    # A AsyncSniffer não aceita timeout: um temporizador para a captura depois de TEMPO_CAPTURA segundos
    threading.Timer(TEMPO_CAPTURA, parar_captura, args=[sniffer]).start()
    time.sleep(0.5)   # dá tempo da captura abrir antes das coletas começarem
    return sniffer


def resumo_captura(sniffer):
    sniffer.join()    # espera o temporizador parar a captura (no máximo TEMPO_CAPTURA segundos)
    if sniffer.results is None:
        return {"erro": "a captura não rodou (precisa de root)"}
    # No loopback cada pacote é capturado duas vezes; pacotes com bytes idênticos contam uma vez só
    vistos = set()
    pacotes = []
    for p in sniffer.results:
        if p.haslayer(IP) and bytes(p[IP]) not in vistos:
            vistos.add(bytes(p[IP]))
            pacotes.append(p)
    pares = Counter(f"{p[IP].src} -> {p[IP].dst}" for p in pacotes)
    return {
        "interface": INTERFACE_CAPTURA,
        "filtro": FILTRO_CAPTURA,
        "limite_segundos": TEMPO_CAPTURA,
        "pacotes": len(pacotes),
        "tcp": sum(1 for p in pacotes if p.haslayer(TCP)),
        "udp": sum(1 for p in pacotes if p.haslayer(UDP)),
        "syn": sum(1 for p in pacotes if p.haslayer(TCP) and p[TCP].flags == "S"),
        "rst": sum(1 for p in pacotes if p.haslayer(TCP) and "R" in str(p[TCP].flags)),
        "dns": sum(1 for p in pacotes if p.haslayer(UDP) and 53 in (p[UDP].sport, p[UDP].dport)),
        "pares_principais": [{"par": par, "pacotes": qtd} for par, qtd in pares.most_common(5)],
    }
