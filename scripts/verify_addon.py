#!/usr/bin/env python3
"""Off-client static verifier for World of Warcraft addons (stdlib only)."""
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED_EXTS = {".toc", ".lua", ".xml", ".tga", ".blp", ".ttf", ".otf"}
ALLOWED_EXTRA_NAMES = {"OFL.txt", "LICENSE", "LICENSE.txt", "LICENSE.md"}
REQUIRED_GLYPHS = ["•", "·", "—", "–", "…", "×", "’", "‘", "“", "”"]

failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
        print(f"FAIL: {msg}")
    else:
        print(f"OK:   {msg}")


def find_addon_dir():
    if len(sys.argv) > 1:
        return os.path.abspath(sys.argv[1])
    matches = []
    for entry in sorted(os.listdir(REPO_ROOT)):
        full = os.path.join(REPO_ROOT, entry)
        if os.path.isdir(full) and not entry.startswith("."):
            if os.path.isfile(os.path.join(full, f"{entry}.toc")):
                matches.append(full)
    if len(matches) != 1:
        print(f"FAIL: Expected 1 <AddonName>/<AddonName>.toc folder, found {matches}")
        sys.exit(1)
    return matches[0]


def verify_cleanliness_and_toc(addon_dir, addon_name):
    stray = []
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            ext = os.path.splitext(f)[1].lower()
            if ext not in ALLOWED_EXTS and f not in ALLOWED_EXTRA_NAMES:
                stray.append(os.path.relpath(os.path.join(root, f), addon_dir))
    check(len(stray) == 0, f"Shipping folder clean (stray={stray})")

    toc_path = os.path.join(addon_dir, f"{addon_name}.toc")
    check(os.path.isfile(toc_path), f"{addon_name}.toc exists")
    if not os.path.isfile(toc_path):
        return

    lines = [ln.strip() for ln in open(toc_path, encoding="utf-8") if ln.strip()]
    iface_line = next((ln for ln in lines if ln.startswith("## Interface:")), "")
    check(re.match(r"^## Interface:\s*\d+(?:\s*,\s*\d+)*$", iface_line) is not None,
          f"TOC declares numeric Interface (found: {iface_line!r})")
    ver_line = next((ln for ln in lines if ln.startswith("## Version:")), "")
    check(re.match(r"^## Version:\s*\d+\.\d+\.\d+$", ver_line) is not None,
          f"TOC declares semver Version (found: {ver_line!r})")

    for ln in lines:
        if ln.startswith("#"):
            continue
        full = os.path.join(addon_dir, ln.replace("\\", os.sep))
        check(os.path.isfile(full), f"TOC entry exact-case exists: {ln}")


def verify_xml(addon_dir):
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if not f.lower().endswith(".xml"):
                continue
            fp = os.path.join(root, f)
            rel = os.path.relpath(fp, addon_dir)
            src = open(fp, encoding="utf-8").read()
            try:
                ET.fromstring(src)
                check(True, f"{rel} well-formed XML")
            except ET.ParseError as exc:
                check(False, f"{rel} well-formed XML ({exc})")
            if f.lower() == "bindings.xml":
                check(re.search(r"<Binding\b[^>]*/>", src) is None,
                      f"{rel} uses non-self-closing <Binding></Binding> tags")


def verify_tgas(addon_dir):
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if not f.lower().endswith(".tga"):
                continue
            fp = os.path.join(root, f)
            rel = os.path.relpath(fp, addon_dir)
            raw = open(fp, "rb").read()
            if len(raw) < 18:
                check(False, f"{rel} valid TGA header")
                continue
            img_type = raw[2]
            w, h = struct.unpack_from("<HH", raw, 12)
            bpp = raw[16]
            pot = w > 0 and h > 0 and (w & (w - 1)) == 0 and (h & (h - 1)) == 0
            check(img_type == 2 and bpp == 32, f"{rel} uncompressed 32-bit TGA (type={img_type}, bpp={bpp})")
            check(pot, f"{rel} power-of-two size ({w}x{h})")


def read_ttf_codepoints(data):
    nt = struct.unpack(">H", data[4:6])[0] if len(data) >= 6 else 0
    cmap_off = None
    for i in range(nt):
        base = 12 + i * 16
        if base + 16 > len(data):
            break
        tag, _, offset, _ = struct.unpack(">4sIII", data[base:base + 16])
        if tag == b"cmap":
            cmap_off = offset
            break
    if cmap_off is None:
        return set()
    _, num_tables = struct.unpack(">HH", data[cmap_off:cmap_off + 4])
    cps = set()
    for i in range(num_tables):
        base = cmap_off + 4 + i * 8
        pid, eid, sub_off = struct.unpack(">HHI", data[base:base + 8])
        if (pid, eid) not in ((3, 1), (0, 3), (0, 4)):
            continue
        p = cmap_off + sub_off
        fmt = struct.unpack(">H", data[p:p + 2])[0]
        if fmt != 4:
            continue
        seg_count = struct.unpack(">H", data[p + 6:p + 8])[0] // 2
        ends = struct.unpack(f">{seg_count}H", data[p + 14:p + 14 + 2 * seg_count])
        starts_off = p + 16 + 2 * seg_count
        starts = struct.unpack(f">{seg_count}H", data[starts_off:starts_off + 2 * seg_count])
        deltas_off = starts_off + 2 * seg_count
        deltas = struct.unpack(f">{seg_count}h", data[deltas_off:deltas_off + 2 * seg_count])
        id_range_off = deltas_off + 2 * seg_count
        id_ranges = struct.unpack(f">{seg_count}H", data[id_range_off:id_range_off + 2 * seg_count])
        for s in range(seg_count):
            start, end, delta, ro = starts[s], ends[s], deltas[s], id_ranges[s]
            if start == 0xFFFF:
                continue
            for cp in range(start, end + 1):
                if ro == 0:
                    gid = (cp + delta) & 0xFFFF
                else:
                    gid_pos = id_range_off + 2 * s + ro + 2 * (cp - start)
                    if gid_pos + 2 > len(data):
                        continue
                    gid = struct.unpack(">H", data[gid_pos:gid_pos + 2])[0]
                    if gid != 0:
                        gid = (gid + delta) & 0xFFFF
                if gid != 0:
                    cps.add(cp)
    return cps


