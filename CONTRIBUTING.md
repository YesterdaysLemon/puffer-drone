# Contributing

Keep runs reproducible: record the PufferLib commit, complete INI config, seed,
GPU, driver, and final PufferLib JSON log with any result. Configuration changes
should pass `make validate`; Python tooling changes should pass `make test`.

Do not commit ad-hoc checkpoints or raw logs. Promote only an intentional,
documented baseline with `scripts/promote-baseline.sh` and include its generated
checksums.

Changes to the simulator belong upstream in PufferLib unless this project has a
clear benchmark-specific reason to carry a patch.
