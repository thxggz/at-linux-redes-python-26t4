# Runbook de conectividade do host

Procedimento para validar a conectividade de um host Linux, do mais próximo (o próprio host) para o mais distante (internet e serviços). Segui a ordem que vimos em aula: primeiro a própria interface, depois o gateway, depois um IP fora da rede e só então o DNS. Como cada etapa depende das anteriores, **a primeira etapa que falha indica em que camada está o problema**. Por exemplo, se o ping no IP externo passa mas a resolução DNS falha, o problema é de DNS e não de rota. O IPv6 (etapas 4 e 5) é um ramo separado: uma falha nele não impede as etapas de IPv4 que vêm depois.

Etapas executadas pelo script `executar_runbook.sh`:

```
sudo bash executar_runbook.sh
```

O `sudo` é só para o `ss -tlnp` mostrar o processo dono de cada porta. A saída completa fica em `evidencias/execucao_runbook.txt`.

## Etapas

### Etapa 1 - Hostname
- **Objetivo:** confirmar a identidade do host e se o próprio nome é resolvido localmente.
- **Comando:** `hostname`, `hostnamectl`, `grep -w $(hostname) /etc/hosts`, `getent ahostsv4 $(hostname)`
- **Evidência esperada:** nome do host e uma linha no `/etc/hosts` ligando esse nome a um IP local (127.0.1.1 no Ubuntu).
- **Critério:** PASSOU se o hostname não está vazio e o `getent` resolve o nome para um IPv4. FALHOU caso contrário.

### Etapa 2 - Interface e IPv4
- **Objetivo:** verificar se a interface de saída está ativa e tem endereço IPv4.
- **Comando:** `ip -br link`, `ip -4 addr show`
- **Evidência esperada:** interface (eth0) com estado `UP` e uma linha `inet x.x.x.x/prefixo`.
- **Critério:** PASSOU se a interface da rota default está `UP` e tem `inet`. FALHOU se estiver DOWN ou sem IPv4.

### Etapa 3 - Pilha TCP/IP local
- **Objetivo:** testar o próprio host antes de testar a rede (loopback e o próprio IP).
- **Comando:** `ping -c 2 -W 1 127.0.0.1`, `ping -c 2 -W 1 <ip_da_eth0>`
- **Evidência esperada:** `2 received, 0% packet loss` nos dois.
- **Critério:** PASSOU com 0% de perda nos dois pings. FALHOU com qualquer perda.

### Etapa 4 - IPv6 local
- **Objetivo:** verificar se o IPv6 está habilitado no kernel e na interface.
- **Comando:** `ip -6 addr show`, `ping -6 -c 2 -W 1 ::1`
- **Evidência esperada:** `::1/128` no `lo`, um endereço `fe80::/64 scope link` na eth0 e resposta do `::1`.
- **Critério:** PASSOU se existem o `::1` e o link-local e o ping no `::1` responde. FALHOU caso contrário.

### Etapa 5 - IPv6 global
- **Objetivo:** verificar se o host tem conectividade IPv6 com a internet.
- **Comando:** `ip -6 addr show scope global`, `ip -6 route show default`, `ping -6 -c 2 -W 2 2001:4860:4860::8888`
- **Evidência esperada:** um endereço IPv6 global (ex.: 2804:...), uma rota `default` IPv6 e resposta do ping.
- **Critério:** PASSOU se os três existem. FALHOU se faltar endereço global, rota default IPv6 ou resposta.

### Etapa 6 - Rota default
- **Objetivo:** confirmar por onde o tráfego sai da rede local.
- **Comando:** `ip route`, `ip route show default`
- **Evidência esperada:** uma linha `default via <gateway> dev <interface>`.
- **Critério:** PASSOU se existe exatamente uma rota default. FALHOU se não existe nenhuma (o host só fala com a rede local) ou se existem duas (saída ambígua).

### Etapa 7 - Gateway alcançável
- **Objetivo:** confirmar que o gateway da rota default existe na rede local.
- **Comando:** `ping -c 2 -W 1 <gateway>`, `ip neigh show <gateway>`
- **Evidência esperada:** resposta do ping ou o MAC do gateway na tabela ARP (`lladdr ... REACHABLE`).
- **Critério:** PASSOU se o gateway responde ao ping **ou** tem o MAC resolvido. O ARP também vale como prova porque muitos gateways (e firewalls) descartam ICMP, mas sem responder ao ARP nenhum pacote sairia pela rota default. FALHOU se não houver nenhum dos dois.

### Etapa 8 - Saída para fora da rede só com IP
- **Objetivo:** testar a rota até a internet **sem depender do DNS**.
- **Comando:** `ping -c 2 -W 2 8.8.8.8`
- **Evidência esperada:** `2 received, 0% packet loss`.
- **Critério:** PASSOU se o IP externo responde. FALHOU caso contrário (problema de rota/gateway/NAT, não de DNS).

### Etapa 9 - Configuração de DNS
- **Objetivo:** ver qual servidor DNS o host usa.
- **Comando:** `cat /etc/resolv.conf`, `resolvectl dns`
- **Evidência esperada:** pelo menos uma linha `nameserver <ip>`.
- **Critério:** PASSOU se existe pelo menos um `nameserver`. FALHOU se não há nenhum.

