#!/usr/bin/env bash
# Installe l'ingestion comme service systemd sur une VM Debian/Ubuntu. À lancer depuis la racine du dépôt cloné :
#   sudo bash market/deploy/install.sh
# Prérequis : un fichier .env à la racine avec SUPABASE_URL et SUPABASE_SERVICE_KEY (jamais commité).
set -euo pipefail
[ -f .env ] || { echo "Crée d'abord .env (SUPABASE_URL, SUPABASE_SERVICE_KEY)"; exit 1; }
# petite VM (≤ 2 Go) : ajoute 2 Go de swap pour éviter les arrêts mémoire pendant les téléchargements groupés
if [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 2000 ] && [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile && echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
apt-get update -qq && apt-get install -y -qq python3-venv python3-pip git >/dev/null
mkdir -p /opt/arbitrage && cp -r market /opt/arbitrage/ && cp -r frontend /opt/arbitrage/ 2>/dev/null || true
cp .env /opt/arbitrage/.env && chmod 600 /opt/arbitrage/.env
python3 -m venv /opt/arbitrage/venv
/opt/arbitrage/venv/bin/pip install -q -r market/requirements.txt
U="${SUDO_USER:-root}"; chown -R "$U" /opt/arbitrage
sed "s/%i/$U/" market/deploy/market-ingest.service > /etc/systemd/system/market-ingest.service
systemctl daemon-reload && systemctl enable market-ingest && systemctl restart market-ingest
echo "OK. Logs : journalctl -u market-ingest -f"
