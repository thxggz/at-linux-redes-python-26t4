# AT - Linux com Redes e Python (26T4)

Aluno: Henrique Amaral
Professor: LP Maia
Repositório com os códigos e as evidências: https://github.com/thxggz/at-linux-redes-python-26t4

## Ambiente

Executei tudo no Ubuntu rodando dentro do WSL2 no meu notebook, conectado na rede de casa. Cada exercício tem uma pasta com os scripts e uma pasta `evidencias/` com a saída real das execuções (os horários das evidências são do dia 09/12/2026).

| Item | Configuração |
|---|---|
| Sistema | Ubuntu 26.04 LTS no WSL2 (Windows 11), hostname `KIKIN-NOTEBOOK` |
| Python | 3.14.4, com dnspython 2.9.2, scapy 2.8.0, python-nmap 0.7.1 e psutil 7.2.2 no venv do projeto |
| Ferramentas | telnet, curl, dig, ss, netstat, lsof, nmap, OpenSSH 10.2 |
| Rede do WSL | eth0 172.20.146.107/20, MTU 1280, gateway 172.20.144.1 (o adaptador virtual do Windows), NAT |
| DNS do WSL | 10.255.255.254, um endereço que o WSL coloca no `lo` e que repassa as consultas para o Windows |
| Rede de casa | o Windows é o 192.168.0.12 (Wi-Fi) e o roteador é o 192.168.0.1 |

Toda alteração no sistema (rota, hostname, `/etc/hosts`, `sshd_config`, serviço exposto) foi revertida no próprio script, e a reversão também está nas evidências.

O WSL foi reiniciado algumas vezes entre as execuções (os Ex. 2, 4, 5 a 9 e 12, o override do `/etc/hosts` e as evidências de DHCP do Ex. 3 foram rodados de novo no fim do dia, depois de ajustes nos scripts). A cada boot da máquina virtual do WSL o MAC e o link-local da eth0 mudam, e os PIDs dos serviços também. O IPv4 172.20.146.107 e o gateway continuaram os mesmos.

## Exercício 1 - Runbook de conectividade

Arquivos: `ex01_runbook_conectividade/RUNBOOK.md` e `executar_runbook.sh`. Evidência: `evidencias/execucao_runbook.txt`.

Montei o runbook na mesma ordem que o professor usa em aula para diagnosticar: primeiro o próprio host, depois o gateway, depois a saída para fora só com IP e por último o DNS e o acesso por nome. Assim, quando uma etapa falha, as anteriores já mostram o que está funcionando. São 12 etapas, e cada uma tem objetivo, comando Linux, evidência esperada e critério de PASSOU/FALHOU (todas descritas no `RUNBOOK.md`):

| Item pedido | Etapas |
|---|---|
| Hostname | 1 (hostname definido e resolvido localmente) |
| IPv4 | 2 (eth0 UP com IPv4), 3 (pilha TCP/IP local), 8 (8.8.8.8 só com IP) |
| IPv6 | 4 (IPv6 local: `::1` e link-local), 5 (IPv6 global e rota default IPv6) |
| Rota default | 6 (exatamente uma rota default), 7 (gateway alcançável) |
| DNS | 9 (servidor configurado), 10 (registros A/AAAA), 11 (acesso HTTP por nome) |
| Portas TCP em escuta | 12 (só as portas esperadas: 22 e 53) |

O script `executar_runbook.sh` executa as etapas no host, mostra o comando, a saída real e o resultado de cada critério.

Resultado: **11 etapas passaram e 1 falhou**.

| Etapa | Resultado | Evidência real |
|---|---|---|
| 1 Hostname | PASSOU | `KIKIN-NOTEBOOK`, resolvido para 127.0.1.1 pelo `/etc/hosts` |
| 2 IPv4 | PASSOU | eth0 UP, `inet 172.20.146.107/20`, MTU 1280 |
| 3 Pilha local | PASSOU | ping em 127.0.0.1 e no próprio 172.20.146.107 com 0% de perda |
| 4 IPv6 local | PASSOU | `::1` no lo e `fe80::.../64 scope link` na eth0 |
| 5 IPv6 global | **FALHOU** | sem endereço global, sem rota default IPv6, `Network is unreachable` |
| 6 e 7 Rota e gateway | PASSOU | `default via 172.20.144.1 dev eth0`; gateway com MAC `REACHABLE` no ARP |
| 8 IP externo | PASSOU | 8.8.8.8 com 0% de perda, ~22 ms |
| 9 Servidor DNS | PASSOU | `nameserver 10.255.255.254` no `/etc/resolv.conf` |
| 10 e 11 DNS e acesso | PASSOU | A 172.66.157.237 e 104.20.26.136; HTTP 200 vindo de 172.66.157.237 |
| 12 Portas | PASSOU | 22 (SSH) e 53 (DNS local) |

Interpretação técnica:

- O IPv4 funciona de ponta a ponta: a rota default leva até a internet (etapa 8) e DNS, rota e TCP funcionam juntos (etapa 11, o curl conectou num dos IPs do registro A).
- O gateway não responde ao ping porque o firewall do Windows descarta ICMP, mas o MAC dele está no ARP como `REACHABLE` e o tráfego passa por ele. "Não responde ping" não quer dizer "fora do ar", por isso o critério da etapa 7 aceita o ARP.
- O IPv6 está habilitado só localmente. O WSL em NAT não entrega IPv6 global nem rota default IPv6, então o kernel nem tenta enviar (`Network is unreachable`). O DNS devolve AAAA, mas o host só consegue usar os registros A. O mesmo efeito aparece no Ex. 5. O IPv6 é um ramo separado no runbook: a falha da etapa 5 não impede as etapas de IPv4 seguintes.
- As portas em escuta são só as esperadas: 53 em endereços de loopback (não exposta) e 22 em todas as interfaces.

## Exercício 2 - Alteração controlada de rotas

Arquivo: `ex02_rotas/alterar_rota.sh`. Evidências: `evidencias/rotas_antes.txt`, `rotas_com_rota_manual.txt`, `rotas_depois.txt` e `alteracao_rota.txt`.

Tabela registrada com `ip route` antes da alteração:

```
default via 172.20.144.1 dev eth0 proto kernel
172.20.144.0/20 dev eth0 proto kernel scope link src 172.20.146.107
```

