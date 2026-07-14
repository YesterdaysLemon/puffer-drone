# Puffer Drone Training Report

- Source: `training-log.json`
- Samples: 5
- Metrics: 41
- Primary metric: `env/perf` (0.752604)
- Effective configuration: `effective-config.json`

## Learning Curve

![Learning curve](learning_curve.svg)

The curve omits null, non-numeric, NaN, and infinite samples.

## Hover Metrics

| Metric | Last finite value |
| --- | ---: |
| `env/hover/perf` | 0.632839 |
| `env/hover/score` | 547.5 |
| `env/hover/ema_dist` | 0.0316877 |
| `env/hover/ema_vel` | 0.096679 |
| `env/hover/ema_omega` | 0.574893 |
| `env/hover/oob` | 0 |
| `env/hover/episode_frac` | 0.745819 |

## Race Metrics

| Metric | Last finite value |
| --- | ---: |
| `env/race/perf` | 0.872368 |
| `env/race/score` | 8.84868 |
| `env/race/rings_passed` | 8.84868 |
| `env/race/ring_collisions` | 4.125 |
| `env/race/completed` | 0.407895 |
| `env/race/oob` | 0.0789474 |
| `env/race/episode_frac` | 0.254181 |

## All Final Metrics

| Metric | Last finite value |
| --- | ---: |
| `SPS` | 1.529e+06 |
| `agent_steps` | 8.86e+07 |
| `uptime` | 58.6286 |
| `epoch` | 676 |
| `env/perf` | 0.752604 |
| `env/score` | 278.175 |
| `env/episode_return` | 450.903 |
| `env/episode_length` | 1266.22 |
| `env/hover/perf` | 0.632839 |
| `env/hover/score` | 547.5 |
| `env/hover/ema_dist` | 0.0316877 |
| `env/hover/ema_vel` | 0.096679 |
| `env/hover/ema_omega` | 0.574893 |
| `env/hover/oob` | 0 |
| `env/hover/episode_frac` | 0.745819 |
| `env/race/perf` | 0.872368 |
| `env/race/score` | 8.84868 |
| `env/race/rings_passed` | 8.84868 |
| `env/race/ring_collisions` | 4.125 |
| `env/race/completed` | 0.407895 |
| `env/race/oob` | 0.0789474 |
| `env/race/episode_frac` | 0.254181 |
| `env/n` | 598 |
| `loss/policy` | -0.0238019 |
| `loss/value` | 5.49906 |
| `loss/entropy` | 1.60544 |
| `loss/total` | 0.587942 |
| `loss/old_kl` | 0.0005282 |
| `loss/kl` | 0.0005743 |
| `loss/clipfrac` | 0.110223 |
| `perf/rollout` | 0.452266 |
| `perf/eval_gpu` | 0.218702 |
| `perf/eval_env` | 0.0329518 |
| `perf/train_misc` | 0.021436 |
| `perf/train_forward` | 0.178514 |
| `perf/train` | 0.19995 |
| `util/gpu_percent` | 59 |
| `util/gpu_mem` | 71.3289 |
| `util/vram_used_gb` | 1.32764 |
| `util/vram_total_gb` | 7.99561 |
| `util/cpu_mem_gb` | 0.929203 |
