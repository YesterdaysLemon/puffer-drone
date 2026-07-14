PYTHON ?= python3

.PHONY: build train full smoke test validate report eval

build:
	docker compose build trainer

train:
	bash scripts/train.sh

full:
	bash scripts/train-full.sh

smoke:
	bash scripts/smoke.sh

test:
	$(PYTHON) -m unittest discover -s tests -v

validate:
	$(PYTHON) -m puffer_drone validate config/drone.ini

report:
	bash scripts/promote-baseline.sh

eval:
	bash scripts/eval-wsl.sh
