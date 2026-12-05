#!/usr/bin/env bash
set -euo pipefail
image="${1:?image required}"
name="smoke-${RANDOM}"
trap 'docker logs "$name"; docker rm -f -v "$name" >/dev/null' EXIT
docker run -d --name "$name" --network none --read-only --tmpfs /tmp:rw,size=1g \
  --cap-drop ALL --security-opt no-new-privileges \
  -e LEGAL_HELPER_SKIP_SOURCE_HEALTH=1 -e LEGAL_HELPER_MY_CATALOGUE=0 \
  -e OPENAI_API_KEY=test-only-not-a-secret -e OPENAI_BASE_URL=http://127.0.0.1:1/v1 \
  -e OPENAI_MODEL=test-model -e OPENAI_FAST_MODEL=test-fast-model \
  -e LEGAL_HELPER_CONFIG_DIR=/config \
  --mount type=volume,destination=/data --mount type=volume,destination=/config "$image"
ready=false
for attempt in $(seq 1 90); do
  if docker exec "$name" python /usr/local/bin/healthcheck.py; then ready=true; break; fi
  sleep 2
done
[ "$ready" = true ]
docker exec -i "$name" python < tests/image_checks.py
docker exec -i "$name" python < tests/config_directory.py
docker exec "$name" python -c 'import os, torch; assert os.getuid() == 10001; assert torch.version.cuda is None'
docker exec "$name" python -c 'import importlib.metadata as m; assert not any(d.metadata["Name"].lower().startswith("nvidia-") for d in m.distributions())'
docker exec "$name" python -c 'from pathlib import Path; Path("/data/persistence-test").write_text("ok")'
docker restart "$name"
ready=false
for attempt in $(seq 1 90); do
  if docker exec "$name" python /usr/local/bin/healthcheck.py; then ready=true; break; fi
  sleep 2
done
[ "$ready" = true ]
docker exec "$name" python -c 'from pathlib import Path; assert Path("/data/persistence-test").read_text() == "ok"; assert "citation_style: bluebook" in Path("/config/config.yaml").read_text(); assert "CONFIG_PERSISTENCE_CHECK=kept" in Path("/config/.env").read_text()'

# Older stacks with only /data must still receive persistent defaults.
docker run --rm --network none --read-only --tmpfs /tmp:rw,size=1g \
  --mount type=volume,destination=/data "$image" python -c 'from pathlib import Path; assert Path("/data/config/config.yaml").is_file(); assert Path("/data/config/mcp.json").is_file()'
