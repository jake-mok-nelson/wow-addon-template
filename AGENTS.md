# AGENTS.md

Instructions for coding agents working in this World of Warcraft addon repository.

## Repository Structure
- `<AddonName>/` (initially `MyAddon/`) — **Clean shipping addon folder.** Contains only `.toc`, `.lua`, `.xml`, `.tga`, `.blp`, `.ttf`, `.otf`, plus `OFL.txt`/`LICENSE*` if bundled. Never place scripts, screenshots, PNGs, JPGs, or scratch files here.
- `scripts/verify_addon.py` — Off-client verifier (stdlib only): clean folder, TOC `Interface`/`Version`, exact Linux casing, XML well-formedness, TGA headers, static TTF headers + `cmap` glyph coverage, Lua balance, and `16001` anti-patterns.
- `scripts/install.sh` — Safely syncs `<AddonName>/` to WoW `AddOns/<AddonName>` (refuses to target `AddOns/` directly or missing parent directories).
- `Makefile` — Auto-discovers `<AddonName>/<AddonName>.toc` (`test`, `install`, `build`, `clean`).
- `.luacheckrc` — Lua 5.1 lint config (auto-run by `make test` when `luacheck` is installed).
- `.pkgmeta` — `BigWigsMods/packager` config (`package-as`, `move-folders: <AddonName>/<AddonName>: <AddonName>` to avoid double-nesting, and `ignore` list).
- `.github/workflows/ci-release.yml` — Runs `make test` first (fail fast), then headless `wowless` (`elune` taint-aware Lua 5.1; matches `ADDON_LOADED` `true|false` to support `Bindings.xml`) with per-ref `cancel-in-progress: true`. On `main` push with an unreleased `## Version:` (or manual `v*` tag push, skipped while named `MyAddon`), resolves the CurseForge Project ID from `vars.CF_PROJECT_ID` (override) or `## X-Curse-Project-ID:` in `<AddonName>.toc` (before tagging), creates/pushes an annotated `v<version>` tag, and runs `BigWigsMods/packager` `v2.7.0` `release.sh -p "$CF_PROJECT_ID"` with shell-overridden `GITHUB_REF`/`GITHUB_REF_NAME` (prevents `Found future tag` skip) using `GH_API_TOKEN` + `CF_API_TOKEN` (optional: `WAGO_API_TOKEN`, `WOWI_API_TOKEN`).

## Commands
```bash
make test      # Run scripts/verify_addon.py (and luacheck if installed)
make install   # Verify and sync addon to WoW AddOns dir (DEST or WOW_ADDONS_DIR)
make build     # Verify and build dist/<AddonName>-<version>.zip
make clean     # Remove dist/ and __pycache__/
```
- **Reload vs restart:** `.lua`/`.xml` edits apply with `/reload`. Adding/modifying `.tga`, `.blp`, `.ttf`, or `.toc` requires a **full WoW client restart**.
- **Single source of truth for version:** Edit `## Version:` in `<AddonName>.toc` only. `Core.lua` reads `C_AddOns.GetAddOnMetadata(NS.Name, "Version")`, `Makefile` reads the `.toc`, and pushing a new version to `main` automatically creates an annotated tag and publishes to CurseForge (requires `CF_PROJECT_ID` repo var or `## X-Curse-Project-ID:` in `.toc`, plus secret `CF_API_TOKEN`) and GitHub Releases (`release.json`).

## WoW (`16001` / 12.0-Engine) Guardrails
1. **Never mutate Blizzard global tables/strings/colors.** Calling `NORMAL_FONT_COLOR:SetRGB(...)` or rewriting global strings taints combat execution.
2. **No custom fields or `HookScript` on secure combat frames.** Store per-frame state in local weak-keyed tables (`setmetatable({}, { __mode = "k" })`). Wrap `hooksecurefunc` callbacks with `NS.SafeHook`.
3. **Guard secret values.** Check `NS.IsSecret(val)` (`issecretvalue ~= nil and issecretvalue(val)`) before comparing, indexing, or branching on unit/aura values. Skip `EnumerateFrames()` scans during `InCombatLockdown()`.
4. **Lua traps:** Never use `ipairs({ _G.Foo, _G.Bar })` (stops at first `nil`). Never write `cond and boolExpr or true`. Never mix `SecureActionButtonTemplate` with `BackdropTemplate` (use a non-secure parent holder).
5. **Textures & fonts:** Use uncompressed 32-bit RGBA power-of-two `.tga` files, static `.ttf` fonts (no `fvar`), and bundle `OFL.txt` inside the addon folder whenever shipping SIL OFL fonts.
6. **Exact Linux casing:** Match `.toc` and `Media/` paths identically.
7. **Keep `AGENTS.md` accurate:** Update this file whenever drift is found between it and the repo, workflow, or CI behavior.