def has_fvar_table(data):
    nt = struct.unpack(">H", data[4:6])[0] if len(data) >= 6 else 0
    for i in range(nt):
        base = 12 + i * 16
        if base + 4 <= len(data) and data[base:base + 4] == b"fvar":
            return True
    return False


def verify_fonts(addon_dir):
    ttf_files = []
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if f.lower().endswith(".ttf"):
                ttf_files.append(os.path.join(root, f))
    if not ttf_files:
        return

    all_cps = None
    for fp in ttf_files:
        rel = os.path.relpath(fp, addon_dir)
        data = open(fp, "rb").read()
        ok_magic = data[:4] == b"\x00\x01\x00\x00"
        ok_static = not has_fvar_table(data)
        check(ok_magic and ok_static, f"{rel} static TTF (magic={data[:4]!r}, fvar={not ok_static})")
        cps = read_ttf_codepoints(data)
        missing = [ch for ch in REQUIRED_GLYPHS if ord(ch) not in cps]
        check(len(missing) == 0, f"{rel} covers required glyphs (missing={missing})")
        all_cps = cps if all_cps is None else (all_cps & cps)

    if all_cps:
        bad = []
        for root, _, files in os.walk(addon_dir):
            for f in sorted(files):
                if not f.endswith(".lua"):
                    continue
                fp = os.path.join(root, f)
                rel = os.path.relpath(fp, addon_dir)
                src = open(fp, encoding="utf-8").read()
                for m in re.finditer(r'(["\'])(?:\\.|(?!\1).)*\1', src):
                    for ch in m.group(0)[1:-1]:
                        if ord(ch) > 127 and ord(ch) not in all_cps:
                            bad.append(f"{rel}:{ch}({hex(ord(ch))})")
        check(len(bad) == 0, f"Lua non-ASCII literals covered by bundled TTFs (missing={sorted(set(bad))})")


def strip_lua_comments_and_strings(src):
    out = []
    i, n = 0, len(src)
    while i < n:
        if src[i:i + 4] == "--[[":
            end = src.find("]]", i + 4)
            i = n if end == -1 else end + 2
        elif src[i:i + 2] == "--":
            end = src.find("\n", i + 2)
            i = n if end == -1 else end
        elif src[i] in ('"', "'"):
            q = src[i]
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                elif src[i] == q:
                    i += 1
                    break
                else:
                    i += 1
            out.append('""')
        elif src[i:i + 2] == "[[":
            end = src.find("]]", i + 2)
            i = n if end == -1 else end + 2
            out.append('""')
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def verify_lua(addon_dir):
    lua_files = []
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if f.endswith(".lua"):
                lua_files.append(os.path.join(root, f))
    check(len(lua_files) > 0, f"Found {len(lua_files)} Lua files")

    for fp in lua_files:
        rel = os.path.relpath(fp, addon_dir)
        src = open(fp, encoding="utf-8").read()
        code = strip_lua_comments_and_strings(src)

        check("SetRaidTarget(" not in code, f"{rel} has no SetRaidTarget")
        check(re.search(r"ipairs\s*\(\s*\{\s*_G\.", code) is None, f"{rel} has no ipairs({{_G...}}) nil-hole trap")
        check(not ("SecureActionButtonTemplate" in src and "BackdropTemplate" in src),
              f"{rel} does not mix SecureActionButtonTemplate and BackdropTemplate")
        if "GetMouseFocus" in code:
            check("GetMouseFoci" in code, f"{rel} guards GetMouseFocus with GetMouseFoci")

        pairs = {"(": ")", "[": "]", "{": "}"}
        stack = []
        balanced = True
        for ch in code:
            if ch in pairs:
                stack.append(pairs[ch])
            elif ch in pairs.values():
                if not stack or stack.pop() != ch:
                    balanced = False
                    break
        check(balanced and not stack, f"{rel} brackets balanced")

        tokens = re.findall(r"\b(?:function|if|for|while|repeat|end|until)\b", code)
        depth = 0
        for tok in tokens:
            if tok in ("function", "if", "for", "while", "repeat"):
                depth += 1
            elif tok in ("end", "until"):
                depth -= 1
        check(depth == 0, f"{rel} Lua block depth == 0 (got {depth})")


def main():
    addon_dir = find_addon_dir()
    addon_name = os.path.basename(addon_dir)
    print(f"Verifying addon: {addon_name} ({addon_dir})")
    verify_cleanliness_and_toc(addon_dir, addon_name)
    verify_xml(addon_dir)
    verify_tgas(addon_dir)
    verify_fonts(addon_dir)
    verify_lua(addon_dir)
    if failures:
        print(f"\nFAILED ({len(failures)} checks):")
        for f in failures:
            print(f"  - {f}")
        sys.exit(1)
    print("\nALL AUTOMATED CHECKS PASSED")


if __name__ == "__main__":
    main()
