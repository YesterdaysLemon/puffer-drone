#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${repo_dir}"

if [[ -z "${DISPLAY:-}" || ! -d /mnt/wslg ]]; then
    echo "This renderer expects WSL2 with WSLg (DISPLAY and /mnt/wslg)." >&2
    exit 1
fi

model="${1:-}"
if [[ -z "${model}" && -d artifacts/checkpoints/drone ]]; then
    model="$(find artifacts/checkpoints/drone -type f -name '*.bin' -printf '%T@ %p\n' 2>/dev/null \
        | sort -n | tail -1 | cut -d' ' -f2- || true)"
fi
if [[ -z "${model}" && -f artifacts/baseline/model.bin ]]; then
    model=artifacts/baseline/model.bin
fi
if [[ -z "${model}" || ! -f "${model}" ]]; then
    echo "No checkpoint found. Train first or pass a .bin path." >&2
    exit 1
fi

case "${model}" in
    "${repo_dir}"/*) relative="${model#"${repo_dir}"/}" ;;
    artifacts/*) relative="${model}" ;;
    *) echo "Checkpoint must be inside ${repo_dir}/artifacts." >&2; exit 1 ;;
esac

docker compose build trainer
docker run --rm --gpus all \
    -v "${repo_dir}/artifacts:/workspace/artifacts:ro" \
    -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
    -v /mnt/wslg:/mnt/wslg:ro \
    -e DISPLAY \
    -e WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}" \
    -e XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-}" \
    -e PULSE_SERVER="${PULSE_SERVER:-}" \
    -e NVIDIA_VISIBLE_DEVICES=all \
    -e NVIDIA_DRIVER_CAPABILITIES=all \
    puffer-drone:local eval drone \
    --load-model-path "/workspace/${relative}" \
    --env.hover-frac 0 \
    --env.race-frac 1
