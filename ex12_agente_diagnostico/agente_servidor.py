# Ex. 12 - Agente de diagnóstico de rede (servidor TCP)
# Recebe uma requisição JSON (framing do Ex. 7), valida, coleta o diagnóstico e devolve um relatório JSON.
#
# Requisição: {"comando": "diagnostico", "dominio": "example.org", "portas": "20-1024"}
# Proteções: lista de IPs permitidos, validação de cada parâmetro, requisição de no máximo 4096 bytes,
# timeout de leitura, varredura só no 127.0.0.1 e no máximo 1024 portas, captura de no máximo 5 s,
# comandos do sistema sem shell, cada coleta isolada (uma falha não derruba as outras)
# e encerramento limpo com SIGTERM/Ctrl+C (o socket de escuta é fechado).
#
# Uso (como root, por causa da captura): python agente_servidor.py [--porta 9500] [--permitidos 127.0.0.1,IP]

import argparse
import json
import signal
import socket
import string
import time
from datetime import datetime

import coletores
from protocolo import enviar_mensagem, receber_mensagem

HOST = "0.0.0.0"
TAMANHO_MAX_REQUISICAO = 4096   # bytes
TIMEOUT_LEITURA = 5             # segundos, no total, esperando a requisição completa
MAX_PORTAS = 1024               # tamanho máximo da faixa da varredura
CAMPOS_PERMITIDOS = ["comando", "dominio", "portas"]
COMANDOS_PERMITIDOS = ["diagnostico"]
CARACTERES_DOMINIO = string.ascii_lowercase + string.digits + "-"


def log(texto):
    hora = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{hora}] {texto}", flush=True)


# ---------------- Validação ----------------

def dominio_valido(dominio):
    # Até 253 caracteres; cada parte entre pontos com 1 a 63 letras, números ou hífen (sem começar/terminar com hífen)
    if not 1 <= len(dominio) <= 253:
        return False
    for parte in dominio.split("."):
        if not 1 <= len(parte) <= 63 or parte.startswith("-") or parte.endswith("-"):
            return False
        for caractere in parte:
            if caractere not in CARACTERES_DOMINIO:
                return False
    return True


def ler_faixa(texto):
    # "20-1024" -> (20, 1024); "80" -> (80, 80); inválido -> None
    if not isinstance(texto, str):
        return None
    inicio, _, fim = texto.partition("-")
    if fim == "":
        fim = inicio
    # isascii + isdecimal: só dígitos 0-9 (isdigit aceitaria "²", que o int() não converte)
    if not (inicio.isascii() and inicio.isdecimal() and fim.isascii() and fim.isdecimal()):
        return None
    inicio, fim = int(inicio), int(fim)
    if not 1 <= inicio <= fim <= 65535:
        return None
    return inicio, fim


def validar(pedido):
    # Devolve (mensagem de erro, None) ou (None, parâmetros validados)
    if not isinstance(pedido, dict):
        return "a requisição deve ser um objeto JSON", None
    extras = [campo for campo in pedido if campo not in CAMPOS_PERMITIDOS]
    if extras:
        return f"campos não permitidos: {extras} (permitidos: {CAMPOS_PERMITIDOS})", None
    comando = pedido.get("comando")
    if comando not in COMANDOS_PERMITIDOS:
        return f"comando {comando!r} não permitido (permitidos: {COMANDOS_PERMITIDOS})", None
    dominio = pedido.get("dominio", "example.org")
    if not isinstance(dominio, str) or not dominio_valido(dominio.lower()):
        return f"domínio inválido: {dominio!r}", None
    faixa = ler_faixa(pedido.get("portas", "20-1024"))
    if faixa is None:
        return f"faixa de portas inválida: {pedido.get('portas')!r} (use 'inicio-fim' entre 1 e 65535)", None
    if faixa[1] - faixa[0] + 1 > MAX_PORTAS:
        return f"faixa de portas grande demais: {faixa[1] - faixa[0] + 1} portas (máximo {MAX_PORTAS})", None
    return None, {"comando": comando, "dominio": dominio.lower(), "portas": faixa}


# ---------------- Coleta ----------------

def coletar(nome, funcao, *argumentos):
    # Cada coleta roda isolada: se falhar, o relatório registra o erro e as outras continuam
    try:
        return funcao(*argumentos)
    except Exception as e:
        log(f"  coleta '{nome}' falhou: {type(e).__name__}: {e}")
        return {"erro": f"{type(e).__name__}: {e}"}


def gerar_relatorio(parametros, porta_agente):
    inicio = time.time()
    sniffer = coletar("captura", coletores.iniciar_captura)
    relatorio = {
        "hostname": coletar("hostname", coletores.hostname),
        "enderecos": coletar("enderecos", coletores.enderecos),
        "rota_padrao": coletar("rota_padrao", coletores.rota_padrao),
    }
    relatorio["portas_em_escuta"] = coletar("portas_em_escuta", coletores.portas_em_escuta)
    relatorio["testes_tcp_locais"] = coletar("testes_tcp_locais", coletores.testes_tcp_locais,
                                             relatorio["portas_em_escuta"], porta_agente)
    relatorio["dns"] = coletar("dns", coletores.consultar_dns, parametros["dominio"])
    relatorio["varredura"] = coletar("varredura", coletores.varredura, *parametros["portas"])
    if isinstance(sniffer, dict):    # a captura nem chegou a iniciar
        relatorio["captura"] = sniffer
    else:
        relatorio["captura"] = coletar("captura", coletores.resumo_captura, sniffer)
    relatorio["tempo_coleta_s"] = round(time.time() - inicio, 2)
    return relatorio


