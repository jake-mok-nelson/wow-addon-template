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


def read_utf8(path, label):
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        return raw.decode("utf-8"), raw
    except UnicodeDecodeError as exc:
        check(False, f"{label} is valid UTF-8 ({exc})")
        return None, None


def has_exact_case_path(base_dir, rel_path):
    parts = [p for p in rel_path.split("/") if p]
    cur = base_dir
    for part in parts:
        try:
            entries = os.listdir(cur)
        except OSError:
            return False
        if part not in entries:
            return False
        cur = os.path.join(cur, part)
    return os.path.isfile(cur)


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
    symlinks = []
    has_fonts = False
    has_font_license = False
    for root, dirs, files in os.walk(addon_dir, followlinks=False):
        for d in list(dirs):
            dp = os.path.join(root, d)
            if os.path.islink(dp):
                symlinks.append(os.path.relpath(dp, addon_dir))
                dirs.remove(d)
        for f in sorted(files):
            fp = os.path.join(root, f)
            rel = os.path.relpath(fp, addon_dir)
            if os.path.islink(fp):
                symlinks.append(rel)
                continue
            ext = os.path.splitext(f)[1].lower()
            if ext in (".ttf", ".otf"):
                has_fonts = True
            if f in ALLOWED_EXTRA_NAMES:
                has_font_license = True
            if ext not in ALLOWED_EXTS and f not in ALLOWED_EXTRA_NAMES:
                stray.append(rel)
    check(len(symlinks) == 0, f"Shipping folder has no symlinks (found={symlinks})")
    check(len(stray) == 0, f"Shipping folder clean (stray={stray})")
    if has_fonts:
        check(has_font_license, "Bundled fonts include license text (OFL.txt / LICENSE)")

    toc_path = os.path.join(addon_dir, f"{addon_name}.toc")
    check(os.path.isfile(toc_path), f"{addon_name}.toc exists")
    if not os.path.isfile(toc_path):
        return

    text, raw = read_utf8(toc_path, f"{addon_name}.toc")
    if text is None:
        return
    check(b"\r\n" not in raw, f"{addon_name}.toc uses LF line endings")

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    iface_lines = [ln for ln in lines if ln.startswith("## Interface:")]
    check(len(iface_lines) == 1 and re.match(r"^## Interface:\s+\d+(?:\s*,\s*\d+)*$", iface_lines[0]) is not None,
          f"TOC declares single numeric Interface with space (found: {iface_lines!r})")

    ver_lines = [ln for ln in lines if ln.startswith("## Version:")]
    check(len(ver_lines) == 1 and re.match(r"^## Version:\s+\d+\.\d+\.\d+$", ver_lines[0]) is not None,
          f"TOC declares single semver Version with space (found: {ver_lines!r})")

    for ln in lines:
        if ln.startswith("#"):
            continue
        # Strip optional WoW conditional load suffix like [AllowLoadGameType forever]
        entry = re.sub(r"\s*\[[^\]]+\]\s*$", "", ln).replace("\\", "/")
        check(not entry.startswith("/") and ".." not in entry.split("/"),
              f"TOC entry is safe relative path: {ln}")
        check(has_exact_case_path(addon_dir, entry), f"TOC entry exact-case exists: {ln}")


