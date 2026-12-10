# AT - Linux com Redes e Python (26T4)

Aluno: Henrique Amaral
Professor: LP Maia
Repositório: https://github.com/thxggz/at-linux-redes-python-26t4

Cada exercício está em uma pasta própria, com os scripts e uma pasta `evidencias/` com a saída real das execuções. As respostas, os resultados e as conclusões estão no `RELATORIO.md`.

## Estrutura

```
ex01_runbook_conectividade/   Ex. 1  - runbook de conectividade (RUNBOOK.md) e o script que executa as etapas
ex02_rotas/                   Ex. 2  - alteração controlada de rotas com rollback
ex03_identidade_host/         Ex. 3  - hostname temporário, override no /etc/hosts e evidências de DHCP
ex04_telnet_tcp/              Ex. 4  - sessão telnet manual e estado do socket (ss, netstat, lsof)
ex05_trace_http_dns/          Ex. 5  - traces do curl, parser em Python, dnspython e comparação dos IPs
ex06_ssh/                     Ex. 6  - validação do SSH, comando remoto e alteração reversível do sshd_config
ex07_tcp_framing/             Ex. 7  - cliente/servidor TCP com prefixo de tamanho, captura e analisador
ex08_udp_ack/                 Ex. 8  - cliente/servidor UDP com ID, ACK, timeout e retransmissão limitada
ex09_http_instrumentado/      Ex. 9  - servidor HTTP em socket com log estruturado, captura e análise
ex10_captura_pacotes/         Ex. 10 - captura com Scapy e análise de pares, repetições e anomalia
ex11_inventario_portas/       Ex. 11 - inventário com python-nmap, correlação e mitigação de exposição
ex12_agente_diagnostico/      Ex. 12 - agente de diagnóstico em socket TCP com cliente remoto
setup/                        instalação das ferramentas e do ambiente virtual
requirements.txt              bibliotecas Python (dnspython, scapy, python-nmap, psutil)
RELATORIO.md                  respostas, resultados e conclusões de cada exercício
```

## Ambiente

Tudo foi executado no Ubuntu 26.04 rodando no WSL2 (Windows 11), com Python 3.14. O WSL está em modo NAT: a `eth0` do Linux é a 172.20.146.107/20 e o gateway 172.20.144.1 é o próprio Windows.

Instalação (ferramentas do sistema + venv com as bibliotecas):

```
sudo bash setup/instalar_dependencias.sh
```

Instala `telnet`, `nmap`, `dnsutils` (dig), `net-tools` (netstat), `openssh-server` e cria o `venv/` com o `requirements.txt`.

Os scripts foram executados como root (`sudo`), porque alteram rotas, hostname, `/etc/hosts` e `sshd_config` (sempre com rollback) e porque a captura com Scapy precisa de root. Os programas que usam bibliotecas de fora rodam com o Python do venv (`../venv/bin/python`); os que só usam a biblioteca padrão rodam com `python3`.

## Como executar

Cada exercício tem um script que roda tudo em sequência e grava as evidências:

```
sudo bash ex01_runbook_conectividade/executar_runbook.sh
sudo bash ex02_rotas/alterar_rota.sh
sudo bash ex03_identidade_host/hostname_temporario.sh
sudo bash ex03_identidade_host/override_hosts.sh
sudo bash ex03_identidade_host/evidencias_dhcp.sh
sudo bash ex04_telnet_tcp/sessao_telnet.sh
bash ex05_trace_http_dns/rodar_ex05.sh
sudo bash ex06_ssh/rodar_ex06.sh
sudo bash ex07_tcp_framing/rodar_ex07.sh
bash ex08_udp_ack/rodar_ex08.sh
sudo bash ex09_http_instrumentado/rodar_ex09.sh
sudo bash ex10_captura_pacotes/rodar_ex10.sh
sudo bash ex11_inventario_portas/rodar_ex11.sh
sudo bash ex12_agente_diagnostico/rodar_ex12.sh
```

O Ex. 4 é interativo: o script abre o telnet e a requisição HTTP é enviada à mão na sessão (as instruções aparecem na tela); enquanto isso, ele registra o socket com ss, netstat e lsof.

Os Ex. 3 (lease do Windows), 6 (cliente SSH), 11 (acesso de outra máquina) e 12 (cliente remoto) também usam programas do Windows chamados de dentro do WSL (`ipconfig.exe`, `powershell.exe`, `ssh.exe`, `curl.exe` e o `python.exe` do Windows).

Também dá para rodar as partes separadamente, em terminais diferentes (exemplos a partir da pasta de cada exercício):

```
# Ex. 7
python3 servidor_framing.py                       # terminal 1
sudo ../venv/bin/python captura_framing.py 20     # terminal 2
python3 cliente_framing.py [normal|maior|menor]   # terminal 3
../venv/bin/python analisa_framing.py             # depois da captura

# Ex. 8
python3 servidor_udp.py --perder 3 --perder-ack 4
python3 cliente_udp.py --mensagens 5 --timeout 1.0 --tentativas 3

# Ex. 9
python3 servidor_http.py
sudo ../venv/bin/python captura_http.py 20
python3 gerar_requisicoes.py
python3 analisa_logs.py
../venv/bin/python coerencia.py

# Ex. 10
sudo ../venv/bin/python captura_analise.py 30     # e, durante a captura: bash gerar_trafego.sh

# Ex. 11
sudo ../venv/bin/python inventario_nmap.py 127.0.0.1 <ip_da_eth0> [--portas 1-10000]

# Ex. 12
sudo ../venv/bin/python agente_servidor.py --permitidos 127.0.0.1,<ip_do_gateway_do_wsl>   # o Windows chega com o IP do gateway (172.20.144.1)
python agente_cliente.py <ip_do_agente> --dominio example.org --portas 20-1024
python3 testes_invalidos.py
```