- Rota default: `default via 172.20.144.1 dev eth0`, ou seja, tudo que não tem rota mais específica vai para o gateway pela eth0.
- Interface: `eth0` é a única interface com rotas (o `lo` só aparece na tabela `local`, que o script também mostra).
- Rota específica: `172.20.144.0/20 dev eth0 scope link`, a rede local, que é alcançada direto, sem gateway.

Alteração: adicionei `ip route add 203.0.113.10/32 dev eth0 scope link`, uma rota para um único IP dizendo que ele está "na rede local". O efeito aparece no `ip route get`:

| Destino | Antes | Com a rota manual | Depois da remoção |
|---|---|---|---|
| 203.0.113.10 | `via 172.20.144.1 dev eth0` | `dev eth0` (sem gateway) | `via 172.20.144.1 dev eth0` |
| 203.0.113.11 | `via 172.20.144.1 dev eth0` | `via 172.20.144.1 dev eth0` | `via 172.20.144.1 dev eth0` |

O script roda o `ip route get` para os dois IPs nas três situações. O vizinho .11 não mudou em nenhuma delas, o que mostra que a alteração ficou restrita a um IP. Com a rota ativa, um ping para o .10 fez o kernel procurar o MAC desse IP direto na eth0, e o `ip neigh` mostrou `203.0.113.10 dev eth0 INCOMPLETE`: a prova de que a rota foi usada. Depois removi a rota e o `diff` entre a tabela inicial e a final deu vazio ("Tabela de rotas IGUAL ao estado original").

Justificativa:

- **Por que restrita:** é um /32 (um único endereço) dentro do 203.0.113.0/24, uma faixa reservada para documentação (RFC 5737) que ninguém usa na internet. Não mexe na rota default nem na rede local, então não tem como derrubar a conectividade do host. Também é temporária: o `ip route` altera só a memória do kernel, nada é gravado em arquivo. O script também confere se está rodando como root e se a rota foi mesmo adicionada antes de seguir.
- **Como o rollback foi planejado:** antes de alterar, o script grava a tabela original e confere se a rota ainda não existe. Um `trap ... EXIT` remove a rota mesmo se o script falhar no meio. No final, o `diff` com a tabela original comprova o retorno.

## Exercício 3 - Identidade do host e DHCP

Arquivos: `ex03_identidade_host/hostname_temporario.sh`, `override_hosts.sh` e `evidencias_dhcp.sh`. Evidências na pasta `evidencias/` com os mesmos nomes.

**Hostname temporário.** Troquei o nome com `hostname at-redes-lab`, que altera só o nome no kernel. Antes: `KIKIN-NOTEBOOK`. Depois: o `hostname` mostra `at-redes-lab` e o `hostnamectl` mostra `Transient hostname: at-redes-lab` com o `Static hostname: KIKIN-NOTEBOOK` intacto, porque o `/etc/hostname` não foi alterado. O novo nome não é resolvido (`getent` falha), já que não existe no `/etc/hosts`. No final o script volta para `KIKIN-NOTEBOOK` (também por `trap`).

**Override no /etc/hosts.** O `/etc/nsswitch.conf` tem `hosts: files dns`, então o `/etc/hosts` é consultado antes do DNS. Fiz backup, acrescentei `127.0.0.1 example.org`, e:

| Consulta | Antes | Com o override |
|---|---|---|
| `getent ahostsv4 example.org` | 172.66.157.237 e 104.20.26.136 | 127.0.0.1 |
| `ping example.org` | 172.66.157.237, ~24 ms | 127.0.0.1 (localhost), 0,070 ms |
| `dig +short example.org A` | IPs reais | 104.20.26.136 e 172.66.157.237: o dig pergunta direto ao DNS e ignora o `/etc/hosts`, então o override só vale para este host |

Antes de alterar, o script guardou o `sha256sum` do `/etc/hosts`. Depois restaurou o backup, mostrou as últimas linhas do arquivo (sem a linha do override) e comparou o hash: igual ao de antes do override (`db7b70cc...`). Só então o backup foi apagado, e o `getent` e o `ping` voltaram aos IPs reais.

**DHCP.** O Linux do WSL não usa DHCP: o endereço da eth0 aparece com `valid_lft forever` (endereço fixo), a rota default é `proto kernel` (uma rota aprendida por DHCP seria `proto dhcp`), nenhuma interface é gerenciada pelo `networkctl`, não há cliente DHCP rodando nem lease ou mensagem de DHCP no log, e um DHCPDISCOVER em broadcast (nmap `broadcast-dhcp-discover`) não recebeu oferta. Quem configura a eth0 é o próprio WSL. Por isso peguei a lease real do Windows, que recebe a configuração do roteador de casa, como o professor mostrou em aula com o `ipconfig /all`. A duração da lease e os tempos de renovação vieram do registro do Windows, onde o cliente DHCP guarda esses valores:

| Parâmetro entregue pelo DHCP (IPv4) | Valor |
|---|---|
| Endereço IPv4 e máscara | 192.168.0.12 / 255.255.255.0 |
| Gateway padrão | 192.168.0.1 |
| Servidor DHCP | 192.168.0.1 |
| Servidores DNS | 181.213.132.2 e 181.213.132.3 |
| Sufixo DNS | `home` |
| Duração da lease | 3600 s (1 h) |
| Renovação | última às 20:53:04; T1 (50%) às 21:23:04, T2 (87,5%) às 21:45:34, expira às 21:53:04 |

Além do IP, o DHCP entrega a máscara (o que é rede local), o gateway (por onde sair), os servidores DNS (como resolver nomes), o sufixo de domínio e a duração da lease (quando renovar). A lease é de 1 h e o Windows renova na metade (T1), por isso a expiração vai andando: o `ipconfig` ainda mostra `Concessão Obtida 18:53:04`, a hora em que a concessão foi obtida pela primeira vez nesta conexão, mas a expiração já é 21:53:03, uma hora depois da última renovação (20:53:04).

O roteador também atende IPv6. O primeiro par "Concessão Obtida/Expira" do `ipconfig` vem logo depois do primeiro dos dois endereços IPv6 globais (ocultados na evidência), então é a lease DHCPv6 desse endereço. Os dois servidores DNS IPv6 (2804:14d:1:0:181:213:132:2 e :3) vêm do roteador por DHCPv6 ou anúncio de roteador. O gateway IPv6 (o link-local `fe80::` do roteador, ocultado na evidência porque contém o MAC do roteador) **não** vem do DHCP: em IPv6 a rota default é aprendida pelo Router Advertisement (NDP) que o roteador envia.

