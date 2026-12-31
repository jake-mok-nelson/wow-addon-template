TOC     := $(firstword $(wildcard */*.toc))
ADDON   := $(if $(TOC),$(patsubst %/,%,$(dir $(TOC))),)
VERSION := $(if $(TOC),$(shell awk '/^## Version:/ {print $$3}' $(TOC)),)
DIST    := dist
ZIP     := $(DIST)/$(ADDON)-$(VERSION).zip
PYTHON  ?= python3

.DEFAULT_GOAL := help
.PHONY: help test install build clean

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*##"}; {printf "  %-10s %s\n", $$1, $$2}'

test: ## Run off-client static checks (plus luacheck if installed)
	@test -n "$(ADDON)" || { echo "ERROR: Could not find <AddonName>/<AddonName>.toc"; exit 1; }
	$(PYTHON) scripts/verify_addon.py $(ADDON)
	@if command -v luacheck >/dev/null 2>&1; then luacheck $(ADDON); else echo "NOTE: luacheck not installed (skipping Lua lint)"; fi

install: test ## Verify and sync addon to WoW AddOns directory
	./scripts/install.sh $(if $(DEST),"$(DEST)",)

build: test ## Package clean release ZIP under dist/
	mkdir -p $(DIST)
	rm -f $(ZIP)
	zip -r $(ZIP) $(ADDON)
	unzip -l $(ZIP)

clean: ## Remove build artifacts and Python cache
	rm -rf $(DIST) scripts/__pycache__
