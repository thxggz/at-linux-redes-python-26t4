# Ex. 5 - Compara os IPs resolvidos pelo DNS (dnspython) com os IPs usados nas conexões dos traces do curl
# Uso: python3 compara_ips.py evidencias/trace_sem_redirect.txt evidencias/trace_com_redirect.txt

import sys
from analisa_traces import ler_trace
from resolucao_dns import resolver

if len(sys.argv) < 2:
    print("Uso: python3 compara_ips.py <trace1> [trace2 ...]")
    sys.exit(1)

conclusoes = []
for arquivo in sys.argv[1:]:
    requisicoes, ips_resolvidos_curl, falhas = ler_trace(arquivo)
    host = requisicoes[0]["host"]

    print(f"===== {arquivo} =====")
    print(f"Host do teste: {host}")
    registros = resolver(host)
    todos_dns = registros["A"] + registros["AAAA"]

    # 1. O curl e o dnspython receberam os mesmos IPs?
    print(f"IPs recebidos pelo curl ...: {sorted(ips_resolvidos_curl)}")
    print(f"IPs do dnspython (A+AAAA) .: {sorted(todos_dns)}")
    mesmos = set(ips_resolvidos_curl) == set(todos_dns)
    print(f"Mesmo conjunto de IPs? {'SIM' if mesmos else 'NÃO'}")

    # 2. Cada conexão usou um IP que o DNS devolveu?
    print("Conexões:")
    for req in requisicoes:
        ip = req["ip_remoto"]
        if ip in registros["A"]:
            origem = "registro A (IPv4)"
        elif ip in registros["AAAA"]:
            origem = "registro AAAA (IPv6)"
        else:
            origem = "NÃO está na resposta do DNS"
        print(f"  {req['metodo']} {req['host']}{req['caminho']} -> {ip} porta {req['porta_remota']} "
              f"(status {req['status']}) -> {origem}")

    # 3. Tentativas em IPv6 que falharam
    for falha in falhas:
        print(f"Falha registrada no trace: {falha}")

    portas = sorted(set(req["porta_remota"] for req in requisicoes), key=int)
    conclusoes.append(f"{arquivo}: {len(requisicoes)} requisição(ões), {len(portas)} conexão(ões) "
                      f"(portas {', '.join(portas)}), IPs usados: {sorted(set(r['ip_remoto'] for r in requisicoes))}, "
                      f"mesmos IPs no curl e no dnspython: {'sim' if mesmos else 'não'}, "
                      f"falhas IPv6: {len(falhas)}")
    print()

print("===== Resumo =====")
for linha in conclusoes:
    print(linha)