Impacto da ausência:

- **Sem gateway**, o host só fala com a própria rede local. Qualquer destino fora dela falha na hora com `Network is unreachable`, porque não existe rota. Vi exatamente isso com o IPv6 no meu host: sem rota default IPv6, o `ping -6` falhou na etapa 5 do Ex. 1 e o curl, no Ex. 5, registrou `Immediate connect fail ... Network is unreachable` para o AAAA e só funcionou porque voltou para o IPv4.
- **Sem DNS**, a rede funciona (o `ping 8.8.8.8` responde), mas nenhum nome é resolvido, então navegador e `apt` param de funcionar. Para o usuário parece que "a internet caiu". O runbook do Ex. 1 separa os dois casos: a etapa 8 testa só IP e as etapas 10 e 11 testam por nome.

## Exercício 4 - Inspeção manual de serviço TCP com telnet

Arquivo: `ex04_telnet_tcp/sessao_telnet.sh`. Evidências: `evidencias/sessao_telnet.txt` e `estado_socket.txt`.

Usei o mesmo serviço da aula, o HTTP público de example.org na porta 80. O example.org é um domínio reservado pela IANA para exemplos e documentação (RFC 2606), e a sessão fez um único GET da página inicial, o mesmo que abrir o site no navegador. O `sessao_telnet.sh` abre o `telnet example.org 80` no terminal, grava a sessão com o `script` e, em segundo plano, espera a resposta do servidor aparecer para inspecionar o socket com a sessão ainda aberta. A requisição foi enviada por mim na sessão do telnet. Como o example.org derruba a conexão se a requisição completa não chegar em 15 s, deixei as duas linhas copiadas e colei logo depois do `Connected`, seguidas da linha em branco. As duas linhas vazias antes do GET são Enters a mais que chegaram antes da requisição, e o HTTP/1.1 manda o servidor ignorar linhas vazias antes da linha de requisição:

```
Trying 104.20.26.136...
Connected to example.org.
Escape character is '^]'.


GET / HTTP/1.1
Host: example.org

HTTP/1.1 200 OK
Date: Thu, 10 Dec 2026 00:24:22 GMT
Content-Type: text/html; charset=utf-8
Transfer-Encoding: chunked
Connection: keep-alive
Server: cloudflare
(... demais headers e o HTML da página "Example Domain" ...)
Connection closed by foreign host.
```

- Conexão estabelecida: `Connected to example.org` (104.20.26.136).
- Dados enviados: a linha `GET / HTTP/1.1`, o header `Host` e a linha em branco.
- Resposta recebida: `HTTP/1.1 200 OK` do servidor `cloudflare`, com o HTML da página "Example Domain".

Estado do socket durante a sessão:

| Ferramenta | Saída |
|---|---|
| `ss -tanp` | `ESTAB 172.20.146.107:48630 104.20.26.136:80 users:(("telnet",pid=4830,fd=3))` |
| `netstat -tnp` | `172.20.146.107:48630 104.20.26.136:80 ESTABLISHED 4830/telnet` |
| `lsof -a -p 4830 -iTCP` | `telnet 4830 root 3u IPv4 ... TCP 172.20.146.107:48630->104.20.26.136:80 (ESTABLISHED)` |

O script identifica o socket da sessão pela porta local que o kernel escolheu para o telnet (48630), assim outras conexões na porta 80 não entram na evidência.

Relação entre a sessão e o estado do host: a sessão é um único socket TCP do processo `telnet` (pid 4830, descritor 3). O lado local usa o IP da eth0 e uma porta efêmera (48630) escolhida pelo kernel; o lado remoto é a porta 80 de um dos IPs do registro A de example.org (os mesmos IPs do Ex. 1). A resposta veio com `Connection: keep-alive`, então o servidor deixou a conexão aberta esperando outra requisição. Como nada mais chegou, cerca de 15 s depois da resposta (a resposta é das 21:24:22 e a sessão terminou às 21:24:37) ele fechou a conexão, e o telnet mostrou `Connection closed by foreign host` e terminou. Depois disso o `ss` não encontra mais nenhum socket na porta 48630 e não há processo telnet. Quem fecha a conexão primeiro é quem fica em `TIME-WAIT`; aqui foi o servidor, então o TIME-WAIT ficou do lado dele e o socket do host foi liberado assim que o fechamento terminou.

## Exercício 5 - Trace HTTP e comparação com DNS

Arquivos: `ex05_trace_http_dns/gerar_traces.sh`, `analisa_traces.py`, `resolucao_dns.py`, `compara_ips.py` e `rodar_ex05.sh`. Evidências: os dois traces e as saídas `saida_*.txt` em `evidencias/`.

Gerei dois traces com `curl --trace-ascii` para `http://www.wikipedia.org/`, mudando uma única condição: o `trace_sem_redirect.txt` não segue o redirecionamento e o `trace_com_redirect.txt` segue (`-L`).

O `analisa_traces.py` é o meu parser: lê o trace linha por linha, separa os blocos `=> Send header` (requisição) e `<= Recv header` (resposta) e usa as linhas de informação do curl (`IPv4:`, `IPv6:`, `Established connection ... (IP port N)`) para saber os IPs recebidos e o IP remoto de cada conexão. Dos headers da requisição extrai `Host`, `User-Agent` (`curl/8.18.0`) e `Accept` (`*/*`).

O servidor devolve no trace o IP público da minha casa (`x-client-ip`) e a localização (cookie `GeoIP`). Como o repositório é público, o `gerar_traces.sh` oculta esses dois valores nos traces antes da análise (as linhas ficam marcadas como ocultadas).

| Trace | Requisição | Status | IP remoto | Headers principais |
|---|---|---|---|---|
| sem redirect | GET www.wikipedia.org / (HTTP/1.1) | 301 | 195.200.68.224:80 | `location: https://www.wikipedia.org/`, `server: HAProxy` |
| com redirect | GET www.wikipedia.org / (HTTP/1.1) | 301 | 195.200.68.224:80 | os mesmos do anterior |
| com redirect | GET www.wikipedia.org / (HTTP/2) | 200 | 195.200.68.224:443 | `server: ATS/9.2.16`, `content-type: text/html`, `content-length: 119792` |

O `resolucao_dns.py` resolve o domínio com o dnspython: A `195.200.68.224` e AAAA `2a02:ec80:700:ed1a::1`, com nome canônico `dyna.wikimedia.org`. O `compara_ips.py` junta os dois:

