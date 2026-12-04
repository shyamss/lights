#!/bin/bash
# Deploy lightsd to the Orange Pi: code + bundled animations, apt deps, systemd service.
# usage: deploy/deploy.sh [pi-host]          (default 10.0.0.219; needs SSH key access as shyam and root)
# Also copies the Pi's API token to ~/api-keys/lightsd-token (600) for the `lights` CLI.
set -euo pipefail
HOST=${1:-10.0.0.219}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SSH="ssh -o BatchMode=yes"

echo "==> copying code to $HOST:~/lights"
tar -C "$ROOT" --exclude='__pycache__' -czf - lightsd animations docs lights deploy \
  | $SSH "shyam@$HOST" 'mkdir -p ~/lights && tar -xzf - -C ~/lights'

echo "==> apt dependencies + service"
$SSH "root@$HOST" 'set -e
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-numpy python3-serial python3-aubio \
    python3-pyaudio python3-fastapi python3-uvicorn python3-websockets alsa-utils mpg123 i2c-tools libspeexdsp1 \
    python3-scipy python3-mido cython3 python3-dev python3-setuptools python3-wheel python3-pip build-essential git >/dev/null
  usermod -aG audio,dialout shyam
  install -m 644 /home/shyam/lights/deploy/lightsd.service /etc/systemd/system/lightsd.service
  if grep -q ac200 /proc/asound/cards; then   # Orange Pi 3 LTS onboard mic workaround
    install -m 755 /home/shyam/lights/deploy/ac200-mic.sh /usr/local/sbin/ac200-mic.sh
    install -m 644 /home/shyam/lights/deploy/ac200-mic.service /etc/systemd/system/ac200-mic.service
    systemctl daemon-reload; systemctl enable ac200-mic >/dev/null 2>&1; systemctl restart ac200-mic
  fi
  [ -f /home/shyam/lights/lightsd.json ] || echo "{}" > /home/shyam/lights/lightsd.json
  chown shyam:shyam /home/shyam/lights/lightsd.json
  # madmom (neural beat tracking): not packaged for Debian; build once from a pinned commit (~6 min on the Pi)
  su - shyam -c "python3 -c \"import madmom\" 2>/dev/null || python3 -m pip install -q --user --break-system-packages \
    --no-build-isolation git+https://github.com/CPJKU/madmom.git@27f032e"
  systemctl daemon-reload
  systemctl enable --now lightsd >/dev/null 2>&1
  systemctl restart lightsd'

echo "==> waiting for API"
for _ in $(seq 1 30); do
  $SSH "shyam@$HOST" 'test -s ~/.config/lightsd/token' 2>/dev/null && break
  sleep 1
done
mkdir -p ~/api-keys
$SSH "shyam@$HOST" 'cat ~/.config/lightsd/token' > ~/api-keys/lightsd-token
chmod 600 ~/api-keys/lightsd-token
$SSH "shyam@$HOST" 'systemctl is-active lightsd'
echo "==> done. try: ./lights status"