### Etapa 10 - Resolução DNS
- **Objetivo:** confirmar que o DNS responde e devolve registros A (IPv4) e AAAA (IPv6).
- **Comando:** `dig +short example.org A`, `dig +short example.org AAAA`, `getent ahosts example.org`
- **Evidência esperada:** um ou mais IPv4 no registro A e, se o domínio tiver, IPv6 no AAAA.
- **Critério:** PASSOU se o registro A volta com pelo menos um IP. FALHOU se volta vazio ou dá timeout.

### Etapa 11 - Acesso por nome
- **Objetivo:** juntar tudo (DNS, rota e conexão TCP) num acesso real a um serviço.
- **Comando:** `curl -s -o /dev/null --max-time 5 -w 'status HTTP: %{http_code} | IP remoto: %{remote_ip}\n' http://example.org/`
- **Evidência esperada:** `status HTTP: 200` e o IP remoto usado.
- **Critério:** PASSOU com status HTTP entre 200 e 399. FALHOU com timeout, erro de conexão ou status de erro.

### Etapa 12 - Portas TCP em escuta
- **Objetivo:** saber quais serviços o host expõe e qual processo mantém cada porta aberta.
- **Comando:** `ss -tlnp`
- **Evidência esperada:** linhas `LISTEN` com endereço:porta e o processo (`users:((...))`).
- **Critério:** PASSOU se todas as portas em escuta estão na lista de serviços esperados deste host (22 = SSH e 53 = DNS local). FALHOU se aparecer alguma porta que não está na lista, porque isso precisa ser investigado.

## Execução no meu host

Executado em 09/12/2026 no Ubuntu 26.04 rodando no WSL2 (Windows 11), saída completa em `evidencias/execucao_runbook.txt`.

| Etapa | Resultado | Evidência real |
|---|---|---|
| 1 Hostname | PASSOU | `KIKIN-NOTEBOOK`, resolvido para `127.0.1.1` pelo `/etc/hosts` |
| 2 IPv4 | PASSOU | eth0 `UP`, `inet 172.20.146.107/20`, MTU 1280 |
| 3 Pilha local | PASSOU | 127.0.0.1 e 172.20.146.107 com 0% de perda |
| 4 IPv6 local | PASSOU | `::1/128` no lo e `fe80::215:5dff:feac:5a47/64 scope link` na eth0 |
| 5 IPv6 global | **FALHOU** | nenhum endereço `scope global`, nenhuma rota default IPv6, `ping: connect: Network is unreachable` |
| 6 Rota default | PASSOU | `default via 172.20.144.1 dev eth0 proto kernel` |
| 7 Gateway | PASSOU | ping sem resposta (100% de perda), mas `172.20.144.1 dev eth0 lladdr 00:15:5d:2b:d9:3a REACHABLE` |
| 8 IP externo | PASSOU | 8.8.8.8 com 0% de perda, ~22 ms |
| 9 Config. DNS | PASSOU | `nameserver 10.255.255.254` (arquivo gerado pelo WSL) |
| 10 Resolução DNS | PASSOU | A: 172.66.157.237 e 104.20.26.136; AAAA: 2606:4700:10::6814:1a88 e 2606:4700:10::ac42:9ded |
| 11 Acesso por nome | PASSOU | `status HTTP: 200 | IP remoto: 172.66.157.237` |
| 12 Portas em escuta | PASSOU | 22 (`systemd`, pid 1) e 53 (`systemd-resolve` e DNS do WSL) |

**Resumo: 11 etapas passaram e 1 falhou (IPv6 global).**

## Interpretação técnica

- **IPv4 funciona de ponta a ponta.** A etapa 8 mostra que a rota default leva até a internet só com IP (8.8.8.8 responde em ~22 ms). A etapa 11 mostra que DNS, rota e TCP funcionam juntos: o curl resolveu example.org e conectou em 172.66.157.237, um dos IPs que o `dig` devolveu no registro A.
- **O gateway não responde ping, mas está funcionando.** O 172.20.144.1 é o adaptador virtual do Windows para o WSL, e o firewall do Windows descarta o ICMP. Mesmo assim o MAC dele está na tabela ARP como `REACHABLE` e o tráfego para fora passa por ele (etapa 8). Isso mostra que "não responde ping" não quer dizer "está fora do ar", e por isso o critério da etapa 7 aceita o ARP.
- **O IPv6 está habilitado, mas só localmente.** O kernel tem IPv6 (`::1` e link-local `fe80::`), mas o WSL em modo NAT não entrega IPv6 global nem rota default IPv6, e o `ping -6` falha com `Network is unreachable` (o kernel nem tenta enviar, porque não há rota). Os registros AAAA existem no DNS (etapa 10), mas o host só consegue usar os registros A (IPv4). A rede de casa tem IPv6: o Windows recebe do roteador um gateway IPv6 e servidores DNS IPv6 (evidências do Ex. 3). A limitação é do NAT do WSL, não da rede.
- **O DNS é encaminhado pelo WSL.** O `resolv.conf` aponta para 10.255.255.254, um endereço que o WSL coloca na interface `lo` e que repassa as consultas para o Windows. A linha `search` (domínios de busca) também veio do Windows: o domínio da VPN instalada no Windows (o script oculta esse nome na evidência) e o `home` do roteador de casa.
- **Exposição de serviços.** Só existem as portas esperadas: 53 em endereços de loopback (DNS local, não exposto) e 22 em `0.0.0.0`/`[::]` (SSH, exposto em todas as interfaces). A porta 22 aparece com o processo `systemd` (pid 1) e não `sshd` porque o Ubuntu usa *socket activation*: o systemd escuta a porta e só inicia o sshd quando chega uma conexão (detalhado no Ex. 6).