- O conjunto de IPs que o curl recebeu é **igual** ao do dnspython nos dois traces (o mesmo A e o mesmo AAAA).
- Todas as conexões usaram o IP do registro A. O curl também tentou o AAAA, e essa tentativa falhou na hora com `Network is unreachable` (o host não tem rota IPv6, como no Ex. 1); a conexão foi feita pelo IPv4.
- Seguir o redirecionamento não mudou o IP: o mesmo endereço atende as portas 80 e 443. O que muda é o protocolo (HTTP/1.1 em texto e depois HTTP/2 com TLS) e o software que responde (o HAProxy redireciona e o ATS entrega a página).
- O nome canônico `dyna.wikimedia.org` indica que a Wikimedia escolhe o IP conforme a região de quem pergunta (o cookie `GeoIP=BR:...` da resposta aponta na mesma direção). Por isso rodei a resolução e os traces juntos: o `compara_ips.py` resolve o nome de novo na hora em que roda, então a comparação vale para aquele momento; com horas de diferença, os IPs poderiam não bater.

## Exercício 6 - SSH

Arquivos: `ex06_ssh/preparar_ssh.sh`, `validar_ssh.sh`, `alterar_config_ssh.sh` e `rodar_ex06.sh`. Evidências: `evidencias/preparacao_ssh.txt`, `validacao_ssh.txt` e `alteracao_config_ssh.txt`.

**Estado, porta e processo.** O `systemctl status ssh` mostra `active (running)` com o processo principal `sshd` (pid 469). O `ss -tlnp` mostra a porta 22 em escuta em `0.0.0.0` e `[::]` com dois donos, `sshd` (pid 469) e `systemd` (pid 1). Isso acontece porque o Ubuntu usa *socket activation*: o `ssh.socket` do systemd também segura a porta. Por isso o `netstat` mostra `1/init`, e o `lsof` mostra os dois processos com o mesmo socket.

**Conexão remota controlada.** O cliente foi o Windows (`ssh.exe`), com uma chave ed25519 criada só para o AT e autorizada para o usuário `kikea` no Linux. Comando remoto executado: `hostname; whoami; id; uptime; echo SSH_CONNECTION=$SSH_CONNECTION`. Respostas: `KIKIN-NOTEBOOK`, `kikea`, `uid=1000(kikea)` e `SSH_CONNECTION=172.20.144.1 58299 172.20.146.107 22`. Durante a sessão, o `ss` mostrou `ESTAB 172.20.146.107:22 172.20.144.1:58299` com os processos `sshd-session`, e o journal registrou `Accepted publickey for kikea from 172.20.144.1 port 58299`. Os três arquivos de evidência são da mesma execução do `rodar_ex06.sh` (20:43).

**Alteração mínima e reversível.** Desativei o login por senha (`PasswordAuthentication no`):

1. **Backup:** cópia do `sshd_config` com conferência por `sha256sum`, e o rollback impresso antes da mudança.
2. **Alteração:** uma linha (78), de `#PasswordAuthentication yes` para `PasswordAuthentication no`, validada com `sshd -t` e aplicada com `systemctl reload ssh` (o reload não derruba sessões abertas; o journal mostra `Received SIGHUP`).
3. **Efeito observado:** o `sshd -T` passou de `passwordauthentication yes` para `no`; uma tentativa sem chave passou de `Permission denied (publickey,password)` para `Permission denied (publickey)`, ou seja, o servidor nem oferece mais senha; o login com chave continuou funcionando.
4. **Rollback planejado e executado:** restaurar o backup, validar com `sshd -t`, `reload` e conferir com `diff` e `sshd -T`. Um `trap` executa esse rollback mesmo se o script falhar no meio. No final, o `diff` deu vazio e o servidor voltou a oferecer `publickey,password`. O SSH continua ativo e a chave do AT continua autorizada, porque o Ex. 11 e o Ex. 12 usam o serviço.

## Exercício 7 - Protocolo TCP com framing

Arquivos: `ex07_tcp_framing/servidor_framing.py`, `cliente_framing.py`, `captura_framing.py`, `analisa_framing.py` e `rodar_ex07.sh`. Evidências: `evidencias/log_servidor.txt`, `saida_cliente.txt`, `saida_captura.txt`, `trafego_framing.pcap` e `saida_analisador.txt`.

O TCP entrega um fluxo de bytes, não mensagens. Por isso cada mensagem leva na frente 4 bytes com o tamanho (`struct.pack("!I", tamanho)`) e o servidor lê exatamente essa quantidade.

- **Servidor:** atende várias mensagens na mesma conexão, num laço. Para cada uma lê o cabeçalho e depois o corpo com `recv` em laço, porque o `recv` pode devolver menos bytes do que o pedido. Entre uma mensagem e outra o cliente pode ficar até 30 s parado; depois que o cabeçalho chega, se o corpo ficar 3 s sem receber nenhum byte, o servidor responde `TAMANHO_INCONSISTENTE`. O log separa o fim normal (FIN do cliente) da conexão fechada por ociosidade, e um cliente que cai no meio (RST) só gera uma linha no log, sem derrubar o servidor. Compara o tamanho declarado com o recebido e responde em JSON, também com o prefixo de tamanho. Erros têm resposta estruturada em JSON com `status`, `codigo` e `mensagem`, mais os campos de cada caso (`declarado`, `recebido`, `maximo`, `detalhe`):
  - `TAMANHO_INCONSISTENTE`: chegou menos do que o declarado (não veio mais nada em 3 s, ou o cliente fechou antes).
  - `TAMANHO_INVALIDO`: tamanho 0 ou acima do máximo de 1024 bytes.
  - `CABECALHO_INCOMPLETO` e `CONTEUDO_INVALIDO` (texto que não é UTF-8).
- **Cliente:** três cenários, cada um numa conexão:

| Cenário | O que o cliente faz | Resultado no servidor |
|---|---|---|
| normal | 3 mensagens corretas (17, 34 e 18 bytes) | 3 respostas `ok`, na mesma conexão |
| maior | 1 correta e depois declara 30 bytes e envia 25 | 1 `ok` e depois `TAMANHO_INCONSISTENTE`: "faltaram 5 bytes", após 3 s |
| menor | 1 correta e depois declara 36 bytes e envia 46 | `ok` com os 36 primeiros bytes; os 10 que sobram são lidos como a próxima mensagem: `TAMANHO_INVALIDO` |

