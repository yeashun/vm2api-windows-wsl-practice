#!/usr/bin/env bash
set -euo pipefail
runtime=${1:?Pass the prepared runtime root}
[[ "$runtime" =~ ^/opt/[a-zA-Z0-9_-]+$ ]] && test -f "$runtime/.practice-owned"
cd "$runtime"
systemctl start docker
proxy=$(python3 - "$runtime/practice.json" <<'PY'
import json,subprocess,sys
cfg=json.load(open(sys.argv[1]))
host=cfg['proxy_host']
if host=='auto':
    host=subprocess.check_output(['ip','-4','route','show','default'],text=True).split()[2]
print('http://'+host+':'+str(cfg['proxy_port']))
PY
)
python3 - "$proxy" <<'PY'
import sys
from pathlib import Path
p=Path('.env')
lines=[x for x in p.read_text().splitlines() if not x.startswith('HTTPS_PROXY=')]
p.write_text('\n'.join(lines+['HTTPS_PROXY='+sys.argv[1]])+'\n')
PY
docker compose -f docker-compose.yml -f compose.practice.yml up -d --pull never
port=$(python3 -c 'import json; print(json.load(open("practice.json"))["port"])')
for _ in $(seq 1 90); do
  if curl --noproxy '*' -fsS --max-time 2 -o /dev/null "http://127.0.0.1:$port/healthz"; then
    echo "Gateway healthy: http://127.0.0.1:$port/console/"
    if ! curl -fsS --max-time 5 --proxy "$proxy" -o /dev/null https://auth.openai.com/.well-known/openid-configuration; then
      echo 'Proxy check failed; local console is still available.' >&2
    fi
    exit 0
  fi
  sleep 1
done
echo 'Gateway not healthy; inspect docker compose logs.' >&2
exit 1
