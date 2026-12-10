# Ex. 7 - Servidor TCP com framing por prefixo de tamanho
#
# O TCP entrega um fluxo contínuo de bytes e não marca onde uma mensagem termina.
# Por isso o protocolo combina que cada mensagem começa com 4 bytes informando o tamanho
# dos dados que vêm depois ("!I" = inteiro de 4 bytes sem sinal, big-endian, padrão de rede).
#
#   | tamanho (4 bytes) | dados (tamanho bytes) |
#
# As respostas do servidor usam o mesmo formato, com um JSON nos dados.
# Uso: python3 servidor_framing.py

import socket
import json
from datetime import datetime
from struct import pack, unpack

HOST = "127.0.0.1"
PORTA = 9000
TAMANHO_MAXIMO = 1024    # maior mensagem aceita, em bytes
TIMEOUT_OCIOSO = 30.0    # segundos esperando a próxima mensagem (cliente parado entre mensagens)
TIMEOUT_LEITURA = 3.0    # segundos esperando o restante de uma mensagem que já começou


def log(texto):
    hora = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{hora}] {texto}", flush=True)


def receber_exato(conn, quantidade):
    # Um recv pode devolver menos bytes do que o pedido, então repete até completar.
    # Devolve os dados e o motivo de ter parado: "completo", "fim" (o cliente fechou o envio)
    # ou "timeout" (nada chegou dentro do tempo configurado no socket).
    dados = b""
    while len(dados) < quantidade:
        try:
            pedaco = conn.recv(quantidade - len(dados))
        except socket.timeout:
            return dados, "timeout"
        if not pedaco:
            return dados, "fim"
        dados += pedaco
    return dados, "completo"


def enviar_json(conn, resposta):
    dados = json.dumps(resposta, ensure_ascii=False).encode("utf-8")
    conn.sendall(pack("!I", len(dados)) + dados)


def encerrar_com_erro(conn):
    # Depois de um erro o fluxo não é mais confiável e a conexão será fechada.
    # shutdown(SHUT_WR) envia o que falta (a resposta de erro) e avisa que o servidor terminou;
    # depois descarta o que o cliente ainda mandou. Fechar com bytes não lidos no buffer faria
    # o kernel mandar RST e a resposta de erro poderia se perder.
    conn.shutdown(socket.SHUT_WR)
    try:
        while conn.recv(1024):
            pass
    except socket.timeout:
        pass


def atender(conn, addr):
    cliente = f"{addr[0]}:{addr[1]}"
    numero = 0
    # Várias mensagens na mesma conexão: lê cabeçalho + dados até o cliente fechar.
    # Entre uma mensagem e outra o cliente pode ficar parado até TIMEOUT_OCIOSO; depois que o
    # cabeçalho chega, o resto da mensagem precisa chegar em TIMEOUT_LEITURA.
    while True:
        conn.settimeout(TIMEOUT_OCIOSO)
        cabecalho, motivo = receber_exato(conn, 4)
        if len(cabecalho) == 0:
            if motivo == "fim":
                log(f"{cliente} encerrou o envio (FIN recebido)")
            else:
                log(f"{cliente} ficou {TIMEOUT_OCIOSO:.0f} s sem enviar nada, conexão fechada por ociosidade")
            return
        numero += 1
        if len(cabecalho) < 4:
            log(f"{cliente} msg {numero}: ERRO cabeçalho incompleto ({len(cabecalho)} de 4 bytes)")
            enviar_json(conn, {"status": "erro", "codigo": "CABECALHO_INCOMPLETO", "mensagem": numero,
                               "recebido": len(cabecalho)})
            encerrar_com_erro(conn)
            return

        declarado = unpack("!I", cabecalho)[0]

        # Validação 1: o tamanho declarado precisa ser possível
        if declarado == 0 or declarado > TAMANHO_MAXIMO:
            log(f"{cliente} msg {numero}: ERRO tamanho declarado inválido ({declarado} bytes, máximo {TAMANHO_MAXIMO})")
            enviar_json(conn, {"status": "erro", "codigo": "TAMANHO_INVALIDO", "mensagem": numero,
                               "declarado": declarado, "maximo": TAMANHO_MAXIMO,
                               "detalhe": "tamanho fora do limite; o fluxo foi descartado"})
            encerrar_com_erro(conn)
            return

        # Validação 2: os bytes recebidos precisam bater com o tamanho declarado
        conn.settimeout(TIMEOUT_LEITURA)
        dados, motivo = receber_exato(conn, declarado)
        recebido = len(dados)
        if recebido != declarado:
            if motivo == "fim":
                causa = "o cliente fechou o envio antes de completar"
            else:
                causa = f"nada mais chegou em {TIMEOUT_LEITURA:.0f} s"
            log(f"{cliente} msg {numero}: ERRO INCONSISTENTE declarado={declarado} recebido={recebido} ({causa})")
            enviar_json(conn, {"status": "erro", "codigo": "TAMANHO_INCONSISTENTE", "mensagem": numero,
                               "declarado": declarado, "recebido": recebido,
                               "detalhe": f"faltaram {declarado - recebido} bytes ({causa})"})
            encerrar_com_erro(conn)
            return

        # Validação 3: o conteúdo precisa ser texto UTF-8
        try:
            texto = dados.decode("utf-8")
        except UnicodeDecodeError:
            log(f"{cliente} msg {numero}: ERRO conteúdo não é UTF-8 ({recebido} bytes)")
            enviar_json(conn, {"status": "erro", "codigo": "CONTEUDO_INVALIDO", "mensagem": numero,
                               "declarado": declarado, "recebido": recebido})
            continue

        log(f"{cliente} msg {numero}: OK declarado={declarado} recebido={recebido} texto={texto!r}")
        enviar_json(conn, {"status": "ok", "mensagem": numero, "declarado": declarado,
                           "recebido": recebido, "texto": texto})


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as servidor:
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind((HOST, PORTA))
    servidor.listen(5)
    log(f"Servidor de framing aguardando em {HOST}:{PORTA} (máximo {TAMANHO_MAXIMO} bytes por mensagem)")
    while True:
        conn, addr = servidor.accept()
        with conn:
            log(f"Conexão de {addr[0]}:{addr[1]}")
            # Um cliente que cai no meio (RST, pipe quebrado) não pode derrubar o servidor
            try:
                atender(conn, addr)
            except OSError as erro:
                log(f"{addr[0]}:{addr[1]} conexão interrompida: {erro}")
