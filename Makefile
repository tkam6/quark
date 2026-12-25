.PHONY: all help run-src run build release debug test lint check clean

PYTHON ?= $(shell which python3)
PC := $(PYTHON) -BOO ./dev/pc.py
PC_ARGS ?=

all: build

help:
	@grep -E '^[a-z-]+:.*' $(lastword $(MAKEFILE_LIST))

run-src:
	$(PYTHON) -BOO ./src/main.py $(ARGS)

run:
	$(PC) -r $(PC_ARGS)

build: test
	$(PC) $(PC_ARGS)

release: test
	$(PC) -e release $(PC_ARGS)

debug: test
	$(PC) -e debug $(PC_ARGS)

test:
	$(PYTHON) -m unittest discover -s ./tests/ -v

lint:
	$(PYTHON) -m ruff check --color=always ./src/ ./dev/ ./tests/

check:
	@$(MAKE) --no-print-directory -k lint test

clean:
	rm -rf ./build/ ./tmp/ ./.ruff_cache/
	find ./src/ ./dev/ ./tests/ -name __pycache__ -type d -prune -exec rm -rf {} +
