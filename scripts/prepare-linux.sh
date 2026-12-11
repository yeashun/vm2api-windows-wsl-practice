#!/usr/bin/env bash
set -euo pipefail
bundle=${1:?Pass the mounted practice repository path}
command -v python3 >/dev/null
command -v git >/dev/null
docker info >/dev/null
docker compose version >/dev/null
runtime=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["runtime_root"])' "$bundle/.private/config.json")
[[ "$runtime" =~ ^/opt/[a-zA-Z0-9_-]+$ ]] || { echo 'Invalid runtime root' >&2; exit 1; }
if [ -e "$runtime" ] && [ ! -f "$runtime/.practice-owned" ]; then
  echo 'Runtime already exists without a practice ownership marker. Refusing to overwrite it.' >&2
  exit 1
fi
install -d -m 0700 "$runtime"
touch "$runtime/.practice-owned"
cp "$bundle/.private/config.json" "$runtime/practice.json"
if [ ! -f "$runtime/.env" ]; then install -m 0600 "$bundle/.private/runtime.env" "$runtime/.env"; fi
export HTTPS_PROXY=$(python3 "$bundle/scripts/runtime.py" proxy "$runtime/practice.json")
export HTTP_PROXY=$HTTPS_PROXY
export https_proxy=$HTTPS_PROXY http_proxy=$HTTPS_PROXY
export NO_PROXY=127.0.0.1,localhost,::1
commit=018a822e611ba5698321b69590b4444b6f767179
tree="$runtime/.upstream"
if [ ! -d "$tree/.git" ]; then
  git clone --filter=blob:none --no-checkout https://github.com/dofastted/vm2api.git "$tree"
  git -C "$tree" checkout --detach "$commit"
fi
test "$(git -C "$tree" rev-parse HEAD)" = "$commit"
patch="$bundle/patches/local-practice.patch"
if git -C "$tree" apply --check "$patch" 2>/dev/null; then
  git -C "$tree" apply "$patch"
elif ! git -C "$tree" apply --reverse --check "$patch" 2>/dev/null; then
  echo 'Checkout does not match the pinned patch. No reset has been performed.' >&2
  exit 1
fi
cp "$tree/docker-compose.yml" "$runtime/docker-compose.yml"
install -d -m 0700 "$runtime/data" "$runtime/vms" "$runtime/bin" "$runtime/share" "$runtime/src/config"
cp "$bundle/scripts/pg_dump" "$bundle/scripts/pg_restore" "$runtime/"
chmod 0755 "$runtime/pg_dump" "$runtime/pg_restore"
# Pull only at explicit installation time; normal startup always uses cached images.
docker pull ghcr.io/dofastted/vm2api:v1.4.225
docker pull postgres:18-alpine
docker pull redis:8-alpine
docker pull ghcr.io/dofastted/kin-os-ubuntu:24.04
python3 "$bundle/scripts/runtime.py" prepare "$runtime"
cd "$runtime"
docker compose -f docker-compose.yml -f compose.practice.yml config --quiet
echo 'Prepared pinned runtime. Start.ps1 starts this installation.'
