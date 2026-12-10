#!/bin/bash
# Ex. 7 - Sobe o servidor, inicia a captura, roda os três cenários do cliente e analisa o tráfego
# Executar como root (a captura precisa): sudo bash rodar_ex07.sh

PASTA=$(cd "$(dirname "$0")" && pwd)
PY="$PASTA/../venv/bin/python"
cd "$PASTA"

# 1. Servidor em segundo plano (log com hora de cada evento)
python3 -u servidor_framing.py > evidencias/log_servidor.txt 2>&1 &
SERVIDOR=$!

# 2. Captura em segundo plano por 15 segundos
"$PY" -u captura_framing.py 15 > evidencias/saida_captura.txt 2>&1 &
CAPTURA=$!
for i in $(seq 40); do grep -q "Capturando" evidencias/saida_captura.txt 2>/dev/null && break; sleep 0.5; done
grep -q "Capturando" evidencias/saida_captura.txt || { echo "a captura não iniciou:"; cat evidencias/saida_captura.txt; kill $SERVIDOR 2>/dev/null; exit 1; }
sleep 1

# 3. Cliente com os três cenários (normal, maior e menor)
python3 cliente_framing.py | tee evidencias/saida_cliente.txt

# 4. Espera a captura terminar, encerra o servidor e analisa o pcap
wait $CAPTURA
kill $SERVIDOR
echo
"$PY" analisa_framing.py | tee evidencias/saida_analisador.txt
echo
echo "===== Log do servidor ====="
cat evidencias/log_servidor.txt
