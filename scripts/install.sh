#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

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
TOC_BASE="$(basename "${TOCS[0]}" .toc)"
if [[ "${TOC_BASE}" != "${ADDON}" ]]; then
    echo "ERROR: TOC filename '${TOC_BASE}.toc' does not match folder name '${ADDON}'." >&2
    exit 1
fi
SRC="${ADDON_DIR}/"

# Default target assumes Linux + Steam Proton WoW Forever (_forever_).
# Override with DEST=/path/to/AddOns/<AddonName> or WOW_ADDONS_DIR=/path/to/AddOns.
DEFAULT_DEST="${HOME}/.local/share/Steam/steamapps/compatdata/3174032565/pfx/drive_c/Program Files (x86)/World of Warcraft/_forever_/Interface/AddOns/${ADDON}"
RAW_DEST="${1:-${DEST:-${WOW_ADDONS_DIR:+${WOW_ADDONS_DIR%/}/${ADDON}}}}"
RAW_DEST="${RAW_DEST:-${DEFAULT_DEST}}"
RAW_DEST="${RAW_DEST%/}"

if [[ -z "${RAW_DEST}" || "${RAW_DEST}" == "/" ]]; then
    echo "ERROR: Invalid install destination '${RAW_DEST}'." >&2
    exit 1
fi

if [[ -L "${RAW_DEST}" ]]; then
    echo "ERROR: Refusing to install to symlink '${RAW_DEST}'." >&2
    exit 1
fi

if [[ "$(basename "${RAW_DEST}")" != "${ADDON}" ]]; then
    echo "ERROR: Refusing to install to '${RAW_DEST}' (target path must end in /${ADDON}, not AddOns/)." >&2
    exit 1
fi

PARENT_RAW="$(dirname "${RAW_DEST}")"
if [[ ! -d "${PARENT_RAW}" ]]; then
    echo "ERROR: Parent AddOns directory does not exist: '${PARENT_RAW}'" >&2
    echo "Pass DEST='/path/to/Interface/AddOns/${ADDON}' or WOW_ADDONS_DIR='/path/to/Interface/AddOns'." >&2
    exit 1
fi

PARENT_REAL="$(cd "${PARENT_RAW}" && pwd -P)"
DEST="${PARENT_REAL}/${ADDON}"

if [[ "${DEST}" == "${REPO_ROOT}"* || "${REPO_ROOT}" == "${DEST}"* ]]; then
    echo "ERROR: Refusing to install into repository path '${DEST}'." >&2
    exit 1
fi

if [[ "${FORCE_INSTALL:-0}" != "1" && "$(basename "${PARENT_REAL}")" != "AddOns" ]]; then
    echo "ERROR: Refusing to install to '${DEST}' (parent directory is not named 'AddOns')." >&2
    echo "Set FORCE_INSTALL=1 only if you intentionally use a non-standard directory name." >&2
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
