#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${repo_dir}"

docker compose build trainer
docker compose run --rm trainer train drone \
    --train.total-timesteps 1048576 \
    --eval-episodes 64 \
    --checkpoint-interval 1 \
    --tag smoke \
    "$@"