def verify_xml(addon_dir):
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if not f.lower().endswith(".xml"):
                continue
            fp = os.path.join(root, f)
            rel = os.path.relpath(fp, addon_dir)
            src, _ = read_utf8(fp, rel)
            if src is None:
                continue
            try:
                ET.fromstring(src)
                check(True, f"{rel} well-formed XML")
            except ET.ParseError as exc:
                check(False, f"{rel} well-formed XML ({exc})")
            if f.lower() == "bindings.xml":
                no_comments = re.sub(r"<!--.*?-->", "", src, flags=re.S)
                check(re.search(r"<Binding\b[^>]*/>", no_comments) is None,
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
            id_len, cmap_type, img_type = raw[0], raw[1], raw[2]
            w, h = struct.unpack_from("<HH", raw, 12)
            bpp = raw[16]
            pot = w > 0 and h > 0 and (w & (w - 1)) == 0 and (h & (h - 1)) == 0
            expected_len = 18 + id_len + (w * h * 4)
            check(cmap_type == 0 and img_type == 2 and bpp == 32,
                  f"{rel} uncompressed 32-bit TGA (cmap={cmap_type}, type={img_type}, bpp={bpp})")
            check(pot, f"{rel} power-of-two size ({w}x{h})")
            check(len(raw) >= expected_len, f"{rel} pixel data length ({len(raw)} >= {expected_len})")


def read_font_codepoints(data):
    if len(data) < 12:
        return set()
    nt = struct.unpack_from(">H", data, 4)[0]
    cmap_off = None
    for i in range(nt):
        base = 12 + i * 16
        if base + 16 > len(data):
            break
        tag, _, offset, _ = struct.unpack_from(">4sIII", data, base)
        if tag == b"cmap":
            cmap_off = offset
            break
    if cmap_off is None or cmap_off + 4 > len(data):
        return set()
    _, num_tables = struct.unpack_from(">HH", data, cmap_off)
    cps = set()
    for i in range(num_tables):
        base = cmap_off + 4 + i * 8
        if base + 8 > len(data):
            break
        pid, eid, sub_off = struct.unpack_from(">HHI", data, base)
        if (pid, eid) not in ((3, 1), (3, 10), (0, 3), (0, 4)):
            continue
        p = cmap_off + sub_off
        if p + 2 > len(data):
            continue
        fmt = struct.unpack_from(">H", data, p)[0]
        if fmt == 4 and p + 16 <= len(data):
            seg_count = struct.unpack_from(">H", data, p + 6)[0] // 2
            ends_off = p + 14
            starts_off = ends_off + 2 * seg_count + 2
            deltas_off = starts_off + 2 * seg_count
            id_range_off = deltas_off + 2 * seg_count
            if id_range_off + 2 * seg_count > len(data):
                continue
            ends = struct.unpack_from(f">{seg_count}H", data, ends_off)
            starts = struct.unpack_from(f">{seg_count}H", data, starts_off)
            deltas = struct.unpack_from(f">{seg_count}h", data, deltas_off)
            id_ranges = struct.unpack_from(f">{seg_count}H", data, id_range_off)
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
                        gid = struct.unpack_from(">H", data, gid_pos)[0]
                        if gid != 0:
                            gid = (gid + delta) & 0xFFFF
                    if gid != 0:
                        cps.add(cp)
        elif fmt == 12 and p + 16 <= len(data):
            num_groups = struct.unpack_from(">I", data, p + 12)[0]
            gbase = p + 16
            for g in range(num_groups):
                off = gbase + g * 12
                if off + 12 > len(data):
                    break
                start_cp, end_cp, start_gid = struct.unpack_from(">III", data, off)
                if start_gid != 0 or end_cp >= start_cp:
                    for cp in range(start_cp, min(end_cp, 0x10FFFF) + 1):
                        cps.add(cp)
    return cps


def has_fvar_table(data):
    if len(data) < 12:
        return False
    nt = struct.unpack_from(">H", data, 4)[0]
    for i in range(nt):
        base = 12 + i * 16
        if base + 4 <= len(data) and data[base:base + 4] == b"fvar":
            return True
    return False


def match_long_bracket(src, i):
    """If src[i:] starts a Lua long bracket [=*[ return number of '=' else None."""
    if i >= len(src) or src[i] != "[":
        return None
    j = i + 1
    while j < len(src) and src[j] == "=":
        j += 1
    if j < len(src) and src[j] == "[":
        return j - i - 1
    return None


def scan_lua(src):
    """Return (code_without_comments_or_strings, list_of_string_contents)."""
    out = []
    strings = []
    i, n = 0, len(src)
    while i < n:
        if src[i:i + 2] == "--":
            eq = match_long_bracket(src, i + 2)
            if eq is not None:
                close = "]" + ("=" * eq) + "]"
                end = src.find(close, i + 4 + eq)
                i = n if end == -1 else end + len(close)
            else:
                end = src.find("\n", i + 2)
                i = n if end == -1 else end
        elif src[i] in ('"', "'"):
            q = src[i]
            i += 1
            buf = []
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    buf.append(src[i:i + 2])
                    i += 2
                elif src[i] == q:
                    i += 1
                    break
                else:
                    buf.append(src[i])
                    i += 1
            strings.append("".join(buf))
            out.append('""')
        else:
            eq = match_long_bracket(src, i)
            if eq is not None:
                close = "]" + ("=" * eq) + "]"
                start = i + 2 + eq
                end = src.find(close, start)
                strings.append(src[start:n if end == -1 else end])
                i = n if end == -1 else end + len(close)
                out.append('""')
            else:
                out.append(src[i])
                i += 1
    return "".join(out), strings


def verify_fonts(addon_dir):
    font_files = []
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if f.lower().endswith((".ttf", ".otf")):
                font_files.append(os.path.join(root, f))
    if not font_files:
        return

    all_cps = None
    for fp in font_files:
        rel = os.path.relpath(fp, addon_dir)
        data = open(fp, "rb").read()
        ext = os.path.splitext(fp)[1].lower()
        valid_magic = (b"OTTO",) if ext == ".otf" else (b"\x00\x01\x00\x00", b"true")
        ok_magic = data[:4] in valid_magic
        ok_static = not has_fvar_table(data)
        check(ok_magic and ok_static, f"{rel} static font (magic={data[:4]!r}, fvar={not ok_static})")
        cps = read_font_codepoints(data)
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
                src, _ = read_utf8(fp, rel)
                if src is None:
                    continue
                _, strings = scan_lua(src)
                for lit in strings:
                    for ch in lit:
                        if ord(ch) > 127 and ord(ch) not in all_cps:
                            bad.append(f"{rel}:{ch}({hex(ord(ch))})")
        check(len(bad) == 0, f"Lua non-ASCII string literals covered by bundled fonts (missing={sorted(set(bad))})")


def check_mixed_secure_backdrop(raw_src):
    """Detect CreateFrame(...) calls mixing SecureActionButtonTemplate and BackdropTemplate."""
    # Rebuild string-preserving view with comments stripped
    out = []
    i, n = 0, len(raw_src)
    while i < n:
        if raw_src[i:i + 2] == "--":
            eq = match_long_bracket(raw_src, i + 2)
            if eq is not None:
                close = "]" + ("=" * eq) + "]"
                end = raw_src.find(close, i + 4 + eq)
                i = n if end == -1 else end + len(close)
            else:
                end = raw_src.find("\n", i + 2)
                i = n if end == -1 else end
        else:
            out.append(raw_src[i])
            i += 1
    no_comments = "".join(out)
    for m in re.finditer(r"\bCreateFrame\s*\(", no_comments):
        depth = 1
        j = m.end()
        while j < len(no_comments) and depth > 0:
            if no_comments[j] == "(":
                depth += 1
            elif no_comments[j] == ")":
                depth -= 1
            j += 1
        call = no_comments[m.start():j]
        if "SecureActionButtonTemplate" in call and "BackdropTemplate" in call:
            return False
    return True


def lua_block_depth(code):
    tokens = re.findall(r"\b(?:function|if|for|while|do|repeat|end|until)\b", code)
    depth = 0
    await_loop_do = False
    for tok in tokens:
        if tok in ("for", "while"):
            depth += 1
            await_loop_do = True
        elif tok == "do":
            if await_loop_do:
                await_loop_do = False
            else:
                depth += 1
        elif tok in ("function", "if", "repeat"):
            depth += 1
        elif tok in ("end", "until"):
            depth -= 1
    return depth


def verify_lua(addon_dir):
    lua_files = []
    for root, _, files in os.walk(addon_dir):
        for f in sorted(files):
            if f.endswith(".lua"):
                lua_files.append(os.path.join(root, f))
    check(len(lua_files) > 0, f"Found {len(lua_files)} Lua files")

    for fp in lua_files:
        rel = os.path.relpath(fp, addon_dir)
        src, _ = read_utf8(fp, rel)
        if src is None:
            continue
        code, _ = scan_lua(src)

        check(re.search(r"(?<!:)\bSetRaidTarget\s*\(", code) is None, f"{rel} has no SetRaidTarget")
        check(re.search(r"\bipairs\s*\(\s*\{\s*_G\.", code) is None, f"{rel} has no ipairs({{_G...}}) nil-hole trap")
        check(check_mixed_secure_backdrop(src),
              f"{rel} does not mix SecureActionButtonTemplate and BackdropTemplate in one CreateFrame")
        if re.search(r"\bGetMouseFocus\b", code):
            check(re.search(r"\bGetMouseFoci\b", code) is not None, f"{rel} guards GetMouseFocus with GetMouseFoci")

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

        depth = lua_block_depth(code)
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
