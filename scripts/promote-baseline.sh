#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${repo_dir}"

log="${1:-}"
if [[ -z "${log}" && -d artifacts/logs/drone ]]; then
    log="$(find artifacts/logs/drone -type f -name '*.json' -printf '%T@ %p\n' \
        | sort -n | tail -1 | cut -d' ' -f2- || true)"
fi
if [[ -z "${log}" || ! -f "${log}" ]]; then
    echo "No training log found. Pass its path as the first argument." >&2
    exit 1
fi

run_id="$(basename "${log}" .json)"
checkpoint_dir="artifacts/checkpoints/drone/${run_id}"
model="${2:-}"
if [[ -z "${model}" && -d "${checkpoint_dir}" ]]; then
    model="$(find "${checkpoint_dir}" -maxdepth 1 -type f -name '*.bin' -printf '%T@ %p\n' \
        | sort -n | tail -1 | cut -d' ' -f2- || true)"
fi
if [[ -z "${model}" || ! -f "${model}" ]]; then
    echo "No checkpoint found for run ${run_id}. Pass its path as the second argument." >&2
    exit 1
fi
if [[ "$(basename "$(dirname "${model}")")" != "${run_id}" ]]; then
    echo "Checkpoint ${model} does not belong to log run ${run_id}." >&2
    exit 1
fi

image="${PUFFER_IMAGE:-puffer-drone:local}"
if ! docker image inspect "${image}" >/dev/null 2>&1; then
    echo "Training image ${image} is unavailable; build it before promotion." >&2
    exit 1
fi
puffer_commit="$(awk -F= '$1 == "commit" {print $2}' pufferlib.lock)"
# Git Bash otherwise rewrites the container path into a Windows host path.
image_commit="$(MSYS_NO_PATHCONV=1 docker run --rm --entrypoint git "${image}" \
    -C /opt/pufferlib rev-parse HEAD)"
if [[ "${image_commit}" != "${puffer_commit}" ]]; then
    echo "Image PufferLib commit ${image_commit} does not match lock ${puffer_commit}." >&2
    exit 1
fi

python_bin="${PYTHON_BIN:-}"
if [[ -z "${python_bin}" ]]; then
    if command -v python3 >/dev/null 2>&1; then
        python_bin=python3
    else
        python_bin=python
    fi
fi

cp "${model}" artifacts/baseline/model.bin
cp "${log}" artifacts/baseline/training-log.json
# Preserve the starting profile separately from the resolved parameters embedded
# in the log and extracted by the report command.
sed 's/\r$//' config/drone.ini > artifacts/baseline/base-config.ini
"${python_bin}" -m puffer_drone report \
    artifacts/baseline/training-log.json \
    --output-dir artifacts/baseline

image_id="$(docker image inspect "${image}" --format '{{.Id}}')"
gpu_info="$(docker run --rm --gpus all --entrypoint nvidia-smi "${image}" \
    --query-gpu=name,driver_version --format=csv,noheader | head -1)"
{
    echo "# Promotion/validation environment captured for run ${run_id}."
    echo "# Effective training parameters are in effective-config.json."
    echo "# This image may differ from the original training image while using the same locks."
    echo "# Image: ${image_id}"
    echo "# GPU, driver: ${gpu_info}"
    echo "# PufferLib: ${puffer_commit}"
    docker run --rm --entrypoint uv "${image}" pip freeze \
        | sed "s#^-e file:///opt/pufferlib#pufferlib @ git+https://github.com/PufferAI/PufferLib.git@${puffer_commit}#"
} > artifacts/baseline/environment.txt

(
    cd artifacts/baseline
    hash_files=(
        model.bin
        training-log.json
        environment.txt
        base-config.ini
        effective-config.json
        summary.json
        report.md
        learning_curve.svg
    )
    sha256sum "${hash_files[@]}" > SHA256SUMS
)

echo "Promoted ${model} and ${log} to artifacts/baseline."
