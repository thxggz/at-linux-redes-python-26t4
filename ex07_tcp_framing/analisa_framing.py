# Ex. 7 - Analisador do tráfego capturado: tamanho declarado, tamanho recebido e inconsistências
#
# Como o TCP não preserva as fronteiras das mensagens, um frame pode chegar dividido em vários
# pacotes ou vários frames podem vir no mesmo pacote. Por isso o analisador não olha pacote por
# pacote: ele junta os bytes de cada conexão na ordem do número de sequência e só depois separa
# os frames lendo o prefixo de 4 bytes, exatamente como o servidor faz.
# No loopback cada pacote aparece duas vezes na captura; guardar os dados por número de
# sequência já elimina a duplicata.
# Uso: python3 analisa_framing.py [arquivo.pcap]

import sys
import json
from datetime import datetime
from struct import unpack
from scapy.all import rdpcap, TCP, Raw

PORTA_SERVIDOR = 9000
TAMANHO_MAXIMO = 1024
ARQUIVO = sys.argv[1] if len(sys.argv) > 1 else "evidencias/trafego_framing.pcap"


def hora(tempo):
    return datetime.fromtimestamp(float(tempo)).strftime("%H:%M:%S.%f")[:-3]


def montar_fluxo(segmentos):
    # segmentos = {seq: (dados, tempo)} -> bytes em ordem + onde cada pacote começa no fluxo
    fluxo = b""
    inicios = []
    for seq in sorted(segmentos):
        dados, tempo = segmentos[seq]
        inicios.append((len(fluxo), tempo))
        fluxo += dados
    return fluxo, inicios


def hora_da_posicao(inicios, posicao):
    # Hora do pacote que trouxe o byte que está nessa posição do fluxo
    resultado = inicios[0][1]
    for inicio, tempo in inicios:
        if inicio <= posicao:
            resultado = tempo
    return resultado


def separar_frames(fluxo):
    # Lê o fluxo como o servidor lê: 4 bytes de tamanho + dados
    frames = []
    posicao = 0
    while posicao + 4 <= len(fluxo):
        declarado = unpack("!I", fluxo[posicao:posicao + 4])[0]
        dados = fluxo[posicao + 4:posicao + 4 + declarado]
        frames.append({"posicao": posicao, "declarado": declarado, "recebido": len(dados), "dados": dados})
        posicao += 4 + len(dados)
        if declarado > TAMANHO_MAXIMO:
            break   # o servidor descarta o resto do fluxo nesse caso
    return frames


# 1. Separa os dados de cada conexão e sentido (a porta do cliente identifica a conexão)
pacotes = rdpcap(ARQUIVO)
conexoes = {}
flags_vistas = {}
for pkt in pacotes:
    if not pkt.haslayer(TCP):
        continue
    tcp = pkt[TCP]
    porta_cliente = tcp.sport if tcp.dport == PORTA_SERVIDOR else tcp.dport
    flags_vistas.setdefault(porta_cliente, set()).add(str(tcp.flags))
    if pkt.haslayer(Raw):
        sentido = "pedidos" if tcp.dport == PORTA_SERVIDOR else "respostas"
        conexao = conexoes.setdefault(porta_cliente, {"pedidos": {}, "respostas": {}})
        conexao[sentido][tcp.seq] = (bytes(pkt[Raw].load), pkt.time)

print(f"Arquivo: {ARQUIVO} ({len(pacotes)} pacotes, {len(conexoes)} conexões com dados)")

# 2. Para cada conexão, separa os frames e compara declarado x recebido
total_inconsistencias = 0
for porta_cliente in conexoes:    # na ordem em que as conexões aparecem na captura
    pedidos, inicios_pedidos = montar_fluxo(conexoes[porta_cliente]["pedidos"])
    respostas, _ = montar_fluxo(conexoes[porta_cliente]["respostas"])
    frames = separar_frames(pedidos)
    respostas_json = [json.loads(f["dados"].decode("utf-8")) for f in separar_frames(respostas)]

    print(f"\nConexão 127.0.0.1:{porta_cliente} -> {PORTA_SERVIDOR}  "
          f"({len(pedidos)} bytes enviados pelo cliente, flags vistas: {' '.join(sorted(flags_vistas[porta_cliente]))})")
    for numero, frame in enumerate(frames, start=1):
        if frame["declarado"] > TAMANHO_MAXIMO:
            situacao = f"INCONSISTENTE: declarado acima do máximo ({TAMANHO_MAXIMO})"
        elif frame["recebido"] < frame["declarado"]:
            situacao = f"INCONSISTENTE: faltam {frame['declarado'] - frame['recebido']} bytes"
        else:
            situacao = "OK"
        if situacao != "OK":
            total_inconsistencias += 1
        texto = frame["dados"].decode("utf-8", errors="replace")
        print(f"  msg {numero} [{hora(hora_da_posicao(inicios_pedidos, frame['posicao']))}] "
              f"declarado={frame['declarado']} recebido={frame['recebido']} -> {situacao}")
        print(f"        dados: {texto!r}")
        if numero <= len(respostas_json):
            resposta = respostas_json[numero - 1]
            print(f"        resposta do servidor: status={resposta['status']} {resposta.get('codigo', '')}")

print(f"\nTotal de inconsistências encontradas no tráfego: {total_inconsistencias}")
