TOC     := $(firstword $(wildcard */*.toc))
ADDON   := $(if $(TOC),$(patsubst %/,%,$(dir $(TOC))),)
VERSION := $(if $(TOC),$(shell awk '/^## Version:/ {sub(/^## Version:[[:space:]]*/, ""); sub(/[[:space:]\r]*$$/, ""); print; exit}' "$(TOC)"),)
DIST    := dist
ZIP     := $(DIST)/$(ADDON)-$(VERSION).zip
PYTHON  ?= python3

export DEST

.DEFAULT_GOAL := help
.PHONY: help test install build clean

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*##"}; {printf "  %-10s %s\n", $$1, $$2}'

test: ## Run off-client static checks (plus luacheck if installed)
	@test -n "$(ADDON)" || { echo "ERROR: Could not find <AddonName>/<AddonName>.toc"; exit 1; }
	$(PYTHON) scripts/verify_addon.py "$(ADDON)"
	@if command -v luacheck >/dev/null 2>&1; then luacheck "$(ADDON)"; else echo "NOTE: luacheck not installed (skipping Lua lint)"; fi

install: test ## Verify and sync addon to WoW AddOns directory
	./scripts/install.sh

build: test ## Package clean release ZIP under dist/
	@test -n "$(VERSION)" || { echo "ERROR: Could not read ## Version: from $(TOC)"; exit 1; }
	mkdir -p "$(DIST)"
	rm -f "$(ZIP)"
	zip -ry "$(ZIP)" "$(ADDON)"
	unzip -l "$(ZIP)"

clean: ## Remove build artifacts and Python cache
	rm -rf "$(DIST)" __pycache__ scripts/__pycache__