O cenário "menor" mostra por que o framing é importante: os bytes que sobraram (" que envia") viraram o cabeçalho da mensagem seguinte. Os 4 bytes `" que"` lidos como inteiro dão 544306533, e o servidor só não travou porque recusa tamanhos acima de 1024. Esse é o limite do framing só por tamanho: a mensagem 2 chegou com os 36 bytes declarados, então o servidor a aceitou com `ok` mesmo truncada. O excesso não pode ser detectado na própria mensagem, só depois, quando o fluxo perde a sincronia e o próximo "cabeçalho" não faz sentido. Para detectar na hora seria preciso um campo a mais no frame, como um checksum (CRC32) dos dados. Depois de um erro, o servidor fecha a conexão com `shutdown` e descarta o que ainda chegar. Sem isso, fechar com bytes não lidos fazia o kernel mandar RST e a resposta de erro se perdia, como aconteceu no meu primeiro teste.

- **Captura:** o `captura_framing.py` usa o Scapy na interface `lo` com o filtro `tcp port 9000` e gravou 80 pacotes (3 conexões) no `.pcap`.
- **Analisador:** o `analisa_framing.py` lê o `.pcap`, remonta o fluxo de cada conexão pela ordem do `seq` (no loopback cada pacote é capturado duas vezes, e o `seq` repetido elimina a cópia) e separa os frames: para cada mensagem mostra o tamanho declarado, o recebido, se está OK ou inconsistente, e a resposta do servidor. Encontrou as 2 inconsistências: "declarado=30 recebido=25 → faltam 5 bytes" e "declarado=544306533 recebido=6 → acima do máximo".

Relação entre os eventos do servidor e o tráfego: cada linha do log tem um correspondente no `.pcap`, ligado pela porta do cliente e pelo horário.

| Conexão | Log do servidor | No tráfego (analisador) |
|---|---|---|
| 60444 | 20:43:24.867-.868: msg 1, 2 e 3 OK (17, 34 e 18 bytes), depois "FIN recebido" | 3 frames às 20:43:24.867-.868, declarado = recebido, 3 respostas `ok` |
| 60458 | 20:43:24.869: msg 1 OK (30 bytes) | frame 1 às 20:43:24.869, 30 = 30 |
| 60458 | 20:43:27.873: msg 2 INCONSISTENTE, declarado 30, recebido 25 | frame 2 às 20:43:24.869 com 25 dos 30 bytes; o erro sai 3 s depois, com a resposta `TAMANHO_INCONSISTENTE` |
| 60462 | 20:43:27.877-.878: msg 1 OK e msg 2 OK (36 bytes) | frames 1 e 2 às 20:43:27.875-.878, OK |
| 60462 | 20:43:27.878: msg 3 tamanho inválido (544306533) | frame 3 declarado 544306533, recebido 6 (`' envia'`), resposta `TAMANHO_INVALIDO` |

As três conexões terminam com FIN (flag `FA`), sem RST.

## Exercício 8 - UDP com confirmação e retransmissão

Arquivos: `ex08_udp_ack/servidor_udp.py`, `cliente_udp.py` e `rodar_ex08.sh`. Evidências: `evidencias/a_*.txt`, `b_*.txt` e `c_cliente.txt`.

O UDP não confirma nada, então a confiabilidade fica com a aplicação:

- **Identificação:** cada datagrama vai como `id:tentativa:texto` (ID sequencial e número da tentativa: 1 é o envio original, 2 em diante são retransmissões). Assim o log do servidor também mostra quando recebe uma retransmissão.
- **ACK explícito:** o servidor responde `ACK:id`, e o cliente só aceita o ACK do ID que está esperando e vindo do endereço do servidor (um ACK atrasado de outro ID é ignorado).
- **Timeout configurável e retransmissão limitada:** `--timeout` (padrão 1,0 s) e `--tentativas` (padrão 3). O timeout vale para a tentativa inteira: respostas ignoradas não reiniciam a espera. Depois da última tentativa o cliente desiste e registra.
- **Duplicatas:** se o ACK se perde, o cliente reenvia uma mensagem que o servidor já processou. O servidor guarda o par (cliente, ID), reconhece a duplicata, não processa de novo e só reenvia o ACK.

No loopback o UDP praticamente não perde pacotes, então usei dois tipos de perda:

- **Perda real (cenário B):** o cliente envia com o servidor fora do ar. Sem nenhum socket na porta 5000, o kernel descarta os datagramas de verdade, e o cliente só percebe pelo timeout.
- **Perda controlada, simulada na aplicação (cenário A):** para escolher exatamente qual mensagem se perde, o servidor tem duas opções. `--perder 3` ignora a primeira chegada da mensagem 3 (perda na ida) e `--perder-ack 4` processa a mensagem 4 mas não envia o primeiro ACK (perda na volta). O datagrama chega ao socket, mas o servidor age como se não tivesse chegado; para o cliente o efeito é o mesmo de uma perda na rede.

Cenário B (perda real, como na aula: servidor ligado no meio): o cliente enviou a mensagem 1 às 20:43:46.079 com o servidor fora do ar e teve 3 timeouts seguidos (47.081, 48.086 e 49.090), retransmitindo depois de cada um. O servidor subiu às 20:43:48.592 e registrou `ID 1 (RETRANSMISSÃO, tentativa 4) recebido`, o que mostra do lado do servidor que as tentativas 1 a 3 se perderam. O ACK:1 confirmou a mensagem na tentativa 4 (este cenário roda com `--tentativas 5`, para dar tempo de o servidor subir), e a mensagem 2 foi confirmada de primeira (2 confirmadas, 3 retransmissões).

Cenário A (perda controlada na ida da 3 e do ACK da 4), com o cliente e o servidor lado a lado:

| Hora | Cliente | Servidor |
|---|---|---|
| 20:43:43.487 | ID 3: ENVIO ORIGINAL `3:1:Mensagem 3` | ID 3 (envio original) DESCARTADO (perda simulada, sem ACK) |
| 20:43:44.488 | ID 3: TIMEOUT (1,0 s) e RETRANSMISSÃO 1 `3:2:Mensagem 3` | ID 3 (RETRANSMISSÃO, tentativa 2) recebido, ACK:3 enviado |
| 20:43:44.489 | ID 3: CONFIRMAÇÃO RECEBIDA na tentativa 2 | |
| 20:43:44.489 | ID 4: ENVIO ORIGINAL `4:1:Mensagem 4` | ID 4 (envio original) recebido, ACK:4 NÃO enviado (perda na volta) |
| 20:43:45.490 | ID 4: TIMEOUT e RETRANSMISSÃO 1 `4:2:Mensagem 4` | ID 4 (RETRANSMISSÃO, tentativa 2) DUPLICADO, só reenvio o ACK |
| 20:43:45.492 | ID 4: CONFIRMAÇÃO RECEBIDA na tentativa 2 | ACK:4 enviado |

