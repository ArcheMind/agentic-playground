PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
NODE ?= node
RUN ?=
RUN_DIR = runs/$(RUN)

.PHONY: verify setup prepare preflight benchmark analyze require-run

verify:
	$(PYTHON) tools/verify.py

setup:
	$(PYTHON) -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt
	npm ci --ignore-scripts

require-run:
	@test -n "$(RUN)" || (echo 'Set RUN to a new unique namespace, e.g. RUN=20261116-my-machine-01'; exit 1)

prepare: require-run
	$(PYTHON) tools/prepare.py "$(RUN)"
	$(PYTHON) "$(RUN_DIR)/generate.py"

preflight: require-run
	$(NODE) "$(RUN_DIR)/run.mjs" preflight

benchmark: require-run
	$(NODE) "$(RUN_DIR)/run.mjs" benchmark

analyze: require-run
	$(PYTHON) "$(RUN_DIR)/analyze.py"
