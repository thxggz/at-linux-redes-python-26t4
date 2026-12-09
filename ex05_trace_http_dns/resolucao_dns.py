# Ex. 5 - Resolução DNS do domínio usado no teste, com dnspython (registros A = IPv4 e AAAA = IPv6)
# Uso: python3 resolucao_dns.py [dominio]

import sys
import dns.resolver

DOMINIO = "www.wikipedia.org"


def resolver(dominio):
    registros = {"A": [], "AAAA": []}
    for tipo in ("A", "AAAA"):
        try:
            resposta = dns.resolver.resolve(dominio, tipo)
            registros[tipo] = [ip.to_text() for ip in resposta]
            # canonical_name mostra o nome final quando o domínio é um apelido (CNAME)
            print(f"Registro {tipo}: {registros[tipo]} (nome canônico: {resposta.canonical_name}, TTL {resposta.rrset.ttl} s)")
        except Exception as e:
            print(f"Sem registro {tipo}: {e}")
    return registros


if __name__ == "__main__":
    dominio = sys.argv[1] if len(sys.argv) > 1 else DOMINIO
    print(f"Servidor DNS usado: {dns.resolver.Resolver().nameservers}")
    print(f"Resolvendo {dominio}")
    resolver(dominio)