Resumo: 5 mensagens, 5 confirmadas, 2 retransmissões. As mensagens 1, 2 e 5 foram confirmadas na primeira tentativa.

Cenário C (servidor desligado, `ss` sem nada na porta 5000): com timeout de 0,5 s e 3 tentativas, o cliente fez o envio original, 2 retransmissões e desistiu ("DESISTIU após 3 tentativas sem confirmação"). Isso mostra que a retransmissão é limitada e não fica tentando para sempre.

## Exercício 9 - Servidor HTTP instrumentado

Arquivos: `ex09_http_instrumentado/servidor_http.py`, `gerar_requisicoes.py`, `captura_http.py`, `analisa_logs.py`, `coerencia.py` e `rodar_ex09.sh`. Evidências: `logs/acessos.log` e os arquivos em `evidencias/`.

O servidor usa só `socket`: lê a requisição até a linha em branco, interpreta a linha de requisição e os headers, e monta a resposta à mão.

| Endpoint | Métodos | Resposta |
|---|---|---|
| `/` | GET, HEAD | página HTML com a lista de endpoints |
| `/status` | GET, HEAD | JSON com o estado do servidor |
| `/mensagens` | GET, HEAD e POST | GET lista; POST grava `{"texto": "..."}` e responde 201 com `Location: /mensagens/<id>` |
| `/mensagens/<id>` | GET, HEAD | uma mensagem; é o endereço que o `Location` do POST aponta (404 se o id não existe) |

O HEAD devolve os mesmos headers do GET, sem corpo, e a query string (`?formato=json`) é ignorada na escolha da rota.

Validação e respostas coerentes:

- **Requisição malformada:** 400 para linha de requisição inválida, HTTP/1.1 sem o header `Host`, corpo que não é JSON, JSON sem o campo `texto`, `Content-Length` diferente do corpo e `Content-Length` que não é um número (inclusive `²`, que o `isdigit()` do Python aceitaria e o `int()` não converte; por isso a validação usa `isascii()` e `isdecimal()`).
- **Caminho e método:** 404 para caminho inexistente, 405 com o header `Allow` para método não permitido no endpoint, 501 para método desconhecido e 505 para versão diferente de HTTP/1.0 ou 1.1.
- **POST:** 411 se faltar o `Content-Length` e 413 para corpo acima de 1024 bytes.
- **Todas as respostas** têm `Date`, `Content-Type`, `Content-Length` e `Connection: close`; os erros vêm em JSON com o motivo (`evidencias/respostas_curl.txt` mostra as respostas completas).
- **Robustez:** cada conexão é atendida dentro de um `try`; um cliente que cai no meio (RST, pipe quebrado) gera só uma linha na saída do servidor, que continua atendendo.

Cada requisição gera uma linha JSON no `logs/acessos.log`, por exemplo:

```
{"timestamp": "2026-12-09T20:44:03.684", "ip": "127.0.0.2", "porta": 45211, "metodo": "GET", "endpoint": "/admin", "status": 404}
```

O `gerar_requisicoes.py` enviou 29 requisições válidas e inválidas, e o curl mais 4. Uma parte saiu do IP 127.0.0.2, que simula um segundo cliente procurando arquivos (qualquer 127.x.x.x é loopback). O `captura_http.py` capturou o tráfego da porta 8080 com o Scapy: 33 conexões e 66 segmentos com dados (33 pedidos e 33 respostas). O `.pcap` tem 660 pacotes porque, no loopback, o Scapy vê cada pacote duas vezes (na saída e na entrada da interface `lo`); por isso um programa como o Wireshark mostra metade deles como retransmissão ou ACK duplicado. Os scripts de análise descartam a cópia pelo número de sequência.

O `analisa_logs.py` lê o log:

- **Respostas por status:** 200=9, 201=3, 400=6, 404=8, 405=3, 411=1, 413=1, 501=1, 505=1.
- **Endpoint mais acessado:** `/mensagens`, com 13 das 33 requisições.
- **Métodos inválidos:** 5 requisições: DELETE em `/mensagens` (2x, 405), PUT em `/status` (405), BREW em `/cafe` (501) e a linha malformada `OLA SERVIDOR` (400), em que o primeiro campo nem é um método HTTP.
- **Anomalia que defini:** um mesmo IP com 5 ou mais respostas 404 indica alguém tentando adivinhar caminhos. O 127.0.0.2 recebeu 6 respostas 404 em 23 ms (`/admin`, `/wp-login.php`, `/.env`, `/backup.zip`, `/config.php`, `/phpmyadmin`); o 127.0.0.1 teve só 2 (`/nao-existe` e `/mensagens/99`, abaixo do limite).

Coerência: o `coerencia.py` liga as três visões de cada requisição pelo par IP:porta do cliente, que é único por conexão. Para cada linha do log, compara o método, o endpoint e o status com o que está no `.pcap` (a primeira linha do pedido e da resposta) e com o status que o cliente recebeu (no `respostas_cliente.json` ou, para as 4 feitas com curl, no `respostas_curl.txt`, na ordem em que foram feitas). Resultado: **33 de 33 requisições coerentes**, e nenhuma conexão no `.pcap` ficou sem linha no log.

## Exercício 10 - Captura e análise de pacotes

Arquivos: `ex10_captura_pacotes/captura_analise.py`, `gerar_trafego.sh` e `rodar_ex10.sh`. Evidências: `evidencias/saida_captura_analise.txt`, `trafego_gerado.txt` e `captura_eth0.pcap`.

O `captura_analise.py` captura na `eth0` com o filtro `tcp or udp` durante 30 s, grava o `.pcap` e analisa os pacotes no mesmo programa. O filtro deixa de fora o que não interessa à análise (ARP e ICMP, por exemplo) e mantém os dois protocolos que têm portas, que é o que a análise usa para achar serviços, pares e varreduras. Os 30 s são o tempo de o `gerar_trafego.sh` terminar com folga, o que limita o tamanho da captura. Enquanto ele capturava, o `gerar_trafego.sh` gerou um tráfego conhecido:

