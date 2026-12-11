#!/usr/bin/env bash
set -euo pipefail
bundle=$(cd "$(dirname "$0")/.." && pwd)
commit=018a822e611ba5698321b69590b4444b6f767179
tree=${PRACTICE_TEST_TREE:-"$bundle/.private/test-upstream"}
if [ ! -d "$tree" ]; then
  git clone --filter=blob:none --no-checkout https://github.com/dofastted/vm2api.git "$tree"
  git -C "$tree" checkout --detach "$commit"
fi
if [ -d "$tree/.git" ]; then test "$(git -C "$tree" rev-parse HEAD)" = "$commit"; fi
if git -C "$tree" apply --check "$bundle/patches/local-practice.patch" 2>/dev/null; then
  git -C "$tree" apply "$bundle/patches/local-practice.patch"
else
  git -C "$tree" apply --reverse --check "$bundle/patches/local-practice.patch"
fi
docker run --rm --network none --tmpfs /tmp:exec \
  -e VM2API_DB_DRIVER=sqlite -e KIN_DATA_DIR=/tmp/practice-tests \
  --mount "type=bind,source=$tree/src,target=/opt/vm2api/src,readonly" \
  --mount "type=bind,source=$tree/test/unit,target=/opt/vm2api/test/unit,readonly" \
  --mount "type=bind,source=$tree/docker/kin-os/build.mjs,target=/opt/vm2api/docker/kin-os/build.mjs,readonly" \
  --entrypoint node ghcr.io/dofastted/vm2api:v1.4.225 --test \
  /opt/vm2api/test/unit/panel-viewer.test.mjs \
  /opt/vm2api/test/unit/panel-users.test.mjs \
  /opt/vm2api/test/unit/panel-acl.test.mjs \
  /opt/vm2api/test/unit/panel-billing-lookup.test.mjs \
  /opt/vm2api/test/unit/panel-api-proxy.test.mjs \
  /opt/vm2api/test/unit/panel-usage-counters.test.mjs \
  /opt/vm2api/test/unit/guest-prewarm-timeout.test.mjs
docker run --rm --network none --tmpfs /tmp:exec --tmpfs /opt/vm2api/src/config \
  --mount "type=bind,source=$tree/src,target=/opt/vm2api/src,readonly" \
  --mount "type=bind,source=$bundle/tests/panel-smoke.mjs,target=/opt/vm2api/panel-smoke.mjs,readonly" \
  --entrypoint node ghcr.io/dofastted/vm2api:v1.4.225 /opt/vm2api/panel-smoke.mjs