# ---------------- Atendimento ----------------

def responder_erro(conn, codigo, detalhe):
    log(f"  ERRO {codigo}: {detalhe}")
    enviar_mensagem(conn, {"status": "erro", "codigo": codigo, "detalhe": detalhe})


def fechar(conn):
    # Envia FIN e descarta o que o cliente ainda mandar; assim a resposta não se perde com um RST.
    # O descarte tem limite (2 s e 64 KB) para um cliente que continua enviando não prender o agente.
    try:
        conn.shutdown(socket.SHUT_WR)
        limite = time.monotonic() + 2
        descartados = 0
        while descartados < 65536:
            restante = limite - time.monotonic()
            if restante <= 0:
                break
            conn.settimeout(restante)
            pedaco = conn.recv(4096)
            if not pedaco:
                break
            descartados += len(pedaco)
    except OSError:
        pass


def atender(conn, endereco, permitidos, porta_agente):
    ip = endereco[0]
    conn.settimeout(TIMEOUT_LEITURA)
    if ip not in permitidos:
        responder_erro(conn, "IP_NAO_PERMITIDO", f"{ip} não está na lista de clientes permitidos")
        return
    try:
        dados = receber_mensagem(conn, TAMANHO_MAX_REQUISICAO, TIMEOUT_LEITURA)
    except socket.timeout:
        responder_erro(conn, "TIMEOUT", f"requisição não chegou completa em {TIMEOUT_LEITURA} s")
        return
    except ValueError as e:
        responder_erro(conn, "REQUISICAO_INVALIDA", str(e))
        return
    if dados is None:
        log("  cliente fechou a conexão sem enviar requisição")
        return
    try:
        pedido = json.loads(dados.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        responder_erro(conn, "JSON_INVALIDO", "o corpo da requisição não é um JSON válido")
        return
    log(f"  requisição ({len(dados)} bytes): {pedido}")
    erro, parametros = validar(pedido)
    if erro:
        responder_erro(conn, "PARAMETRO_INVALIDO", erro)
        return

    log(f"  válida: domínio={parametros['dominio']} portas={parametros['portas'][0]}-{parametros['portas'][1]}; coletando...")
    relatorio = gerar_relatorio(parametros, porta_agente)
    resposta = {"status": "ok",
                "gerado_em": datetime.now().isoformat(timespec="seconds"),
                "cliente": ip,
                "parametros": {"comando": parametros["comando"], "dominio": parametros["dominio"],
                               "portas": f"{parametros['portas'][0]}-{parametros['portas'][1]}"},
                "limites": {"varredura_alvo": coletores.ALVO_VARREDURA, "varredura_max_portas": MAX_PORTAS,
                            "captura_max_segundos": coletores.TEMPO_CAPTURA,
                            "captura_max_pacotes": coletores.MAX_PACOTES,
                            "timeout_leitura_s": TIMEOUT_LEITURA},
                "relatorio": relatorio}
    tamanho = enviar_mensagem(conn, resposta)
    log(f"  relatório enviado ({tamanho} bytes, coleta em {relatorio['tempo_coleta_s']} s)")


def ao_receber_sinal(numero, quadro):
    raise SystemExit(f"sinal {signal.Signals(numero).name}")


parser = argparse.ArgumentParser()
parser.add_argument("--porta", type=int, default=9500)
parser.add_argument("--permitidos", default="127.0.0.1", help="IPs de clientes aceitos, separados por vírgula")
args = parser.parse_args()
permitidos = args.permitidos.split(",")

signal.signal(signal.SIGTERM, ao_receber_sinal)
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as servidor:
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind((HOST, args.porta))
    servidor.listen(5)
    log(f"Agente aguardando em {HOST}:{args.porta} | clientes permitidos: {permitidos}")
    try:
        while True:
            conn, endereco = servidor.accept()
            log(f"Conexão de {endereco[0]}:{endereco[1]}")
            with conn:
                try:
                    atender(conn, endereco, permitidos, args.porta)
                except OSError as e:
                    log(f"  falha de rede com o cliente: {e}")
                except Exception as e:
                    # Qualquer erro inesperado fica no log, mas o agente continua atendendo
                    log(f"  erro inesperado ao atender: {type(e).__name__}: {e}")
                fechar(conn)
            log(f"Conexão com {endereco[0]}:{endereco[1]} fechada")
    except (KeyboardInterrupt, SystemExit) as motivo:
        log(f"Encerrando ({motivo or 'Ctrl+C'})")
log("Socket de escuta fechado. Agente encerrado.")
