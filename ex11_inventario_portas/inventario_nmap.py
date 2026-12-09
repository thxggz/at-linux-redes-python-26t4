# Ex. 11 - Inventário de portas do próprio host com python-nmap
# Para cada alvo: portas, estado, serviço e versão (nmap -sT -sV) e, para cada porta aberta,
# o processo dono do socket segundo o ss (correlação varredura x sistema).
# Uso: python inventario_nmap.py <alvo> [<alvo> ...] [--portas 1-10000]
# Só aceita endereços do próprio host (127.0.0.1 e os IPs de "hostname -I").

import argparse
import subprocess
import nmap

ARGUMENTOS = "-sT -sV"           # -sT: conexão TCP completa  -sV: identifica o serviço e a versão
PORTAS_ESPERADAS_NA_REDE = [22]  # única porta que deveria estar acessível pela interface de rede


def processos_da_porta(porta):
    # ss -H (sem cabeçalho) -t (TCP) -l (em escuta) -n (numérico) -p (processo), filtrado pela porta
    saida = subprocess.run(["ss", "-Htlnp", f"sport = :{porta}"], capture_output=True, text=True).stdout
    resultado = []
    for linha in saida.splitlines():
        colunas = linha.split()
        endereco = colunas[3]
        processo = colunas[5] if len(colunas) > 5 else "-"
        resultado.append(f"{endereco} {processo}")
    return resultado


parser = argparse.ArgumentParser()
parser.add_argument("alvos", nargs="+")
parser.add_argument("--portas", default="1-10000")
args = parser.parse_args()

meus_ips = ["127.0.0.1"] + subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()
scanner = nmap.PortScanner()

for alvo in args.alvos:
    print(f"\n===== Alvo {alvo} =====")
    if alvo not in meus_ips:
        print(f"Recusado: {alvo} não é deste host (permitidos: {', '.join(meus_ips)})")
        continue
    scanner.scan(hosts=alvo, ports=args.portas, arguments=ARGUMENTOS)
    print(f"Comando: {scanner.command_line()}")
    print(f"Tempo: {scanner.scanstats()['elapsed']} s")
    if alvo not in scanner.all_hosts():
        print("Host não respondeu.")
        continue

    portas = scanner[alvo]["tcp"] if "tcp" in scanner[alvo].all_protocols() else {}
    print(f"Host {alvo}: {scanner[alvo].state()} | faixa {args.portas} | portas listadas pelo nmap: {len(portas)} "
          f"(as que não aparecem estão fechadas)")
    print(f"{'porta':<7}{'estado':<9}{'serviço':<10}{'produto / versão'}")
    for porta in sorted(portas):
        info = portas[porta]
        versao = f"{info['product']} {info['version']} {info['extrainfo']}".strip()
        print(f"{porta:<7}{info['state']:<9}{info['name']:<10}{versao}")

    print("Correlação com o sistema (ss -tlnp):")
    for porta in sorted(portas):
        if portas[porta]["state"] != "open":
            continue
        for linha in processos_da_porta(porta):
            print(f"  {porta}/tcp -> {linha}")
        if alvo != "127.0.0.1" and porta not in PORTAS_ESPERADAS_NA_REDE:
            print(f"  ALERTA DE EXPOSIÇÃO: porta {porta} ({portas[porta]['name']}) acessível por {alvo}, "
                  f"fora da lista esperada {PORTAS_ESPERADAS_NA_REDE}")
