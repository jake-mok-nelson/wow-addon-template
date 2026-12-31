#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Auto-detect the single <AddonName>/<AddonName>.toc folder
shopt -s nullglob
TOCS=("${REPO_ROOT}"/*/*.toc)
shopt -u nullglob
if [[ ${#TOCS[@]} -ne 1 ]]; then
    echo "ERROR: Expected exactly 1 <AddonName>/<AddonName>.toc folder, found ${#TOCS[@]}." >&2
    exit 1
fi
ADDON_DIR="$(dirname "${TOCS[0]}")"
ADDON="$(basename "${ADDON_DIR}")"
SRC="${ADDON_DIR}/"

# Default target assumes Linux + Steam Proton WoW Forever (_forever_).
# Override with DEST=/path/to/AddOns/<AddonName> or WOW_ADDONS_DIR=/path/to/AddOns.
DEFAULT_DEST="${HOME}/.local/share/Steam/steamapps/compatdata/3174032565/pfx/drive_c/Program Files (x86)/World of Warcraft/_forever_/Interface/AddOns/${ADDON}"
DEST="${1:-${WOW_ADDONS_DIR:+${WOW_ADDONS_DIR%/}/${ADDON}}}"
DEST="${DEST:-${DEFAULT_DEST}}"
DEST="${DEST%/}"

if [[ "$(basename "${DEST}")" != "${ADDON}" ]]; then
    echo "ERROR: Refusing to install to '${DEST}' (target path must end in /${ADDON}, not AddOns/)." >&2
    exit 1
fi

PARENT="$(dirname "${DEST}")"
if [[ ! -d "${PARENT}" ]]; then
    echo "ERROR: Parent AddOns directory does not exist: '${PARENT}'" >&2
    echo "Pass DEST='/path/to/Interface/AddOns/${ADDON}' or WOW_ADDONS_DIR='/path/to/Interface/AddOns'." >&2
    exit 1
fi

mkdir -p "${DEST}"
if command -v rsync >/dev/null 2>&1; then
    rsync -a --delete "${SRC}" "${DEST}/"
else
    rm -rf "${DEST:?}/"*
    cp -a "${SRC}." "${DEST}/"
fi

echo "Installed ${ADDON} -> ${DEST}"
