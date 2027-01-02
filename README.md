# wow-addon-template

Reusable template repository for **World of Warcraft** addons (defaulting to **WoW Forever `## Interface: 16001`**) with:
- Fast local off-client verification (`scripts/verify_addon.py`, stdlib Python 3 + optional `luacheck`)
- Safe `make install` with `AddOns/` overwrite protection and `DEST` / `WOW_ADDONS_DIR` overrides
- Single-source-of-truth versioning (`<AddonName>.toc` → `C_AddOns.GetAddOnMetadata` → `Makefile` → GitHub Release)
- GitHub Actions CI running cheap static checks first, then headless **`wowless`** (`elune` taint-aware Lua 5.1)
- Automatic serialized releases via **`BigWigsMods/packager@v2.7.0`** (GitHub Releases + `release.json`, plus optional CurseForge / Wago / WoWInterface) whenever `## Version:` in `.toc` has no matching `v<version>` tag or a `v*` tag is pushed

## Use This Template
1. Click **Use this template** → create your new repository.
2. Rename `MyAddon/` and `MyAddon/MyAddon.toc` to your addon name (`^[A-Za-z0-9_]+$`), then update:
   - `<AddonName>/<AddonName>.toc` (`## Interface:`, `## Title:`, `## Notes:`, `## Author:`, `## Version: 0.1.0`, `## SavedVariables:`)
   - `<AddonName>/Core.lua` (global table name, `"MyAddon"` fallback, `SavedVariables` table, `RunSelfTests`, slash command `/myaddon`)
   - `.luacheckrc` (`globals`) and `.pkgmeta` (`package-as` and `move-folders: <AddonName>/<AddonName>: <AddonName>`)
3. If targeting another WoW flavor instead of WoW Forever, update `## Interface:` in the `.toc` and `WOWLESS_PRODUCT` in `.github/workflows/ci-release.yml` (`wow`, `wow_classic_era`, `wow_classic`, `wowf`), and verify `WOWLESS_REF` supports that build.
4. Set the CurseForge Project ID either via `## X-Curse-Project-ID: <id>` in your `.toc` or the `CF_PROJECT_ID` repository variable (overrides `.toc`), and set the `CF_API_TOKEN` secret in GitHub repo **Settings → Secrets and variables → Actions**. Releases fail before tagging if no numeric ID is found. (Optional secrets: `WAGO_API_TOKEN`, `WOWI_API_TOKEN`.)
5. Push to `main` — CI runs `make test` + `wowless`, creates an annotated `v0.1.0` tag, and publishes via `BigWigsMods/packager` (auto-release is skipped while the folder is still named `MyAddon`, so your first release after renaming won't collide with `v0.1.0`). You can also push `v*` tags directly.

> `Makefile`, `scripts/install.sh`, `scripts/verify_addon.py`, and `.github/workflows/ci-release.yml` all **auto-detect** the single `<AddonName>/<AddonName>.toc` directory.

## Commands
```bash
make test      # Run scripts/verify_addon.py (plus luacheck if installed)
make install   # Verify and sync addon to WoW AddOns directory
make build     # Verify and package dist/<AddonName>-<version>.zip
make clean     # Remove dist/ and __pycache__/

# Override target directory (DEST must end in .../<AddonName> — install.sh uses rsync --delete)
make install DEST="/path/to/Interface/AddOns/MyAddon"
# Or pass the parent AddOns folder via env var (appends /<AddonName> automatically)
WOW_ADDONS_DIR="/path/to/Interface/AddOns" make install

# Optional Lua 5.1 static linting (Ubuntu/Debian)
sudo apt install -y lua-check lua5.1
```

- **Default install path assumption:** `make install` defaults to Linux + Steam Proton (`~/.local/share/Steam/steamapps/compatdata/3174032565/pfx/drive_c/Program Files (x86)/World of Warcraft/_forever_/Interface/AddOns/<AddonName>`). It refuses to run if the parent `AddOns/` directory doesn't exist or if `DEST` doesn't end in `/<AddonName>`.
- **Reload vs restart:** `.lua`/`.xml` edits apply on `/reload`; new/modified `.tga`, `.blp`, `.ttf`, or `.toc` files require a full WoW client restart.
- **Bundled fonts:** If you add SIL OFL fonts, include `OFL.txt` inside the addon folder (allowed by `verify_addon.py`).

## Repo Layout
- `MyAddon/` — Clean shipping addon folder (only runtime files + optional `OFL.txt`/`LICENSE*`)
- `Makefile` — Test, install, package (`dist/`), and clean targets
- `.luacheckrc` — Lua 5.1 + WoW lint config
- `.pkgmeta` — `BigWigsMods/packager` config (`package-as`, `move-folders` to flatten `<AddonName>/<AddonName>`, and `ignore` list)
- `AGENTS.md` — Repo rules and WoW `16001` / 12.0-engine guardrails for coding agents
- `scripts/install.sh` — Safe sync script into `Interface/AddOns/<AddonName>`
- `scripts/verify_addon.py` — Stdlib-only off-client verifier (cleanliness, TOC, XML, TGA, TTF `cmap`, Lua balance & `16001` checks)
- `.github/workflows/ci-release.yml` — Fail-fast `test` (`make test` → `wowless`, per-ref cancel-in-progress) + serialized `release` via `BigWigsMods/packager@v2.7.0` on TOC-version drift or `v*` tag push

## CI Notes
- `wowless` is pinned to a tested commit SHA (`WOWLESS_REF`) and caches `wowless/vcpkg-cache`. The first run compiles `vcpkg` dependencies (~8 min); subsequent runs reuse the cache.
- Because `wowless` calls `os.exit(0)` on Lua errors, the workflow inspects `wowless.log` directly for `ADDON_LOADED`, `error:` lines, and `warning:.*<AddonName>` lines, and always uploads `wowless.log` as an artifact.
- In-game testing is still required for visual rendering, real combat taint, and third-party addon coexistence.
