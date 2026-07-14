# Puffer Drone

[![CI](https://github.com/YesterdaysLemon/puffer-drone/actions/workflows/ci.yml/badge.svg)](https://github.com/YesterdaysLemon/puffer-drone/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![PufferLib 4.0](https://img.shields.io/badge/PufferLib-4.0-00bbbb.svg)](https://github.com/PufferAI/PufferLib)

Train one compact policy to stabilize a Crazyflie-style quadrotor and race it
through randomized rings in 3D. The simulator runs native C physics at 500 Hz,
the policy acts at 100 Hz, and PufferLib batches 2,048 drones for GPU training.

This repository owns the reproducible layer around PufferLib's official
`ocean/drone` environment: a pinned upstream revision, container toolchain,
training profiles, validation, reporting, and a measured baseline. It does not
pretend a toy point mass is a quadrotor.

## What is being learned?

The policy observes 21 values: body velocity, angular velocity, orientation,
coarse and fine body-frame target vectors, target orientation, and task type.
It outputs four continuous motor commands in `[-1, 1]`. PufferLib maps zero to
hover RPM, applies motor lag and rigid-body dynamics, and trains hover plus
procedural ten-ring race episodes with 5% physics randomization.

| Item | Value |
| --- | --- |
| PufferLib | `4.0` pinned at `373723f10be77e175a879223d872bd92a57a8fc4` |
| Parallel agents | 2,048 |
| Control / physics | 100 Hz / 500 Hz |
| Policy | 2 layers, 64 hidden units |
| Default run | 40M agent steps |
| Reference run | 88,650,750 agent steps |
| Tasks | target hover + randomized 3D ring race |

## Measured baseline

![Measured Puffer Drone learning curves](artifacts/baseline/learning_curve.svg)

The checked-in reference was trained from scratch on an RTX 4060 on
2026-07-14. PufferLib completed 88,604,672 vectorized agent steps in 58.6
seconds of trainer uptime (1.53M SPS) and then evaluated 598 episodes.

| Final evaluation metric | Result |
| --- | ---: |
| Rings passed per 10-ring race | **8.849** |
| Full race completion | **40.8%** |
| Race out-of-bounds | **7.9%** |
| Hover position EMA | **0.032 m** |
| Hover out-of-bounds | **0.0%** |
| Overall normalized performance | **0.753** |

The raw log, 105 KB policy checkpoint, starting INI, exact effective run
configuration, validated container environment, report, summary, learning
curve, and hashes are all in
[`artifacts/baseline`](artifacts/baseline). These are results from the configured
procedural evaluation distribution, not real-world flight claims.

## Run it

Requirements: Docker with the Compose plugin, an NVIDIA GPU, and a driver that
supports CUDA 13.0. On Windows, Docker Desktop with the WSL2 backend works.
The checked-in image targets Ada (`sm_89`, including the RTX 40 series); set the
`NVCC_ARCH` build argument in `compose.yaml` for a different GPU architecture.

```bash
git clone https://github.com/YesterdaysLemon/puffer-drone.git
cd puffer-drone
docker compose build trainer
bash scripts/smoke.sh
```

The first build creates the pinned CUDA/PufferLib image. Later runs reuse it.
Training output is written under `artifacts/checkpoints/` and `artifacts/logs/`.

```bash
# 40M-step baseline profile
bash scripts/train.sh

# Upstream-scale 88.65M-step reference profile
bash scripts/train-full.sh

# Pure racing (skip hover task)
bash scripts/train.sh --env.hover-frac 0 --env.race-frac 1
```

All PufferLib config values can be overridden with its section-qualified CLI
syntax, such as `--train.total-timesteps 5000000` or
`--vec.total-agents 1024 --train.minibatch-size 8192`.

## Inspect results

Promote the newest run into a portable report:

```bash
bash scripts/promote-baseline.sh
```

That command writes a Markdown report, JSON summary, resolved run configuration,
dependency-free SVG curve, checkpoint, raw PufferLib log, starting INI, and
SHA-256 manifest to `artifacts/baseline/`. The environment record describes the
image used to validate and promote the checkpoint; the resolved parameters in
`effective-config.json` come directly from the training log.

On WSL2 with WSLg, render the newest trained checkpoint, or the included
reference checkpoint on a fresh clone:

```bash
bash scripts/eval-wsl.sh
```

The renderer opens PufferLib's 3D race view. Press `I` for inspect mode, `F` to
follow a drone, `A`/`D` to switch drones, and drag or scroll to move the camera.

## Verify the repository

The reporting tools use only the Python standard library.

```bash
python -m puffer_drone validate config/drone.ini
python -m unittest discover -s tests -v
python -m puffer_drone report artifacts/logs/drone/<run>.json \
  --output-dir artifacts/runs/report
```

CI validates the native vectorization/training invariants, exercises report
generation, compiles Python sources, and verifies published artifact checksums.
GPU training remains an explicit local job so a passing CI badge never implies
that an unmeasured policy learned to fly.

## Design choices

- **PufferLib native environment:** v4 removed the old Python/Gym emulation
  path. `ocean/drone` is the maintained high-throughput API and includes the
  real continuous-control task requested here.
- **Pinned source:** the container checks the exact upstream commit before it
  builds, preventing a moving `main` branch from changing results silently.
- **Two skills, one policy:** hover teaches stabilization while ring racing
  requires 3D target tracking. Task fractions are normalized across native
  simulator instances.
- **Honest artifacts:** a baseline is only published with its config, raw log,
  checkpoint, derived metrics, and hashes.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream attribution.
PufferLib and this harness are MIT licensed.