- acesso HTTPS a 3 sites;
- a mesma consulta DNS 4 vezes direto no 1.1.1.1 (o DNS padrão do WSL fica no `lo` e não passaria pela eth0);
- 5 conexões seguidas ao mesmo serviço, como um monitor de disponibilidade;
- tentativas de conexão em 20 portas do gateway, que é o meu próprio Windows.

Resumo objetivo: 234 pacotes entre 19:45:39 e 19:45:56, 256.915 bytes; TCP 221 e UDP 13; 129 enviados pelo host e 105 recebidos; serviços mais vistos TCP/443 (152), TCP/80 (51), UDP/53 (8) e UDP/123 (4, sincronização de horário do próprio sistema).

Pares de comunicação (as 5 maiores conversas, juntando os dois sentidos):

| Conversa com 172.20.146.107 | Pacotes | Bytes | Observação |
|---|---|---|---|
| 142.251.154.119 (google.com) | 79 | 105.162 | acesso HTTPS ao Google |
| 1.1.1.1 | 58 | 6.497 | DNS repetido e as 5 conexões HTTP |
| 195.200.68.224 (Wikipedia) | 47 | 132.701 | maior volume de bytes (a página da Wikipedia) |
| 104.20.26.136 (example.org) | 25 | 10.069 | acesso HTTPS ao example.org |
| 172.20.144.1 (gateway) | 20 | 1.480 | 20 enviados e **0** recebidos |

Padrões repetitivos (critério: a mesma coisa 3 vezes ou mais): 5 SYN para 1.1.1.1:80 (conexões repetidas ao mesmo serviço) e 4 consultas DNS iguais (`example.org`, tipo A, para o 1.1.1.1).

Anomalia (critério objetivo: uma origem mandando SYN para 10 ou mais portas diferentes do mesmo destino, o padrão de uma varredura). Encontrada: 172.20.146.107 → 172.20.144.1, 20 portas diferentes em 5,8 s, nenhuma resposta (nem SYN+ACK nem RST). As portas estão filtradas: o firewall do Windows descarta em silêncio, o mesmo comportamento que faz o gateway não responder ao ping no Ex. 1. Os outros destinos (todos acessados por 172.20.146.107) receberam conexões em uma única porta e ficaram como "normal".

## Exercício 11 - Inventário de portas com python-nmap

Arquivos: `ex11_inventario_portas/inventario_nmap.py` e `rodar_ex11.sh`. Evidências: `evidencias/inventario_antes.txt`, `correlacao.txt`, `exposicao.txt` e `inventario_depois.txt`.

O `inventario_nmap.py` usa o `nmap.PortScanner()` com `-sT -sV` (conexão TCP completa e detecção de versão) nas portas 1 a 10000. Só aceita endereços do próprio host. Para cada porta mostra estado, serviço e versão, e procura o processo dono no `ss`. Para ter uma exposição para encontrar e corrigir, o próprio `rodar_ex11.sh` sobe de propósito um servidor HTTP de desenvolvimento (`python3 -m http.server 8000`, que por padrão escuta em todas as interfaces), simulando um serviço esquecido no ar. O SSH já estava rodando.

| Alvo | Porta | Estado | Serviço | Versão |
|---|---|---|---|---|
| 127.0.0.1 e 172.20.146.107 | 22 | open | ssh | OpenSSH 10.2p1 Ubuntu 2ubuntu3.8 |
| 127.0.0.1 e 172.20.146.107 | 8000 | open | http | SimpleHTTPServer 0.6, Python 3.14.4 |

As demais portas da faixa estavam fechadas. A 53 não aparece porque o DNS local escuta só em 127.0.0.53, 127.0.0.54 e 10.255.255.254, e não no 127.0.0.1 nem na eth0.

Correlação das duas portas:

| Porta | ss | lsof | netstat |
|---|---|---|---|
| 22 | `0.0.0.0:22` e `[::]:22`, `sshd` pid 377 e `systemd` pid 1 | `sshd 377` e `systemd 1`, `TCP *:22 (LISTEN)` | `0.0.0.0:22 LISTEN 1/init` |
| 8000 | `0.0.0.0:8000`, `python3` pid 507 | `python3 507 root ... TCP *:8000 (LISTEN)` | `0.0.0.0:8000 LISTEN 507/python3` |

As três ferramentas e o nmap concordam: a 22 é do sshd (com o systemd segurando o socket, por causa da socket activation) e a 8000 é do processo python3 pid 507 (`python3 -m http.server 8000`, confirmado pelo `pgrep`).

**Exposição inadequada.** A porta 8000 está em `0.0.0.0`, rodando como root, sem autenticação e sem criptografia. O próprio inventário disparou o alerta ("porta 8000 acessível por 172.20.146.107, fora da lista esperada [22]"). Para provar o risco, acessei de outra máquina, o Windows: o `curl.exe http://172.20.146.107:8000/` listou os arquivos da pasta e baixou o `rodar_ex11.sh` sem senha (a evidência mostra as primeiras linhas do arquivo baixado). Um servidor de desenvolvimento não deveria ser alcançável pela rede. A porta 22 também está em `0.0.0.0` e `[::]`, mas é um serviço esperado; o risco dela é aceitar senha, e o Ex. 6 mostrou como deixar só autenticação por chave.

**Mitigação concreta (aplicada e comprovada).** Reiniciei o serviço com `--bind 127.0.0.1`. O `ss` passou a mostrar `127.0.0.1:8000`. A nova varredura na eth0 encontrou só a porta 22, e a conferência das duas portas mostrou `8000 closed`. No 127.0.0.1 a 8000 continua `open`, então o uso local não foi afetado. O Windows passou a receber `Failed to connect ... Could not connect to server`. Como medidas complementares, eu manteria uma regra de firewall negando a 8000 vindo da rede e rodaria o serviço com um usuário comum, não root.

## Exercício 12 - Agente de diagnóstico de rede

Arquivos em `ex12_agente_diagnostico/`:

- `protocolo.py`: o framing do Ex. 7, prefixo de 4 bytes e JSON;
- `coletores.py`: uma função por coleta;
- `agente_servidor.py`: rede, validação e montagem do relatório;
- `agente_cliente.py`: o cliente remoto;
- `testes_invalidos.py`: entradas malformadas;
- `rodar_ex12.sh`.

Evidências: `evidencias/1_valida_windows.txt` a `5_encerramento.txt`, `log_agente.txt` e os relatórios em `relatorios/`.

O agente é um servidor TCP em socket (porta 9500). Recebe uma requisição como `{"comando": "diagnostico", "dominio": "example.org", "portas": "20-1024"}`, valida, coleta e devolve um relatório JSON com:

| Seção | Como é coletada | Resultado na execução |
|---|---|---|
| hostname | `socket.gethostname()` | KIKIN-NOTEBOOK |
| endereços IPv4/IPv6 | `psutil.net_if_addrs()` | eth0 172.20.146.107 e fe80::...; lo 127.0.0.1, 10.255.255.254 e ::1 |
| rota padrão | `ip route show default` e `ip -6 route show default` | via 172.20.144.1 dev eth0; sem rota padrão IPv6 |
| portas em escuta e processo | `psutil.net_connections()` | tcp/22 sshd, tcp+udp/53 systemd-resolved (e o 10.255.255.254:53 do WSL, sem processo visível), udp/323 chronyd, tcp/9500 o próprio agente |
| testes TCP locais | `connect_ex` em cada porta TCP IPv4 em escuta (menos a do agente) e numa porta sem serviço | 22 e as 53 conectaram; 127.0.0.1:9 `ECONNREFUSED` (controle) |
| DNS | dnspython, A e AAAA | example.org: 2 registros A e 2 AAAA |
| varredura limitada | `connect_ex` no 127.0.0.1 na faixa pedida | 1005 portas testadas, aberta só a 22 |
| captura | Scapy (`AsyncSniffer`) no `lo` durante a coleta | 2047 pacotes (já sem as cópias do loopback), 1010 SYN (1005 da varredura e 5 dos testes locais), 4 de DNS |

O cliente (`agente_cliente.py`) conecta, envia a requisição, recebe o relatório e grava em `relatorios/relatorio_<ip>_<data>.json`. A consulta principal foi feita **do Windows**, com o Python do Windows, ao agente no WSL. O agente viu a conexão vindo de 172.20.144.1; o relatório chegou com 2.933 bytes e foi salvo, formatado, em `relatorios/relatorio_172.20.146.107_20261209_204442.json`.

A captura é no `lo` porque o tráfego que o agente gera (varredura, testes locais e DNS pelo 10.255.255.254) passa por ele; a requisição do Windows chega pela eth0 e por isso não aparece nessa captura. A janela é fixa de 5 s e começa junto com a coleta: se o DNS demorar até o limite (2 consultas de 3 s), parte da varredura fica fora da captura. Na execução o DNS respondeu rápido e a captura pegou os 1005 SYN da varredura.

Como cada requisito de robustez foi atendido e demonstrado:

- **Validação de parâmetros.** Só o comando `diagnostico`; domínio com até 253 caracteres e só letras, números, hífen e ponto; faixa `inicio-fim` entre 1 e 65535; campos desconhecidos recusados; JSON precisa ser um objeto. Recusados com `PARAMETRO_INVALIDO`: `example.org;ls`, `1-70000`, `1-5000`, `abc`, `shell`, `example.org /etc`, `1024-20`, `1-²` (dígito Unicode, que passaria num `isdigit()`; a validação usa `isascii()` e `isdecimal()`), `[1, 2, 3]` e um campo extra `"executar": "rm -rf /"`.
- **Limitação de escopo.** Lista de IPs de clientes permitidos: o WSL conectando pelo IP da eth0 recebeu `IP_NAO_PERMITIDO`. A varredura só acontece no 127.0.0.1, com no máximo 1024 portas, e a captura dura no máximo 5 s (e até 10000 pacotes). Requisição de no máximo 4096 bytes: um cabeçalho declarando 100000 recebeu `REQUISICAO_INVALIDA`. Os comandos do sistema usam lista fixa de argumentos, sem shell, e nada do cliente entra neles. O agente escuta em `0.0.0.0` para o Windows conseguir consultar (no WSL, as conexões do Windows chegam com o IP do gateway, 172.20.144.1). Ao contrário da porta 8000 do Ex. 11, ele só atende os IPs permitidos: qualquer outro IP consegue abrir a conexão, mas recebe só o erro `IP_NAO_PERMITIDO`, sem nenhum dado. A porta continua visível numa varredura; para escondê-la da rede eu completaria com uma regra de firewall liberando a 9500 só para o gateway. O agente roda como root por causa da captura com Scapy.
- **Timeout.** O prazo de 5 s vale para a requisição inteira, não para cada `recv`: um cliente que mandou só 2 bytes do cabeçalho, outro que declarou 50 bytes e enviou 10, e um cliente lento que mandou 1 byte a cada 2 s receberam `TIMEOUT` aos 5,0 s. Sem o prazo total, o cliente lento seguraria o agente indefinidamente, porque cada byte chega antes de 5 s. O descarte de dados no fechamento também tem limite (2 s e 64 KB). O cliente tem timeout de conexão (5 s) e de resposta (30 s), e o DNS tem limite de 3 s por consulta.
- **Tratamento de falhas.** Cada coleta roda isolada (`try/except`): com o domínio `nao-existe-at-redes.invalid` o DNS devolveu `NXDOMAIN`, isso foi registrado no relatório e as outras coletas continuaram. Um erro inesperado ao atender uma conexão vai para o log e o agente segue atendendo. No código do cliente, conexão recusada, timeout, resposta fora do protocolo, JSON inválido e resposta em formato inesperado viram mensagens claras e código de saída diferente de zero; na execução, com o agente desligado, o cliente mostrou "conexão recusada (o agente não está rodando nessa porta)" e saiu com código 1.
- **Encerramento correto dos sockets.** Cada conexão é fechada com `shutdown` e `with` (antes do encerramento não havia nenhuma conexão em ESTABLISHED nem em CLOSE-WAIT, só as já encerradas em TIME-WAIT). O agente trata o SIGTERM: o log mostra "Encerrando (sinal SIGTERM)" e "Socket de escuta fechado", o processo terminou com código 0 e o `ss` confirmou a porta 9500 liberada.

Requisição válida: `1_valida_windows.txt` (do Windows) e `2_valida_local_e_falha_dns.txt` (local, com outros parâmetros, e o caso do NXDOMAIN). Entradas inválidas tratadas: `3_entradas_invalidas.txt` e `4_testes_protocolo.txt`. O `log_agente.txt` mostra o lado do servidor de cada um desses casos.
