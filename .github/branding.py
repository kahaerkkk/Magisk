import base64
import pathlib
import re
import shutil

root = pathlib.Path(".")


def sub(path, old, new, required=False):
    p = root / path
    if not p.exists():
        if required:
            raise SystemExit("file not found: " + path)
        return False
    s = p.read_text(encoding="utf-8")
    if old not in s:
        if new in s:
            return True
        if required:
            raise SystemExit("pattern not found: " + path)
        return False
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    return True


def regex_sub(path, pattern, repl, required=False):
    p = root / path
    if not p.exists():
        if required:
            raise SystemExit("file not found: " + path)
        return False
    s = p.read_text(encoding="utf-8")
    ns, n = re.subn(pattern, repl, s)
    if n == 0:
        if required:
            raise SystemExit("regex not matched: " + path)
        return False
    if ns != s:
        p.write_text(ns, encoding="utf-8")
    return True


# 1. 图标校验
art_rel = "app/core/src/main/res/drawable/ic_launcher_art.png"
art = root / art_rel
if not art.exists() or art.stat().st_size == 0:
    raise SystemExit("missing or empty icon file: " + art_rel)

# 2. 清理历史误替换
for fp in (root / "app").rglob("*"):
    if fp.is_file() and fp.suffix in (".kt", ".xml", ".java"):
        try:
            s = fp.read_text(encoding="utf-8")
        except Exception:
            continue
        if "ic_launcher_art_outline" in s:
            fp.write_text(s.replace("ic_launcher_art_outline", "ic_launcher_art"), encoding="utf-8")

# 3. 基础品牌、颜色、关闭更新、强制深色
sub("app/core/src/main/AndroidManifest.xml",
    'android:label="Magisk"',
    'android:label="屿川 Nex"')

sub("app/core/src/main/res/values/colors.xml",
    '<color name="ic_launcher_background">#00AF9C</color>',
    '<color name="ic_launcher_background">#0B1220</color>')

regex_sub("app/core/src/main/java/com/topjohnwu/magisk/core/Config.kt",
          r"preference\(Key\.CHECK_UPDATES,\s*true\)",
          "preference(Key.CHECK_UPDATES, false)")
regex_sub("app/core/src/main/java/com/topjohnwu/magisk/core/Config.kt",
          r"preference\(Key\.CHECK_MODULE_UPDATES,\s*true\)",
          "preference(Key.CHECK_MODULE_UPDATES, false)")

sub("app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt",
    "Color(0xFF00AF9C)", "Color(0xFF3D7BFF)")
sub("app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt",
    "0xFF00AF9C", "0xFF3D7BFF")
sub("app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt",
    "val isDarkTheme = mode.isDark(isDark)", "val isDarkTheme = true")

# 4. 生成真实 PNG 图标（纯标准库，云编译机无需 Pillow）
def _png_read(path):
    import struct
    import zlib
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("icon is not a valid PNG: " + str(path))
    pos, idat = 8, b""
    w = h = bd = ct = interlace = 0
    plte = trns = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
        elif typ == b"PLTE":
            plte = body
        elif typ == b"tRNS":
            trns = body
        elif typ == b"IEND":
            break
    if bd != 8 or interlace != 0 or ct not in (0, 2, 3, 4, 6):
        raise SystemExit("icon PNG must be 8-bit non-interlaced RGB/RGBA/gray/palette")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
    raw = zlib.decompress(idat)
    stride = w * ch
    rows = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        rows[y * stride:(y + 1) * stride] = line
        prev = line
    px = bytearray(w * h * 4)
    for i in range(w * h):
        s, d = i * ch, i * 4
        if ct == 6:
            px[d:d + 4] = rows[s:s + 4]
        elif ct == 2:
            px[d], px[d + 1], px[d + 2], px[d + 3] = rows[s], rows[s + 1], rows[s + 2], 255
        elif ct == 0:
            v = rows[s]
            px[d], px[d + 1], px[d + 2], px[d + 3] = v, v, v, 255
        elif ct == 4:
            v = rows[s]
            px[d], px[d + 1], px[d + 2], px[d + 3] = v, v, v, rows[s + 1]
        else:
            q = rows[s] * 3
            px[d] = plte[q] if plte else 0
            px[d + 1] = plte[q + 1] if plte else 0
            px[d + 2] = plte[q + 2] if plte else 0
            px[d + 3] = trns[rows[s]] if trns and rows[s] < len(trns) else 255
    return w, h, px


def _png_write(w, h, rgba):
    import struct
    import zlib
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]
    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def _make_icon_png(src, size=432, inner=272, bg=(11, 18, 32)):
    w, h, px = _png_read(src)
    canvas = bytearray(size * size * 4)
    for i in range(size * size):
        d = i * 4
        canvas[d], canvas[d + 1], canvas[d + 2], canvas[d + 3] = bg[0], bg[1], bg[2], 255
    scale = min(inner / w, inner / h)
    dw, dh = max(1, int(w * scale)), max(1, int(h * scale))
    ox, oy = (size - dw) // 2, (size - dh) // 2
    for y in range(dh):
        sy = min(h - 1, int(y / (dh / h)))
        for x in range(dw):
            sx = min(w - 1, int(x / (dw / w)))
            s, d = (sy * w + sx) * 4, ((oy + y) * size + (ox + x)) * 4
            a = px[s + 3]
            if a == 255:
                canvas[d:d + 4] = px[s:s + 4]
            elif a > 0:
                canvas[d] = (px[s] * a + bg[0] * (255 - a)) // 255
                canvas[d + 1] = (px[s + 1] * a + bg[1] * (255 - a)) // 255
                canvas[d + 2] = (px[s + 2] * a + bg[2] * (255 - a)) // 255
                canvas[d + 3] = 255
    return _png_write(size, size, canvas)


icon_png = _make_icon_png(art)

# 清掉所有 XML 图标入口（OEM 安装器/桌面会重绘 XML drawable，是灰块和裁切的根因）
for fp in (root / "app/core/src/main/res").rglob("ic_launcher*.xml"):
    if fp.name == "ic_launcher_blank.xml":
        continue
    fp.unlink()

# 真实 PNG：drawable 主入口 + 各 mipmap 密度一份，任何解析器拿到的都是完整位图
for rel in (
    "app/core/src/main/res/drawable-nodpi/ic_launcher_final.png",
    "app/core/src/main/res/mipmap-hdpi/ic_launcher.png",
    "app/core/src/main/res/mipmap-xhdpi/ic_launcher.png",
    "app/core/src/main/res/mipmap-xxhdpi/ic_launcher.png",
    "app/core/src/main/res/mipmap-xxxhdpi/ic_launcher.png",
):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(icon_png)

sub("app/core/src/main/res/values/resources.xml",
    '<drawable name="ic_launcher">@drawable/ic_logo</drawable>',
    '<drawable name="ic_launcher">@drawable/ic_launcher_final</drawable>')

sub("app/core/src/main/res/values/themes.xml",
    '@drawable/ic_magisk_padded', '@drawable/ic_launcher_art')

blank = '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <solid android:color="#00000000" />
</shape>
'''
(root / "app/core/src/main/res/drawable/ic_launcher_blank.xml").write_text(blank, encoding="utf-8")

# 5. 替换旧图标引用
kt_icon_re = re.compile(
    r"(?:com\.topjohnwu\.magisk\.(?:core\.)?)?R\.drawable\.ic_(?:logo|magisk)(?:_padded)?(?:_outline)?\b"
)
for base in ("app/apk/src/main/java", "app/core/src/main/java"):
    for fp in (root / base).rglob("*.kt"):
        if "com/yuchuan/nex" in str(fp).replace("\\", "/"):
            continue
        s = fp.read_text(encoding="utf-8")
        ns = kt_icon_re.sub("R.drawable.ic_launcher_final", s)
        if ns != s:
            fp.write_text(ns, encoding="utf-8")

xml_icon_re = re.compile(r"@drawable/ic_(?:logo|magisk)(?:_padded)?(?:_outline)?\b")
for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    if "strings.xml" in fp.name:
        continue
    s = fp.read_text(encoding="utf-8")
    ns = xml_icon_re.sub("@drawable/ic_launcher_art", s)
    if ns != s:
        fp.write_text(ns, encoding="utf-8")

# 6. 全局去 Magisk 显示文本
def debrand_xml_text(text):
    def repl(m):
        inner = m.group(0)
        if "http://" in inner or "https://" in inner or "com.topjohnwu" in inner:
            return inner
        return inner.replace("Magisk", "屿川 Nex")
    return re.sub(r"(?<=>)[^<>]+(?=<)", repl, text)

for fp in (root / "app/core/src/main/res").glob("values*/strings.xml"):
    txt = fp.read_text(encoding="utf-8")
    ns = debrand_xml_text(txt)
    if ns != txt:
        fp.write_text(ns, encoding="utf-8")

for base in ("app/apk/src/main/java", "app/core/src/main/java"):
    for fp in (root / base).rglob("*.kt"):
        if "com/yuchuan/nex" in str(fp).replace("\\", "/"):
            continue
        txt = fp.read_text(encoding="utf-8")
        lines = []
        changed = False
        for line in txt.splitlines(keepends=True):
            low = line.lower()
            if (
                "http://" in low
                or "https://" in low
                or "com.topjohnwu.magisk" in low
                or "/data/adb/magisk" in low
                or "magiskboot" in low
                or "magiskpolicy" in low
                or "magiskinit" in low
            ):
                lines.append(line)
                continue
            nl = line
            for old_s, new_s in (
                ('"Magisk"', '"屿川 Nex"'),
                ('"Magisk-"', '"屿川 Nex-"'),
                ('"Magisk "', '"屿川 Nex "'),
                ('" Magisk"', '" 屿川 Nex"'),
            ):
                if old_s in nl:
                    nl = nl.replace(old_s, new_s)
            if nl != line:
                changed = True
            lines.append(nl)
        if changed:
            fp.write_text("".join(lines), encoding="utf-8")

sub("app/core/src/main/java/com/topjohnwu/magisk/core/download/Subject.kt",
    'override val title: String get() = "Magisk-${json.version}(${json.versionCode})"',
    'override val title: String get() = "屿川 Nex-${json.version}(${json.versionCode})"')

# 7a. 官方修补脚本：仓库优先，内嵌 Base64 兜底（编译期写死进 APK，不赌 assets）
OFFICIAL_BOOT_PATCH_B64 = (
    "IyEvc3lzdGVtL2Jpbi9zaAojIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMj"
    "IyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMKIyBNYWdpc2sgQm9vdCBJbWFnZSBQYXRjaGVyCiMjIyMjIyMjIyMjIyMjIyMj"
    "IyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIwojCiMg"
    "VXNhZ2U6IGJvb3RfcGF0Y2guc2ggPGJvb3RpbWFnZT4KIwojIFRoZSBmb2xsb3dpbmcgZW52aXJvbm1lbnQgdmFyaWFibGVzIGNh"
    "biBjb25maWd1cmUgdGhlIGluc3RhbGxhdGlvbjoKIyBLRUVQVkVSSVRZLCBLRUVQRk9SQ0VFTkNSWVBULCBQQVRDSFZCTUVUQUZM"
    "QUcsIFJFQ09WRVJZTU9ERSwgTEVHQUNZU0FSCiMKIyBUaGlzIHNjcmlwdCBzaG91bGQgYmUgcGxhY2VkIGluIGEgZGlyZWN0b3J5"
    "IHdpdGggdGhlIGZvbGxvd2luZyBmaWxlczoKIwojIEZpbGUgbmFtZSAgICAgICAgICBUeXBlICAgICAgRGVzY3JpcHRpb24KIwoj"
    "IGJvb3RfcGF0Y2guc2ggICAgICBzY3JpcHQgICAgQSBzY3JpcHQgdG8gcGF0Y2ggYm9vdCBpbWFnZSBmb3IgTWFnaXNrLgojICAg"
    "ICAgICAgICAgICAgICAgKHRoaXMgZmlsZSkgVGhlIHNjcmlwdCB3aWxsIHVzZSBmaWxlcyBpbiBpdHMgc2FtZQojICAgICAgICAg"
    "ICAgICAgICAgICAgICAgICAgICAgZGlyZWN0b3J5IHRvIGNvbXBsZXRlIHRoZSBwYXRjaGluZyBwcm9jZXNzLgojIHV0aWxfZnVu"
    "Y3Rpb25zLnNoICBzY3JpcHQgICAgQSBzY3JpcHQgd2hpY2ggaG9zdHMgYWxsIGZ1bmN0aW9ucyByZXF1aXJlZAojICAgICAgICAg"
    "ICAgICAgICAgICAgICAgICAgICAgZm9yIHRoaXMgc2NyaXB0IHRvIHdvcmsgcHJvcGVybHkuCiMgbWFnaXNraW5pdCAgICAgICAg"
    "IGJpbmFyeSAgICBUaGUgYmluYXJ5IHRvIHJlcGxhY2UgL2luaXQuCiMgbWFnaXNrICAgICAgICAgICAgIGJpbmFyeSAgICBUaGUg"
    "bWFnaXNrIGJpbmFyeS4KIyBtYWdpc2tib290ICAgICAgICAgYmluYXJ5ICAgIEEgdG9vbCB0byBtYW5pcHVsYXRlIGJvb3QgaW1h"
    "Z2VzLgojIGluaXQtbGQgICAgICAgICAgICBiaW5hcnkgICAgVGhlIGxpYnJhcnkgdGhhdCB3aWxsIGJlIExEX1BSRUxPQUQgb2Yg"
    "L2luaXQKIwojIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMj"
    "IyMjIyMjIyMjIyMjIyMjIyMjIyMKCiMjIyMjIyMjIyMjIwojIEZ1bmN0aW9ucwojIyMjIyMjIyMjIyMKCiMgUHVyZSBiYXNoIGRp"
    "cm5hbWUgaW1wbGVtZW50YXRpb24KZ2V0ZGlyKCkgewogIGNhc2UgIiQxIiBpbgogICAgKi8qKQogICAgICBkaXI9JHsxJS8qfQog"
    "ICAgICBpZiBbIC16ICRkaXIgXTsgdGhlbgogICAgICAgIGVjaG8gIi8iCiAgICAgIGVsc2UKICAgICAgICBlY2hvICRkaXIKICAg"
    "ICAgZmkKICAgIDs7CiAgICAqKSBlY2hvICIuIiA7OwogIGVzYWMKfQoKIyMjIyMjIyMjIyMjIyMjIyMKIyBJbml0aWFsaXphdGlv"
    "bgojIyMjIyMjIyMjIyMjIyMjIwoKaWYgWyAteiAkU09VUkNFRE1PREUgXTsgdGhlbgogICMgU3dpdGNoIHRvIHRoZSBsb2NhdGlv"
    "biBvZiB0aGUgc2NyaXB0IGZpbGUKICBjZCAiJChnZXRkaXIgIiR7QkFTSF9TT1VSQ0U6LSQwfSIpIgogICMgTG9hZCB1dGlsaXR5"
    "IGZ1bmN0aW9ucwogIC4gLi91dGlsX2Z1bmN0aW9ucy5zaApmaQoKQk9PVElNQUdFPSIkMSIKWyAtZSAiJEJPT1RJTUFHRSIgXSB8"
    "fCBhYm9ydCAiJEJPT1RJTUFHRSBkb2VzIG5vdCBleGlzdCEiCgojIER1bXAgaW1hZ2UgZm9yIE1URC9OQU5EIGNoYXJhY3RlciBk"
    "ZXZpY2UgYm9vdCBwYXJ0aXRpb25zCmlmIFsgLWMgIiRCT09USU1BR0UiIF07IHRoZW4KICBuYW5kZHVtcCAtZiBib290LmltZyAi"
    "JEJPT1RJTUFHRSIKICBCT09UTkFORD0iJEJPT1RJTUFHRSIKICBCT09USU1BR0U9Ym9vdC5pbWcKZmkKCiMgRmxhZ3MKWyAteiAk"
    "S0VFUFZFUklUWSBdICYmIEtFRVBWRVJJVFk9ZmFsc2UKWyAteiAkS0VFUEZPUkNFRU5DUllQVCBdICYmIEtFRVBGT1JDRUVOQ1JZ"
    "UFQ9ZmFsc2UKWyAteiAkUEFUQ0hWQk1FVEFGTEFHIF0gJiYgUEFUQ0hWQk1FVEFGTEFHPWZhbHNlClsgLXogJFJFQ09WRVJZTU9E"
    "RSBdICYmIFJFQ09WRVJZTU9ERT1mYWxzZQpbIC16ICRMRUdBQ1lTQVIgXSAmJiBMRUdBQ1lTQVI9ZmFsc2UKZXhwb3J0IEtFRVBW"
    "RVJJVFkKZXhwb3J0IEtFRVBGT1JDRUVOQ1JZUFQKZXhwb3J0IFBBVENIVkJNRVRBRkxBRwoKY2htb2QgLVIgNzU1IC4KCiMjIyMj"
    "IyMjIwojIFVucGFjawojIyMjIyMjIyMKClZFTkRPUkJPT1Q9ZmFsc2UKCnVpX3ByaW50ICItIFVucGFja2luZyBib290IGltYWdl"
    "IgouL21hZ2lza2Jvb3QgdW5wYWNrICIkQk9PVElNQUdFIgoKY2FzZSAkPyBpbgogIDAgKSA7OwogIDMgKQogICAgdWlfcHJpbnQg"
    "Ii0gVmVuZG9yIGJvb3QgaW1hZ2UgZGV0ZWN0ZWQiCiAgICBWRU5ET1JCT09UPXRydWUKICAgIDs7CiAgKiApCiAgICBhYm9ydCAi"
    "ISBVbmFibGUgdG8gdW5wYWNrIGJvb3QgaW1hZ2UiCiAgICA7Owplc2FjCgojIyMjIyMjIyMjIyMjIyMjIwojIFJhbWRpc2sgQ2hl"
    "Y2tzCiMjIyMjIyMjIyMjIyMjIyMjCgp1bnNldCBSQU1ESVNLCmZvciBwYXRoIGluIHJhbWRpc2suY3BpbyB2ZW5kb3JfcmFtZGlz"
    "ay9pbml0X2Jvb3QuY3BpbyB2ZW5kb3JfcmFtZGlzay9yYW1kaXNrLmNwaW87IGRvCiAgaWYgWyAtZSAkcGF0aCBdOyB0aGVuCiAg"
    "ICBSQU1ESVNLPSRwYXRoCiAgICBicmVhawogIGZpCmRvbmUKCnVpX3ByaW50ICItIENoZWNraW5nIHJhbWRpc2sgc3RhdHVzIgpp"
    "ZiBbIC1uICIkUkFNRElTSyIgXTsgdGhlbgogIC4vbWFnaXNrYm9vdCBjcGlvICRSQU1ESVNLIHRlc3QKICBTVEFUVVM9JD8KICBT"
    "S0lQX0JBQ0tVUD0iIgplbHNlCiAgIyBObyByYW1kaXNrIGZvdW5kLCBjcmVhdGUgb25lIGZyb20gc2NyYXRjaAogIFJBTURJU0s9"
    "cmFtZGlzay5jcGlvCiAgIyBDb3VsZCBiZSBzdG9jayBBIG9ubHkgbGVnYWN5IFNBUiwgb3Igc29tZSBBbmRyb2lkIDEzIEdLSXMK"
    "ICBTVEFUVVM9MAogIFNLSVBfQkFDS1VQPSIjIgpmaQoKY2FzZSAkU1RBVFVTIGluCiAgMCApCiAgICAjIFN0b2NrIGJvb3QKICAg"
    "IHVpX3ByaW50ICItIFN0b2NrIGJvb3QgaW1hZ2UgZGV0ZWN0ZWQiCiAgICBTSEExPSQoLi9tYWdpc2tib290IHNoYTEgIiRCT09U"
    "SU1BR0UiIDI+L2Rldi9udWxsKQogICAgY2F0ICIkQk9PVElNQUdFIiA+IHN0b2NrX2Jvb3QuaW1nCiAgICBjcCAtYWYgJFJBTURJ"
    "U0sgcmFtZGlzay5jcGlvLm9yaWcgMj4vZGV2L251bGwKICAgIDs7CiAgMSApCiAgICAjIE1hZ2lzayBwYXRjaGVkCiAgICB1aV9w"
    "cmludCAiLSBNYWdpc2sgcGF0Y2hlZCBib290IGltYWdlIGRldGVjdGVkIgogICAgLi9tYWdpc2tib290IGNwaW8gJFJBTURJU0sg"
    "XAogICAgImV4dHJhY3QgLmJhY2t1cC8ubWFnaXNrIGNvbmZpZy5vcmlnIiBcCiAgICAicmVzdG9yZSIKICAgIGNwIC1hZiAkUkFN"
    "RElTSyByYW1kaXNrLmNwaW8ub3JpZwogICAgcm0gLWYgc3RvY2tfYm9vdC5pbWcKICAgIDs7CiAgMiApCiAgICAjIFVuc3VwcG9y"
    "dGVkCiAgICB1aV9wcmludCAiISBCb290IGltYWdlIHBhdGNoZWQgYnkgdW5zdXBwb3J0ZWQgcHJvZ3JhbXMiCiAgICBhYm9ydCAi"
    "ISBQbGVhc2UgcmVzdG9yZSBiYWNrIHRvIHN0b2NrIGJvb3QgaW1hZ2UiCiAgICA7Owplc2FjCgppZiBbIC1mIGNvbmZpZy5vcmln"
    "IF07IHRoZW4KICAjIFJlYWQgZXhpc3RpbmcgY29uZmlncwogIGNobW9kIDA2NDQgY29uZmlnLm9yaWcKICBTSEExPSQoZ3JlcF9w"
    "cm9wIFNIQTEgY29uZmlnLm9yaWcpCiAgaWYgISAkQk9PVE1PREU7IHRoZW4KICAgICMgRG8gbm90IGluaGVyaXQgY29uZmlnIGlm"
    "IG5vdCBpbiByZWNvdmVyeQogICAgUFJFSU5JVERFVklDRT0kKGdyZXBfcHJvcCBQUkVJTklUREVWSUNFIGNvbmZpZy5vcmlnKQog"
    "IGZpCiAgcm0gY29uZmlnLm9yaWcKZmkKCiMjIyMjIyMjIyMjIyMjIyMjIwojIFJhbWRpc2sgUGF0Y2hlcwojIyMjIyMjIyMjIyMj"
    "IyMjIyMKCnVpX3ByaW50ICItIFBhdGNoaW5nIHJhbWRpc2siCgokQk9PVE1PREUgJiYgWyAteiAiJFBSRUlOSVRERVZJQ0UiIF0g"
    "JiYgUFJFSU5JVERFVklDRT0kKC4vbWFnaXNrIC0tcHJlaW5pdC1kZXZpY2UpCgojIENvbXByZXNzIHRvIHNhdmUgcHJlY2lvdXMg"
    "cmFtZGlzayBzcGFjZQouL21hZ2lza2Jvb3QgY29tcHJlc3M9eHogbWFnaXNrIG1hZ2lzay54egouL21hZ2lza2Jvb3QgY29tcHJl"
    "c3M9eHogaW5pdC1sZCBpbml0LWxkLnh6CgplY2hvICJLRUVQVkVSSVRZPSRLRUVQVkVSSVRZIiA+IGNvbmZpZwplY2hvICJLRUVQ"
    "Rk9SQ0VFTkNSWVBUPSRLRUVQRk9SQ0VFTkNSWVBUIiA+PiBjb25maWcKZWNobyAiUkVDT1ZFUllNT0RFPSRSRUNPVkVSWU1PREUi"
    "ID4+IGNvbmZpZwplY2hvICJWRU5ET1JCT09UPSRWRU5ET1JCT09UIiA+PiBjb25maWcKaWYgWyAtbiAiJFBSRUlOSVRERVZJQ0Ui"
    "IF07IHRoZW4KICB1aV9wcmludCAiLSBQcmUtaW5pdCBzdG9yYWdlIHBhcnRpdGlvbjogJFBSRUlOSVRERVZJQ0UiCiAgZWNobyAi"
    "UFJFSU5JVERFVklDRT0kUFJFSU5JVERFVklDRSIgPj4gY29uZmlnCmZpClsgLW4gIiRTSEExIiBdICYmIGVjaG8gIlNIQTE9JFNI"
    "QTEiID4+IGNvbmZpZwoKLi9tYWdpc2tib290IGNwaW8gJFJBTURJU0sgXAoiYWRkIDA3NTAgaW5pdCBtYWdpc2tpbml0IiBcCiJt"
    "a2RpciAwNzUwIG92ZXJsYXkuZCIgXAoibWtkaXIgMDc1MCBvdmVybGF5LmQvc2JpbiIgXAoiYWRkIDA2NDQgb3ZlcmxheS5kL3Ni"
    "aW4vbWFnaXNrLnh6IG1hZ2lzay54eiIgXAoiYWRkIDA2NDQgb3ZlcmxheS5kL3NiaW4vaW5pdC1sZC54eiBpbml0LWxkLnh6IiBc"
    "CiJwYXRjaCIgXAoiJFNLSVBfQkFDS1VQIGJhY2t1cCByYW1kaXNrLmNwaW8ub3JpZyIgXAoibWtkaXIgMDAwIC5iYWNrdXAiIFwK"
    "ImFkZCAwMDAgLmJhY2t1cC8ubWFnaXNrIGNvbmZpZyIgXAp8fCBhYm9ydCAiISBVbmFibGUgdG8gcGF0Y2ggcmFtZGlzayIKCnJt"
    "IC1mIHJhbWRpc2suY3Bpby5vcmlnIGNvbmZpZyAqLnh6CgojIyMjIyMjIyMjIyMjIyMjIwojIEJpbmFyeSBQYXRjaGVzCiMjIyMj"
    "IyMjIyMjIyMjIyMjCgpmb3IgZHQgaW4gZHRiIGtlcm5lbF9kdGIgZXh0cmE7IGRvCiAgaWYgWyAtZiAkZHQgXTsgdGhlbgogICAg"
    "aWYgISAuL21hZ2lza2Jvb3QgZHRiICRkdCB0ZXN0OyB0aGVuCiAgICAgIHVpX3ByaW50ICIhIEJvb3QgaW1hZ2UgJGR0IHdhcyBw"
    "YXRjaGVkIGJ5IG9sZCAodW5zdXBwb3J0ZWQpIE1hZ2lzayIKICAgICAgYWJvcnQgIiEgUGxlYXNlIHRyeSBhZ2FpbiB3aXRoICp1"
    "bnBhdGNoZWQqIGJvb3QgaW1hZ2UiCiAgICBmaQogICAgaWYgLi9tYWdpc2tib290IGR0YiAkZHQgcGF0Y2g7IHRoZW4KICAgICAg"
    "dWlfcHJpbnQgIi0gUGF0Y2ggZnN0YWIgaW4gYm9vdCBpbWFnZSAkZHQiCiAgICBmaQogIGZpCmRvbmUKCmlmIFsgLWYga2VybmVs"
    "IF07IHRoZW4KICBQQVRDSEVES0VSTkVMPWZhbHNlCiAgIyBSZW1vdmUgU2Ftc3VuZyBSS1AKICAuL21hZ2lza2Jvb3QgaGV4cGF0"
    "Y2gga2VybmVsIFwKICA0OTAxMDA1NDAxMTQ0MEI5M0ZBMDBGNzFFOTAwMDA1NDAxMDg0MEI5M0ZBMDBGNzE4OTAwMDA1NDAwMTg0"
    "MEI5MUZBMDBGNzE4ODAxMDA1NCBcCiAgQTEwMjAwNTQwMTE0NDBCOTNGQTAwRjcxNDAwMjAwNTQwMTA4NDBCOTNGQTAwRjcxRTAw"
    "MTAwNTQwMDE4NDBCOTFGQTAwRjcxODEwMTAwNTQgXAogICYmIFBBVENIRURLRVJORUw9dHJ1ZQoKICAjIFJlbW92ZSBTYW1zdW5n"
    "IGRlZmV4CiAgIyBCZWZvcmU6IFttb3YgdzIsICMtMjIxXSAgICgtX19OUl9leGVjdmUpCiAgIyBBZnRlcjogIFttb3YgdzIsICMt"
    "MzI3NjhdCiAgLi9tYWdpc2tib290IGhleHBhdGNoIGtlcm5lbCA4MjFCODAxMiBFMkZGOEYxMiAmJiBQQVRDSEVES0VSTkVMPXRy"
    "dWUKCiAgIyBEaXNhYmxlIFNhbXN1bmcgUFJPQ0EKICAjIHByb2NhX2NvbmZpZyAtPiBwcm9jYV9tYWdpc2sKICAuL21hZ2lza2Jv"
    "b3QgaGV4cGF0Y2gga2VybmVsIFwKICA3MDcyNkY2MzYxNUY2MzZGNkU2NjY5NjcwMCBcCiAgNzA3MjZGNjM2MTVGNkQ2MTY3Njk3"
    "MzZCMDAgXAogICYmIFBBVENIRURLRVJORUw9dHJ1ZQoKICAjIEZvcmNlIGtlcm5lbCB0byBsb2FkIHJvb3RmcyBmb3IgbGVnYWN5"
    "IFNBUiBkZXZpY2VzCiAgIyBza2lwX2luaXRyYW1mcyAtPiB3YW50X2luaXRyYW1mcwogICRMRUdBQ1lTQVIgJiYgLi9tYWdpc2ti"
    "b290IGhleHBhdGNoIGtlcm5lbCBcCiAgNzM2QjY5NzA1RjY5NkU2OTc0NzI2MTZENjY3MzAwIFwKICA3NzYxNkU3NDVGNjk2RTY5"
    "NzQ3MjYxNkQ2NjczMDAgXAogICYmIFBBVENIRURLRVJORUw9dHJ1ZQoKICAjIElmIHRoZSBrZXJuZWwgZG9lc24ndCBuZWVkIHRv"
    "IGJlIHBhdGNoZWQgYXQgYWxsLAogICMga2VlcCByYXcga2VybmVsIHRvIGF2b2lkIGJvb3Rsb29wcyBvbiBzb21lIHdlaXJkIGRl"
    "dmljZXMKICAkUEFUQ0hFREtFUk5FTCB8fCBybSAtZiBrZXJuZWwKZmkKCiMjIyMjIyMjIyMjIyMjIyMjCiMgUmVwYWNrICYgRmxh"
    "c2gKIyMjIyMjIyMjIyMjIyMjIyMKCnVpX3ByaW50ICItIFJlcGFja2luZyBib290IGltYWdlIgouL21hZ2lza2Jvb3QgcmVwYWNr"
    "ICIkQk9PVElNQUdFIiB8fCBhYm9ydCAiISBVbmFibGUgdG8gcmVwYWNrIGJvb3QgaW1hZ2UiCgojIFJlc3RvcmUgdGhlIG9yaWdp"
    "bmFsIGJvb3QgcGFydGl0aW9uIHBhdGgKWyAtZSAiJEJPT1ROQU5EIiBdICYmIEJPT1RJTUFHRT0iJEJPT1ROQU5EIgoKIyBSZXNl"
    "dCBhbnkgZXJyb3IgY29kZQp0cnVlCg=="
)
OFFICIAL_UTIL_FUNCTIONS_B64 = (
    "IyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMKIyBNYWdpc2sgR2VuZXJhbCBVdGlsaXR5IEZ1bmN0"
    "aW9ucwojIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIwoKI01BR0lTS19WRVJTSU9OX1NUVUIKCiMj"
    "IyMjIyMjIyMjIyMjIyMjIyMKIyBHbG9iYWwgVmFyaWFibGVzCiMjIyMjIyMjIyMjIyMjIyMjIyMKCiMgVHJ1ZSBpZiB0aGUgc2Ny"
    "aXB0IGlzIHJ1bm5pbmcgb24gYm9vdGVkIEFuZHJvaWQsIG5vdCBzb21ldGhpbmcgbGlrZSByZWNvdmVyeQojIEJPT1RNT0RFPQoK"
    "IyBUaGUgcGF0aCB0byBzdG9yZSB0ZW1wb3JhcnkgZmlsZXMgdGhhdCBkb24ndCBuZWVkIHRvIHBlcnNpc3QKIyBUTVBESVI9Cgoj"
    "IFRoZSBub24tdm9sYXRpbGUgcGF0aCB3aGVyZSBtYWdpc2sgZXhlY3V0YWJsZXMgYXJlIHN0b3JlZAojIE1BR0lTS0JJTj0KCiMj"
    "IyMjIyMjIyMjIyMjIyMjIyMKIyBIZWxwZXIgRnVuY3Rpb25zCiMjIyMjIyMjIyMjIyMjIyMjIyMKCnVpX3ByaW50KCkgewogIGlm"
    "ICRCT09UTU9ERTsgdGhlbgogICAgZWNobyAiJDEiCiAgZWxzZQogICAgZWNobyAtZSAidWlfcHJpbnQgJDFcbnVpX3ByaW50IiA+"
    "PiAvcHJvYy9zZWxmL2ZkLyRPVVRGRAogIGZpCn0KCnRvdXBwZXIoKSB7CiAgZWNobyAiJEAiIHwgdHIgJ1s6bG93ZXI6XScgJ1s6"
    "dXBwZXI6XScKfQoKZ3JlcF9jbWRsaW5lKCkgewogIGxvY2FsIFJFR0VYPSJzL14kMT0vL3AiCiAgeyBlY2hvICQoY2F0IC9wcm9j"
    "L2NtZGxpbmUpJChzZWQgLWUgJ3MvW14iXS8vZycgLWUgJ3MvIiIvL2cnIC9wcm9jL2NtZGxpbmUpIHwgeGFyZ3MgLW4gMTsgXAog"
    "ICAgc2VkIC1lICdzLyA9IC89L2cnIC1lICdzLywgLywvZycgLWUgJ3MvIi8vZycgL3Byb2MvYm9vdGNvbmZpZzsgXAogIH0gMj4v"
    "ZGV2L251bGwgfCBzZWQgLW4gIiRSRUdFWCIKfQoKZ3JlcF9wcm9wKCkgewogIGxvY2FsIFJFR0VYPSJzL14kMT0vL3AiCiAgc2hp"
    "ZnQKICBsb2NhbCBGSUxFUz0kQAogIFsgLXogIiRGSUxFUyIgXSAmJiBGSUxFUz0nL3N5c3RlbS9idWlsZC5wcm9wJwogIGNhdCAk"
    "RklMRVMgMj4vZGV2L251bGwgfCBkb3MydW5peCB8IHNlZCAtbiAiJFJFR0VYIiB8IGhlYWQgLW4gMQp9CgpncmVwX2dldF9wcm9w"
    "KCkgewogIGxvY2FsIHJlc3VsdD0kKGdyZXBfcHJvcCAkQCkKICBpZiBbIC16ICIkcmVzdWx0IiBdOyB0aGVuCiAgICAjIEZhbGxi"
    "YWNrIHRvIGdldHByb3AKICAgIGdldHByb3AgIiQxIgogIGVsc2UKICAgIGVjaG8gJHJlc3VsdAogIGZpCn0KCmdldHZhcigpIHsK"
    "ICBsb2NhbCBWQVJOQU1FPSQxCiAgbG9jYWwgVkFMVUUKICBsb2NhbCBQUk9QUEFUSD0nL2RhdGEvLm1hZ2lzayAvY2FjaGUvLm1h"
    "Z2lzaycKICBbICEgLXogJE1BR0lTS1RNUCBdICYmIFBST1BQQVRIPSIkTUFHSVNLVE1QLy5tYWdpc2svY29uZmlnICRQUk9QUEFU"
    "SCIKICBWQUxVRT0kKGdyZXBfcHJvcCAkVkFSTkFNRSAkUFJPUFBBVEgpCiAgWyAhIC16ICRWQUxVRSBdICYmIGV2YWwgJFZBUk5B"
    "TUU9XCRWQUxVRQp9Cgppc19tb3VudGVkKCkgewogIGdyZXAgLXEgIiAkKHJlYWRsaW5rIC1mICQxKSAiIC9wcm9jL21vdW50cyAy"
    "Pi9kZXYvbnVsbAogIHJldHVybiAkPwp9CgphYm9ydCgpIHsKICB1aV9wcmludCAiJDEiCiAgJEJPT1RNT0RFIHx8IHJlY292ZXJ5"
    "X2NsZWFudXAKICBbICEgLXogJE1PRFBBVEggXSAmJiBybSAtcmYgJE1PRFBBVEgKICBybSAtcmYgJFRNUERJUgogIGV4aXQgMQp9"
    "CgpwcmludF90aXRsZSgpIHsKICBsb2NhbCBsZW4gbGluZTFsZW4gbGluZTJsZW4gYmFyCiAgbGluZTFsZW49JChlY2hvIC1uICQx"
    "IHwgd2MgLWMpCiAgbGluZTJsZW49JChlY2hvIC1uICQyIHwgd2MgLWMpCiAgbGVuPSRsaW5lMmxlbgogIFsgJGxpbmUxbGVuIC1n"
    "dCAkbGluZTJsZW4gXSAmJiBsZW49JGxpbmUxbGVuCiAgbGVuPSQoKGxlbiArIDIpKQogIGJhcj0kKHByaW50ZiAiJSR7bGVufXMi"
    "IHwgdHIgJyAnICcqJykKICB1aV9wcmludCAiJGJhciIKICB1aV9wcmludCAiICQxICIKICBbICIkMiIgXSAmJiB1aV9wcmludCAi"
    "ICQyICIKICB1aV9wcmludCAiJGJhciIKfQoKIyMjIyMjIyMjIyMjIyMjIyMjIyMjIwojIEVudmlyb25tZW50IFJlbGF0ZWQKIyMj"
    "IyMjIyMjIyMjIyMjIyMjIyMjIwoKc2V0dXBfZmxhc2hhYmxlKCkgewogIGVuc3VyZV9iYgogICRCT09UTU9ERSAmJiByZXR1cm4K"
    "ICBpZiBbIC16ICRPVVRGRCBdIHx8IHJlYWRsaW5rIC9wcm9jLyQkL2ZkLyRPVVRGRCB8IGdyZXAgLXEgL3RtcDsgdGhlbgogICAg"
    "IyBXZSB3aWxsIGhhdmUgdG8gbWFudWFsbHkgZmluZCBvdXQgT1VURkQKICAgIGZvciBGRCBpbiAkKGxzIC9wcm9jLyQkL2ZkKTsg"
    "ZG8KICAgICAgaWYgcmVhZGxpbmsgL3Byb2MvJCQvZmQvJEZEIHwgZ3JlcCAtcSBwaXBlOyB0aGVuCiAgICAgICAgaWYgcHMgfCBn"
    "cmVwIC12IGdyZXAgfCBncmVwIC1xRSAiIDMgJEZEIHxzdGF0dXNfZmQ9JEZEIjsgdGhlbgogICAgICAgICAgT1VURkQ9JEZECiAg"
    "ICAgICAgICBicmVhawogICAgICAgIGZpCiAgICAgIGZpCiAgICBkb25lCiAgZmkKICByZWNvdmVyeV9hY3Rpb25zCn0KCmVuc3Vy"
    "ZV9iYigpIHsKICBpZiBzZXQgLW8gfCBncmVwIC1xIHN0YW5kYWxvbmU7IHRoZW4KICAgICMgV2UgYXJlIGRlZmluaXRlbHkgaW4g"
    "YnVzeWJveCBhc2gKICAgIHNldCAtbyBzdGFuZGFsb25lCiAgICByZXR1cm4KICBmaQoKICAjIEZpbmQgb3VyIGJ1c3lib3ggYmlu"
    "YXJ5CiAgbG9jYWwgYmIKICBpZiBbIC1mICRUTVBESVIvYnVzeWJveCBdOyB0aGVuCiAgICBiYj0kVE1QRElSL2J1c3lib3gKICBl"
    "bGlmIFsgLWYgJE1BR0lTS0JJTi9idXN5Ym94IF07IHRoZW4KICAgIGJiPSRNQUdJU0tCSU4vYnVzeWJveAogIGVsc2UKICAgIGFi"
    "b3J0ICIhIENhbm5vdCBmaW5kIEJ1c3lCb3giCiAgZmkKICBjaG1vZCA3NTUgJGJiCgogICMgQnVzeWJveCBjb3VsZCBiZSBhIHNj"
    "cmlwdCwgbWFrZSBzdXJlIC9zeXN0ZW0vYmluL3NoIGV4aXN0cwogIGlmIFsgISAtZiAvc3lzdGVtL2Jpbi9zaCBdOyB0aGVuCiAg"
    "ICB1bW91bnQgLWwgL3N5c3RlbSAyPi9kZXYvbnVsbAogICAgbWtkaXIgLXAgL3N5c3RlbS9iaW4KICAgIGxuIC1zICQoY29tbWFu"
    "ZCAtdiBzaCkgL3N5c3RlbS9iaW4vc2gKICBmaQoKICBleHBvcnQgQVNIX1NUQU5EQUxPTkU9MQoKICAjIEZpbmQgb3VyIGN1cnJl"
    "bnQgYXJndW1lbnRzCiAgIyBSdW4gaW4gYnVzeWJveCBlbnZpcm9ubWVudCB0byBlbnN1cmUgY29uc2lzdGVudCByZXN1bHRzCiAg"
    "IyAvcHJvYy88cGlkPi9jbWRsaW5lIHNoYWxsIGJlIDxpbnRlcnByZXRlcj4gPHNjcmlwdD4gPGFyZ3VtZW50cy4uLj4KICBsb2Nh"
    "bCBjbWRzPSIkKCRiYiBzaCAtYyAiCiAgZm9yIGFyZyBpbiBcJCh0ciAnXDAnICdcbicgPCAvcHJvYy8kJC9jbWRsaW5lKTsgZG8K"
    "ICAgIGlmIFsgLXogXCJcJGNtZHNcIiBdOyB0aGVuCiAgICAgICMgU2tpcCB0aGUgZmlyc3QgYXJndW1lbnQgYXMgd2Ugd2FudCB0"
    "byBjaGFuZ2UgdGhlIGludGVycHJldGVyCiAgICAgIGNtZHM9XCJzaFwiCiAgICBlbHNlCiAgICAgIGNtZHM9XCJcJGNtZHMgJ1wk"
    "YXJnJ1wiCiAgICBmaQogIGRvbmUKICBlY2hvIFwkY21kcyIpIgoKICAjIFJlLWV4ZWMgb3VyIHNjcmlwdAogIGVjaG8gJGNtZHMg"
    "fCAkYmIgeGFyZ3MgJGJiCiAgZXhpdAp9CgpyZWNvdmVyeV9hY3Rpb25zKCkgewogICMgTWFrZSBzdXJlIHJhbmRvbSB3b24ndCBn"
    "ZXQgYmxvY2tlZAogIG1vdW50IC1vIGJpbmQgL2Rldi91cmFuZG9tIC9kZXYvcmFuZG9tCiAgIyBVbnNldCBsaWJyYXJ5IHBhdGhz"
    "CiAgT0xEX0xEX0xJQj0kTERfTElCUkFSWV9QQVRICiAgT0xEX0xEX1BSRT0kTERfUFJFTE9BRAogIE9MRF9MRF9DRkc9JExEX0NP"
    "TkZJR19GSUxFCiAgdW5zZXQgTERfTElCUkFSWV9QQVRICiAgdW5zZXQgTERfUFJFTE9BRAogIHVuc2V0IExEX0NPTkZJR19GSUxF"
    "Cn0KCnJlY292ZXJ5X2NsZWFudXAoKSB7CiAgbG9jYWwgRElSCiAgdWlfcHJpbnQgIi0gVW5tb3VudGluZyBwYXJ0aXRpb25zIgog"
    "ICgKICBpZiBbICEgLWQgL3Bvc3RpbnN0YWxsL3RtcCBdOyB0aGVuCiAgICB1bW91bnQgLWwgL3N5c3RlbQogICAgdW1vdW50IC1s"
    "IC9zeXN0ZW1fcm9vdAogIGZpCiAgdW1vdW50IC1sIC92ZW5kb3IKICB1bW91bnQgLWwgL3BlcnNpc3QKICB1bW91bnQgLWwgL21l"
    "dGFkYXRhCiAgZm9yIERJUiBpbiAvYXBleCAvc3lzdGVtIC9zeXN0ZW1fcm9vdDsgZG8KICAgIGlmIFsgLUwgIiR7RElSfV9saW5r"
    "IiBdOyB0aGVuCiAgICAgIHJtZGlyICRESVIKICAgICAgbXYgLWYgJHtESVJ9X2xpbmsgJERJUgogICAgZmkKICBkb25lCiAgdW1v"
    "dW50IC1sIC9kZXYvcmFuZG9tCiAgKSAyPi9kZXYvbnVsbAogIFsgLXogJE9MRF9MRF9MSUIgXSB8fCBleHBvcnQgTERfTElCUkFS"
    "WV9QQVRIPSRPTERfTERfTElCCiAgWyAteiAkT0xEX0xEX1BSRSBdIHx8IGV4cG9ydCBMRF9QUkVMT0FEPSRPTERfTERfUFJFCiAg"
    "WyAteiAkT0xEX0xEX0NGRyBdIHx8IGV4cG9ydCBMRF9DT05GSUdfRklMRT0kT0xEX0xEX0NGRwp9CgojIyMjIyMjIyMjIyMjIyMj"
    "IyMjIyMjIwojIEluc3RhbGxhdGlvbiBSZWxhdGVkCiMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjCgojIGZpbmRfYmxvY2sgW3BhcnRu"
    "YW1lLi4uXQpmaW5kX2Jsb2NrKCkgewogIGxvY2FsIEJMT0NLIERFViBERVZJQ0UgREVWTkFNRSBQQVJUTkFNRSBVRVZFTlQKICBm"
    "b3IgQkxPQ0sgaW4gIiRAIjsgZG8KICAgIERFVklDRT0kKGZpbmQgL2Rldi9ibG9jayBcKCAtdHlwZSBiIC1vIC10eXBlIGMgLW8g"
    "LXR5cGUgbCBcKSAtaW5hbWUgJEJMT0NLIHwgaGVhZCAtbiAxKSAyPi9kZXYvbnVsbAogICAgaWYgWyAhIC16ICRERVZJQ0UgXTsg"
    "dGhlbgogICAgICBlY2hvICRERVZJQ0UKICAgICAgcmV0dXJuIDAKICAgIGZpCiAgZG9uZQogICMgRmFsbGJhY2sgYnkgcGFyc2lu"
    "ZyBzeXNmcyB1ZXZlbnRzCiAgZm9yIFVFVkVOVCBpbiAvc3lzL2Rldi9ibG9jay8qL3VldmVudDsgZG8KICAgIERFVk5BTUU9JChn"
    "cmVwX3Byb3AgREVWTkFNRSAkVUVWRU5UKQogICAgUEFSVE5BTUU9JChncmVwX3Byb3AgUEFSVE5BTUUgJFVFVkVOVCkKICAgIGZv"
    "ciBCTE9DSyBpbiAiJEAiOyBkbwogICAgICBpZiBbICIkKHRvdXBwZXIgJEJMT0NLKSIgPSAiJCh0b3VwcGVyICRQQVJUTkFNRSki"
    "IF07IHRoZW4KICAgICAgICBlY2hvIC9kZXYvYmxvY2svJERFVk5BTUUKICAgICAgICByZXR1cm4gMAogICAgICBmaQogICAgZG9u"
    "ZQogIGRvbmUKICAjIExvb2sganVzdCBpbiAvZGV2IGluIGNhc2Ugd2UncmUgZGVhbGluZyB3aXRoIE1URC9OQU5EIHdpdGhvdXQg"
    "L2Rldi9ibG9jayBkZXZpY2VzL2xpbmtzCiAgZm9yIERFViBpbiAiJEAiOyBkbwogICAgREVWSUNFPSQoZmluZCAvZGV2IFwoIC10"
    "eXBlIGIgLW8gLXR5cGUgYyAtbyAtdHlwZSBsIFwpIC1tYXhkZXB0aCAxIC1pbmFtZSAkREVWIHwgaGVhZCAtbiAxKSAyPi9kZXYv"
    "bnVsbAogICAgaWYgWyAhIC16ICRERVZJQ0UgXTsgdGhlbgogICAgICBlY2hvICRERVZJQ0UKICAgICAgcmV0dXJuIDAKICAgIGZp"
    "CiAgZG9uZQogIHJldHVybiAxCn0KCiMgc2V0dXBfbW50cG9pbnQgPG1vdW50cG9pbnQ+CnNldHVwX21udHBvaW50KCkgewogIGxv"
    "Y2FsIFBPSU5UPSQxCiAgWyAtTCAkUE9JTlQgXSAmJiBtdiAtZiAkUE9JTlQgJHtQT0lOVH1fbGluawogIGlmIFsgISAtZCAkUE9J"
    "TlQgXTsgdGhlbgogICAgcm0gLWYgJFBPSU5UCiAgICBta2RpciAtcCAkUE9JTlQKICBmaQp9CgojIG1vdW50X25hbWUgPHBhcnRu"
    "YW1lKHMpPiA8bW91bnRwb2ludD4gPGZsYWc+Cm1vdW50X25hbWUoKSB7CiAgbG9jYWwgUEFSVD0kMQogIGxvY2FsIFBPSU5UPSQy"
    "CiAgbG9jYWwgRkxBRz0kMwogIHNldHVwX21udHBvaW50ICRQT0lOVAogIGlzX21vdW50ZWQgJFBPSU5UICYmIHJldHVybgogICMg"
    "Rmlyc3QgdHJ5IG1vdW50aW5nIHdpdGggZnN0YWIKICBtb3VudCAkRkxBRyAkUE9JTlQgMj4vZGV2L251bGwKICBpZiAhIGlzX21v"
    "dW50ZWQgJFBPSU5UOyB0aGVuCiAgICBsb2NhbCBCTE9DSz0kKGZpbmRfYmxvY2sgJFBBUlQpCiAgICBtb3VudCAkRkxBRyAkQkxP"
    "Q0sgJFBPSU5UIHx8IHJldHVybgogIGZpCiAgdWlfcHJpbnQgIi0gTW91bnRpbmcgJFBPSU5UIgp9CgojIG1vdW50X3JvX2Vuc3Vy"
    "ZSA8cGFydG5hbWUocyk+IDxtb3VudHBvaW50Pgptb3VudF9yb19lbnN1cmUoKSB7CiAgIyBXZSBoYW5kbGUgcm8gcGFydGl0aW9u"
    "cyBvbmx5IGluIHJlY292ZXJ5CiAgJEJPT1RNT0RFICYmIHJldHVybgogIGxvY2FsIFBBUlQ9JDEKICBsb2NhbCBQT0lOVD0kMgog"
    "IG1vdW50X25hbWUgIiRQQVJUIiAkUE9JTlQgJy1vIHJvJwogIGlzX21vdW50ZWQgJFBPSU5UIHx8IGFib3J0ICIhIENhbm5vdCBt"
    "b3VudCAkUE9JTlQiCn0KCiMgQWZ0ZXIgY2FsbGluZyB0aGlzIG1ldGhvZCwgdGhlIGZvbGxvd2luZyB2YXJpYWJsZXMgd2lsbCBi"
    "ZSBzZXQ6CiMgU0xPVCwgU1lTVEVNX0FTX1JPT1QsIExFR0FDWVNBUgptb3VudF9wYXJ0aXRpb25zKCkgewogICMgQ2hlY2sgQS9C"
    "IHNsb3QKICBTTE9UPSQoZ3JlcF9jbWRsaW5lIGFuZHJvaWRib290LnNsb3Rfc3VmZml4KQogIGlmIFsgLXogJFNMT1QgXTsgdGhl"
    "bgogICAgU0xPVD0kKGdyZXBfY21kbGluZSBhbmRyb2lkYm9vdC5zbG90KQogICAgWyAteiAkU0xPVCBdIHx8IFNMT1Q9XyR7U0xP"
    "VH0KICBmaQogIFsgIiRTTE9UIiA9ICJub3JtYWwiIF0gJiYgdW5zZXQgU0xPVAogIFsgLXogJFNMT1QgXSB8fCB1aV9wcmludCAi"
    "LSBDdXJyZW50IGJvb3Qgc2xvdDogJFNMT1QiCgogICMgTW91bnQgcm8gcGFydGl0aW9ucwogIGlmIGlzX21vdW50ZWQgL3N5c3Rl"
    "bV9yb290OyB0aGVuCiAgICB1bW91bnQgL3N5c3RlbSAyPi9kZXYvbnVsbAogICAgdW1vdW50IC9zeXN0ZW1fcm9vdCAyPi9kZXYv"
    "bnVsbAogIGZpCiAgbW91bnRfcm9fZW5zdXJlICJzeXN0ZW0kU0xPVCBhcHAkU0xPVCIgL3N5c3RlbQogIGlmIFsgLWYgL3N5c3Rl"
    "bS9pbml0IC1vIC1MIC9zeXN0ZW0vaW5pdCBdOyB0aGVuCiAgICBTWVNURU1fQVNfUk9PVD10cnVlCiAgICBzZXR1cF9tbnRwb2lu"
    "dCAvc3lzdGVtX3Jvb3QKICAgIGlmICEgbW91bnQgLS1tb3ZlIC9zeXN0ZW0gL3N5c3RlbV9yb290OyB0aGVuCiAgICAgIHVtb3Vu"
    "dCAvc3lzdGVtCiAgICAgIHVtb3VudCAtbCAvc3lzdGVtIDI+L2Rldi9udWxsCiAgICAgIG1vdW50X3JvX2Vuc3VyZSAic3lzdGVt"
    "JFNMT1QgYXBwJFNMT1QiIC9zeXN0ZW1fcm9vdAogICAgZmkKICAgIG1vdW50IC1vIGJpbmQgL3N5c3RlbV9yb290L3N5c3RlbSAv"
    "c3lzdGVtCiAgZWxzZQogICAgaWYgZ3JlcCAnIC8gJyAvcHJvYy9tb3VudHMgfCBncmVwIC1xdiAncm9vdGZzJyB8fCBncmVwIC1x"
    "ICcgL3N5c3RlbV9yb290ICcgL3Byb2MvbW91bnRzOyB0aGVuCiAgICAgIFNZU1RFTV9BU19ST09UPXRydWUKICAgIGVsc2UKICAg"
    "ICAgU1lTVEVNX0FTX1JPT1Q9ZmFsc2UKICAgIGZpCiAgZmkKICAkU1lTVEVNX0FTX1JPT1QgJiYgdWlfcHJpbnQgIi0gRGV2aWNl"
    "IGlzIHN5c3RlbS1hcy1yb290IgoKICBMRUdBQ1lTQVI9ZmFsc2UKICBpZiAkQk9PVE1PREU7IHRoZW4KICAgIGdyZXAgJyAvICcg"
    "L3Byb2MvbW91bnRzIHwgZ3JlcCAtcSAnL2Rldi9yb290JyAmJiBMRUdBQ1lTQVI9dHJ1ZQogIGVsc2UKICAgICMgUmVjb3Zlcnkg"
    "bW9kZSwgYXNzdW1lIGRldmljZXMgdGhhdCBkb24ndCB1c2UgZHluYW1pYyBwYXJ0aXRpb25zIGFyZSBsZWdhY3kgU0FSCiAgICBs"
    "b2NhbCBJU19EWU5BTUlDPWZhbHNlCiAgICBpZiBncmVwIC1xICdhbmRyb2lkYm9vdC5zdXBlcl9wYXJ0aXRpb24nIC9wcm9jL2Nt"
    "ZGxpbmU7IHRoZW4KICAgICAgSVNfRFlOQU1JQz10cnVlCiAgICBlbGlmIFsgLW4gIiQoZmluZF9ibG9jayBzdXBlcikiIF07IHRo"
    "ZW4KICAgICAgSVNfRFlOQU1JQz10cnVlCiAgICBmaQogICAgaWYgJFNZU1RFTV9BU19ST09UICYmICEgJElTX0RZTkFNSUM7IHRo"
    "ZW4KICAgICAgTEVHQUNZU0FSPXRydWUKICAgICAgdWlfcHJpbnQgIi0gTGVnYWN5IFNBUiwgZm9yY2Uga2VybmVsIHRvIGxvYWQg"
    "cm9vdGZzIgogICAgZmkKICBmaQp9CgojIEFmdGVyIGNhbGxpbmcgdGhpcyBtZXRob2QsIHRoZSBmb2xsb3dpbmcgdmFyaWFibGVz"
    "IHdpbGwgYmUgc2V0OgojIElTRU5DUllQVEVELCBQQVRDSFZCTUVUQUZMQUcsCiMgS0VFUFZFUklUWSwgS0VFUEZPUkNFRU5DUllQ"
    "VCwgUkVDT1ZFUllNT0RFLCBWRU5ET1JCT09UCmdldF9mbGFncygpIHsKICBpZiBncmVwICcgL2RhdGEgJyAvcHJvYy9tb3VudHMg"
    "fCBncmVwIC1xICdkbS0nOyB0aGVuCiAgICBJU0VOQ1JZUFRFRD10cnVlCiAgZWxpZiBbICIkKGdldHByb3Agcm8uY3J5cHRvLnN0"
    "YXRlKSIgPSAiZW5jcnlwdGVkIiBdOyB0aGVuCiAgICBJU0VOQ1JZUFRFRD10cnVlCiAgZWxpZiBbICIkREFUQSIgPSAiZmFsc2Ui"
    "IF07IHRoZW4KICAgICMgTm8gZGF0YSBhY2Nlc3MgbWVhbnMgdW5hYmxlIHRvIGRlY3J5cHQgaW4gcmVjb3ZlcnkKICAgIElTRU5D"
    "UllQVEVEPXRydWUKICBlbHNlCiAgICBJU0VOQ1JZUFRFRD1mYWxzZQogIGZpCiAgaWYgWyAtbiAiJChmaW5kX2Jsb2NrIHZibWV0"
    "YSB2Ym1ldGFfYSkiIF07IHRoZW4KICAgIFBBVENIVkJNRVRBRkxBRz1mYWxzZQogIGVsc2UKICAgIFBBVENIVkJNRVRBRkxBRz10"
    "cnVlCiAgICB1aV9wcmludCAiLSBObyB2Ym1ldGEgcGFydGl0aW9uLCBwYXRjaCB2Ym1ldGEgaW4gYm9vdCBpbWFnZSIKICBmaQoK"
    "ICAjIE92ZXJyaWRhYmxlIGNvbmZpZyBmbGFncyB3aXRoIHNhZmUgZGVmYXVsdHMKICBnZXR2YXIgS0VFUFZFUklUWQogIGdldHZh"
    "ciBLRUVQRk9SQ0VFTkNSWVBUCiAgZ2V0dmFyIFJFQ09WRVJZTU9ERQogIGdldHZhciBWRU5ET1JCT09UCiAgaWYgWyAteiAkS0VF"
    "UFZFUklUWSBdOyB0aGVuCiAgICBpZiAkU1lTVEVNX0FTX1JPT1Q7IHRoZW4KICAgICAgS0VFUFZFUklUWT10cnVlCiAgICAgIHVp"
    "X3ByaW50ICItIFN5c3RlbS1hcy1yb290LCBrZWVwIGRtLXZlcml0eSIKICAgIGVsc2UKICAgICAgS0VFUFZFUklUWT1mYWxzZQog"
    "ICAgZmkKICBmaQogIGlmIFsgLXogJEtFRVBGT1JDRUVOQ1JZUFQgXTsgdGhlbgogICAgaWYgJElTRU5DUllQVEVEOyB0aGVuCiAg"
    "ICAgIEtFRVBGT1JDRUVOQ1JZUFQ9dHJ1ZQogICAgICB1aV9wcmludCAiLSBFbmNyeXB0ZWQgZGF0YSwga2VlcCBmb3JjZWVuY3J5"
    "cHQiCiAgICBlbHNlCiAgICAgIEtFRVBGT1JDRUVOQ1JZUFQ9ZmFsc2UKICAgIGZpCiAgZmkKICBbIC16ICRSRUNPVkVSWU1PREUg"
    "XSAmJiBSRUNPVkVSWU1PREU9ZmFsc2UKICBbIC16ICRWRU5ET1JCT09UIF0gJiYgVkVORE9SQk9PVD1mYWxzZQp9CgojIFJldHVy"
    "bnMgd2hldGhlciB0aGUgZGV2aWNlIGlzIEdLSSAxMysKaXNfZ3RfZ2tpXzEzKCkgewogIFsgIiQodW5hbWUgLXIgfCBjdXQgLWQu"
    "IC1mMSkiIC1nZSA1IF0gJiYgdW5hbWUgLXIgfCBncmVwIC1FdnEgImFuZHJvaWQxMi18XjVcLjQiCn0KCiMgUmVxdWlyZSBSRUNP"
    "VkVSWU1PREUsIFZFTkRPUkJPT1QsIFNMT1QgdG8gYmUgc2V0LgojIEFmdGVyIGNhbGxpbmcgdGhpcyBtZXRob2QsIEJPT1RJTUFH"
    "RSB3aWxsIGJlIHNldC4KZmluZF9ib290X2ltYWdlKCkgewogIEJPT1RJTUFHRT0KICBpZiAkVkVORE9SQk9PVDsgdGhlbgogICAg"
    "Qk9PVElNQUdFPSIvZGV2L2Jsb2NrL2J5LW5hbWUvdmVuZG9yX2Jvb3QkU0xPVCIKICBlbGlmICRSRUNPVkVSWU1PREU7IHRoZW4K"
    "ICAgIEJPT1RJTUFHRT0kKGZpbmRfYmxvY2sgInJlY292ZXJ5JFNMT1QiICJzb3MiKQogIGVsaWYgWyAtZSAiL2Rldi9ibG9jay9i"
    "eS1uYW1lL2luaXRfYm9vdCRTTE9UIiBdICYmIGlzX2d0X2draV8xMzsgdGhlbgogICAgIyBpbml0X2Jvb3QgaXMgb25seSB1c2Vk"
    "IHdpdGggR0tJIDEzKy4gSXQgaXMgcG9zc2libGUgdGhhdCBzb21lIGRldmljZXMgd2l0aCBpbml0X2Jvb3QKICAgICMgcGFydGl0"
    "aW9uIHN0aWxsIHVzZXMgQW5kcm9pZCAxMiBHS0kgb3IgcHJldmlvdXMga2VybmVscywgc28gd2UgbmVlZCB0byBleHBsaWNpdGx5"
    "IGRldGVjdCB0aGF0IHNjZW5hcmlvLgogICAgQk9PVElNQUdFPSIvZGV2L2Jsb2NrL2J5LW5hbWUvaW5pdF9ib290JFNMT1QiCiAg"
    "ZWxpZiBbIC1lICIvZGV2L2Jsb2NrL2J5LW5hbWUvYm9vdCRTTE9UIiBdOyB0aGVuCiAgICAjIFN0YW5kYXJkIGxvY2F0aW9uIHNp"
    "bmNlIEFPU1AgQW5kcm9pZCAxMCsKICAgIEJPT1RJTUFHRT0iL2Rldi9ibG9jay9ieS1uYW1lL2Jvb3QkU0xPVCIKICBlbGlmIFsg"
    "LW4gIiRTTE9UIiBdOyB0aGVuCiAgICAjIEZhbGxiYWNrIGZvciBBL0IgZGV2aWNlcyBydW5uaW5nIDwgQW5kcm9pZCAxMAogICAg"
    "Qk9PVElNQUdFPSQoZmluZF9ibG9jayAicmFtZGlzayRTTE9UIiAiYm9vdCRTTE9UIikKICBlbHNlCiAgICAjIEZhbGxiYWNrIGZv"
    "ciBhbGwgbGVnYWN5IGFuZCBub24tc3RhbmRhcmQgZGV2aWNlcwogICAgQk9PVElNQUdFPSQoZmluZF9ibG9jayByYW1kaXNrIGtl"
    "cm4tYSBhbmRyb2lkX2Jvb3Qga2VybmVsIGJvb3RpbWcgYm9vdCBsbnggYm9vdF9hKQogIGZpCiAgaWYgWyAteiAkQk9PVElNQUdF"
    "IF07IHRoZW4KICAgICMgTGV0cyBzZWUgd2hhdCBmc3RhYnMgdGVsbHMgbWUKICAgIEJPT1RJTUFHRT0kKGdyZXAgLXYgJyMnIC9l"
    "dGMvKmZzdGFiKiB8IGdyZXAgLUUgJy9ib290KGltZyk/W15hLXpBLVpdJyB8IGdyZXAgLW9FICcvZGV2L1thLXpBLVowLTlfLi8t"
    "XSonIHwgaGVhZCAtbiAxKQogIGZpCn0KCmZsYXNoX2ltYWdlKCkgewogIGxvY2FsIENNRDEKICBjYXNlICIkMSIgaW4KICAgICou"
    "Z3opIENNRDE9Imd6aXAgLWQgPCAnJDEnIDI+L2Rldi9udWxsIjs7CiAgICAqKSAgICBDTUQxPSJjYXQgJyQxJyI7OwogIGVzYWMK"
    "ICBpZiBbIC1iICIkMiIgXTsgdGhlbgogICAgbG9jYWwgaW1nX3N6PSQoc3RhdCAtYyAnJXMnICIkMSIpCiAgICBsb2NhbCBibGtf"
    "c3o9JChibG9ja2RldiAtLWdldHNpemU2NCAiJDIiKQogICAgWyAiJGltZ19zeiIgLWd0ICIkYmxrX3N6IiBdICYmIHJldHVybiAx"
    "CiAgICBibG9ja2RldiAtLXNldHJ3ICIkMiIKICAgIGxvY2FsIGJsa19ybz0kKGJsb2NrZGV2IC0tZ2V0cm8gIiQyIikKICAgIFsg"
    "IiRibGtfcm8iIC1lcSAxIF0gJiYgcmV0dXJuIDIKICAgIGV2YWwgIiRDTUQxIiB8IGNhdCAtIC9kZXYvemVybyA+ICIkMiIgMj4v"
    "ZGV2L251bGwKICBlbGlmIFsgLWMgIiQyIiBdOyB0aGVuCiAgICBmbGFzaF9lcmFzZWFsbCAiJDIiID4mMgogICAgZXZhbCAiJENN"
    "RDEiIHwgbmFuZHdyaXRlIC1wICIkMiIgLSA+JjIKICBlbHNlCiAgICB1aV9wcmludCAiLSBOb3QgYmxvY2sgb3IgY2hhciBkZXZp"
    "Y2UsIHN0b3JpbmcgaW1hZ2UiCiAgICBldmFsICIkQ01EMSIgPiAiJDIiIDI+L2Rldi9udWxsCiAgZmkKICByZXR1cm4gMAp9Cgoj"
    "IENvbW1vbiBpbnN0YWxsYXRpb24gc2NyaXB0IGZvciBmbGFzaF9zY3JpcHQuc2ggYW5kIGFkZG9uLmQuc2gKaW5zdGFsbF9tYWdp"
    "c2soKSB7CiAgY2QgJE1BR0lTS0JJTgoKICAjIFNvdXJjZSB0aGUgYm9vdCBwYXRjaGVyCiAgU09VUkNFRE1PREU9dHJ1ZQogIC4g"
    "Li9ib290X3BhdGNoLnNoICIkQk9PVElNQUdFIgoKICB1aV9wcmludCAiLSBGbGFzaGluZyBuZXcgYm9vdCBpbWFnZSIKICBmbGFz"
    "aF9pbWFnZSBuZXctYm9vdC5pbWcgIiRCT09USU1BR0UiCiAgY2FzZSAkPyBpbgogICAgMSkKICAgICAgYWJvcnQgIiEgSW5zdWZm"
    "aWNpZW50IHBhcnRpdGlvbiBzaXplIgogICAgICA7OwogICAgMikKICAgICAgYWJvcnQgIiEgJEJPT1RJTUFHRSBpcyByZWFkIG9u"
    "bHkiCiAgICAgIDs7CiAgZXNhYwoKICAuL21hZ2lza2Jvb3QgY2xlYW51cAogIHJtIC1mIG5ldy1ib290LmltZwoKICBydW5fbWln"
    "cmF0aW9ucwp9CgpyZW1vdmVfc3lzdGVtX3N1KCkgewogIFsgLWQgL3Bvc3RpbnN0YWxsL3RtcCBdICYmIFBPU1RJTlNUPS9wb3N0"
    "aW5zdGFsbAogIGNkICRQT1NUSU5TVC9zeXN0ZW0KICBpZiBbIC1mIGJpbi9zdSAtbyAtZiB4YmluL3N1IF0gJiYgWyAhIC1mIC9z"
    "dS9iaW4vc3UgXTsgdGhlbgogICAgdWlfcHJpbnQgIi0gUmVtb3Zpbmcgc3lzdGVtIGluc3RhbGxlZCByb290IgogICAgYmxvY2tk"
    "ZXYgLS1zZXRydyAvZGV2L2Jsb2NrL21hcHBlci9zeXN0ZW0kU0xPVCAyPi9kZXYvbnVsbAogICAgbW91bnQgLW8gcncscmVtb3Vu"
    "dCAkUE9TVElOU1Qvc3lzdGVtCiAgICAjIFN1cGVyU1UKICAgIGNkIGJpbgogICAgaWYgWyAtZSAuZXh0Ly5zdSBdOyB0aGVuCiAg"
    "ICAgIG12IC1mIGFwcF9wcm9jZXNzMzJfb3JpZ2luYWwgYXBwX3Byb2Nlc3MzMiAyPi9kZXYvbnVsbAogICAgICBtdiAtZiBhcHBf"
    "cHJvY2VzczY0X29yaWdpbmFsIGFwcF9wcm9jZXNzNjQgMj4vZGV2L251bGwKICAgICAgbXYgLWYgaW5zdGFsbC1yZWNvdmVyeV9v"
    "cmlnaW5hbC5zaCBpbnN0YWxsLXJlY292ZXJ5LnNoIDI+L2Rldi9udWxsCiAgICAgIGlmIFsgLWUgYXBwX3Byb2Nlc3M2NCBdOyB0"
    "aGVuCiAgICAgICAgbG4gLXNmIGFwcF9wcm9jZXNzNjQgYXBwX3Byb2Nlc3MKICAgICAgZWxpZiBbIC1lIGFwcF9wcm9jZXNzMzIg"
    "XTsgdGhlbgogICAgICAgIGxuIC1zZiBhcHBfcHJvY2VzczMyIGFwcF9wcm9jZXNzCiAgICAgIGZpCiAgICBmaQogICAgIyBNb3Jl"
    "IFN1cGVyU1UsIFN1cGVyVXNlciAmIFJPTSBzdQogICAgY2QgLi4KICAgIHJtIC1yZiAucGluIGJpbi8uZXh0IGV0Yy8uaW5zdGFs"
    "bGVkX3N1X2RhZW1vbiBldGMvLmhhc19zdV9kYWVtb24gXAogICAgeGJpbi9kYWVtb25zdSB4YmluL3N1IHhiaW4vc3Vnb3RlIHhi"
    "aW4vc3Vnb3RlLW1rc2ggeGJpbi9zdXBvbGljeSBcCiAgICBiaW4vYXBwX3Byb2Nlc3NfaW5pdCBiaW4vc3UgL2NhY2hlL3N1IGxp"
    "Yi9saWJzdXBvbC5zbyBsaWI2NC9saWJzdXBvbC5zbyBcCiAgICBzdS5kIGV0Yy9pbml0LmQvOTlTdXBlclNVRGFlbW9uIGV0Yy9p"
    "bnN0YWxsLXJlY292ZXJ5LnNoIC9jYWNoZS9pbnN0YWxsLXJlY292ZXJ5LnNoIFwKICAgIC5zdXBlcnN1IC9jYWNoZS8uc3VwZXJz"
    "dSAvZGF0YS8uc3VwZXJzdSBcCiAgICBhcHAvU3VwZXJ1c2VyLmFwayBhcHAvU3VwZXJTVSAvY2FjaGUvU3VwZXJ1c2VyLmFwawog"
    "IGVsaWYgWyAtZiAvY2FjaGUvc3UuaW1nIC1vIC1mIC9kYXRhL3N1LmltZyAtbyAtZCAvZGF0YS9zdSAtbyAtZCAvZGF0YS9hZGIv"
    "c3UgXTsgdGhlbgogICAgdWlfcHJpbnQgIi0gUmVtb3Zpbmcgc3lzdGVtbGVzcyBpbnN0YWxsZWQgcm9vdCIKICAgIHVtb3VudCAt"
    "bCAvc3UgMj4vZGV2L251bGwKICAgIHJtIC1yZiAvY2FjaGUvc3UuaW1nIC9kYXRhL3N1LmltZyAvZGF0YS9zdSAvZGF0YS9hZGIv"
    "c3UgL2RhdGEvYWRiL3N1aGlkZSBcCiAgICAvY2FjaGUvLnN1cGVyc3UgL2RhdGEvLnN1cGVyc3UgL2NhY2hlL3N1cGVyc3VfaW5z"
    "dGFsbCAvZGF0YS9zdXBlcnN1X2luc3RhbGwKICBmaQogIGNkICRUTVBESVIKfQoKYXBpX2xldmVsX2FyY2hfZGV0ZWN0KCkgewog"
    "IEFQST0kKGdyZXBfZ2V0X3Byb3Agcm8uYnVpbGQudmVyc2lvbi5zZGspCiAgQUJJPSQoZ3JlcF9nZXRfcHJvcCByby5wcm9kdWN0"
    "LmNwdS5hYmkpCiAgaWYgWyAiJEFCSSIgPSAiYXJtNjQtdjhhIiBdOyB0aGVuCiAgICBBUkNIPWFybTY0CiAgICBBQkkzMj1hcm1l"
    "YWJpLXY3YQogICAgSVM2NEJJVD10cnVlCiAgZWxpZiBbICIkQUJJIiA9ICJ4ODZfNjQiIF07IHRoZW4KICAgIEFSQ0g9eDY0CiAg"
    "ICBBQkkzMj14ODYKICAgIElTNjRCSVQ9dHJ1ZQogIGVsaWYgWyAiJEFCSSIgPSAiYXJtZWFiaS12N2EiIF07IHRoZW4KICAgIEFS"
    "Q0g9YXJtCiAgICBBQkkzMj1hcm1lYWJpLXY3YQogICAgSVM2NEJJVD1mYWxzZQogIGVsaWYgWyAiJEFCSSIgPSAieDg2IiBdOyB0"
    "aGVuCiAgICBBUkNIPXg4NgogICAgQUJJMzI9eDg2CiAgICBJUzY0QklUPWZhbHNlCiAgZWxpZiBbICIkQUJJIiA9ICJyaXNjdjY0"
    "IiBdOyB0aGVuCiAgICBBUkNIPXJpc2N2NjQKICAgIEFCSTMyPXJpc2N2MzIKICAgIElTNjRCSVQ9dHJ1ZQogIGZpCn0KCmNoZWNr"
    "X2RhdGEoKSB7CiAgREFUQT1mYWxzZQogIERBVEFfREU9ZmFsc2UKICBpZiBncmVwICcgL2RhdGEgJyAvcHJvYy9tb3VudHMgfCBn"
    "cmVwIC12cSAndG1wZnMnOyB0aGVuCiAgICAjIFRlc3QgaWYgZGF0YSBpcyB3cml0YWJsZQogICAgdG91Y2ggL2RhdGEvLnJ3ICYm"
    "IHJtIC9kYXRhLy5ydyAmJiBEQVRBPXRydWUKICAgICMgVGVzdCBpZiBkYXRhIGlzIGRlY3J5cHRlZAogICAgJERBVEEgJiYgWyAt"
    "ZCAvZGF0YS9hZGIgXSAmJiB0b3VjaCAvZGF0YS9hZGIvLnJ3ICYmIHJtIC9kYXRhL2FkYi8ucncgJiYgREFUQV9ERT10cnVlCiAg"
    "ICAkREFUQV9ERSAmJiBbIC1kIC9kYXRhL2FkYi9tYWdpc2sgXSB8fCBta2RpciAvZGF0YS9hZGIvbWFnaXNrIHx8IERBVEFfREU9"
    "ZmFsc2UKICBmaQogIE1BR0lTS0JJTj0iL2RhdGEvbWFnaXNrIgogICREQVRBIHx8IE1BR0lTS0JJTj0iL2NhY2hlL2RhdGFfYWRi"
    "L21hZ2lzayIKICAkREFUQV9ERSAmJiBNQUdJU0tCSU49Ii9kYXRhL2FkYi9tYWdpc2siCn0KCnJ1bl9taWdyYXRpb25zKCkgewog"
    "IGxvY2FsIFNIQTEKICBsb2NhbCBUQVJHRVQKICAjIExlZ2FjeSBhcHAgaW5zdGFsbGF0aW9uCiAgbG9jYWwgQkFDS1VQPSRNQUdJ"
    "U0tCSU4vc3RvY2tfYm9vdCouZ3oKICBpZiBbIC1mICRCQUNLVVAgXTsgdGhlbgogICAgY3AgJEJBQ0tVUCAvZGF0YQogICAgcm0g"
    "LWYgJEJBQ0tVUAogIGZpCgogICMgTGVnYWN5IGJhY2t1cAogIGZvciBneiBpbiAvZGF0YS9zdG9ja19ib290Ki5nejsgZG8KICAg"
    "IFsgLWYgJGd6IF0gfHwgYnJlYWsKICAgIFNIQTE9JChiYXNlbmFtZSAkZ3ogfCBzZWQgLWUgJ3Mvc3RvY2tfYm9vdF8vLycgLWUg"
    "J3MvLmltZy5nei8vJykKICAgIFsgLXogJFNIQTEgXSAmJiBicmVhawogICAgbWtkaXIgL2RhdGEvbWFnaXNrX2JhY2t1cF8ke1NI"
    "QTF9IDI+L2Rldi9udWxsCiAgICBtdiAkZ3ogL2RhdGEvbWFnaXNrX2JhY2t1cF8ke1NIQTF9L2Jvb3QuaW1nLmd6CiAgZG9uZQoK"
    "ICAjIFN0b2NrIGJhY2t1cHMKICBTSEExPQogIGZvciBuYW1lIGluIGJvb3QgZHRiIGR0Ym8gZHRiczsgZG8KICAgIEJBQ0tVUD0k"
    "TUFHSVNLQklOL3N0b2NrXyR7bmFtZX0uaW1nCiAgICBbIC1mICRCQUNLVVAgXSB8fCBjb250aW51ZQogICAgaWYgWyAkbmFtZSA9"
    "ICdib290JyBdOyB0aGVuCiAgICAgIFNIQTE9JCgkTUFHSVNLQklOL21hZ2lza2Jvb3Qgc2hhMSAkQkFDS1VQKQogICAgICBta2Rp"
    "ciAvZGF0YS9tYWdpc2tfYmFja3VwXyR7U0hBMX0gMj4vZGV2L251bGwKICAgIGZpCiAgICBbIC16ICRTSEExIF0gJiYgYnJlYWsK"
    "ICAgIFRBUkdFVD0vZGF0YS9tYWdpc2tfYmFja3VwXyR7U0hBMX0vJHtuYW1lfS5pbWcKICAgIGNwICRCQUNLVVAgJFRBUkdFVAog"
    "ICAgcm0gLWYgJEJBQ0tVUAogICAgZ3ppcCAtOWYgJFRBUkdFVAogIGRvbmUKCiAgY29weV9wcmVpbml0X2ZpbGVzCn0KCmNvcHlf"
    "cHJlaW5pdF9maWxlcygpIHsKICBsb2NhbCBQUkVJTklURElSPSRNQUdJU0tUTVAvLm1hZ2lzay9wcmVpbml0CiAgaWYgWyAhIC1k"
    "ICRQUkVJTklURElSIF07IHRoZW4KICAgIHVpX3ByaW50ICItIFVuYWJsZSB0byBmaW5kIHByZWluaXQgZGlyIgogICAgcmV0dXJu"
    "IDEKICBmaQoKICAjIENvcHkgYWxsIGVuYWJsZWQgc2Vwb2xpY3kucnVsZQogIGZvciByIGluIC9kYXRhL2FkYi9tb2R1bGVzKi8q"
    "L3NlcG9saWN5LnJ1bGU7IGRvCiAgICBbIC1mICIkciIgXSB8fCBjb250aW51ZQogICAgbG9jYWwgTU9ERElSPSR7ciUvKn0KICAg"
    "IFsgLWYgJE1PRERJUi9kaXNhYmxlIF0gJiYgY29udGludWUKICAgIFsgLWYgJE1PRERJUi9yZW1vdmUgXSAmJiBjb250aW51ZQog"
    "ICAgWyAtZiAkTU9ERElSL3VwZGF0ZSBdICYmIGNvbnRpbnVlCiAgICBjYXQgJHIKICAgIGVjaG8KICBkb25lID4gJFBSRUlOSVRE"
    "SVIvc2Vwb2xpY3kucnVsZQp9CgojIyMjIyMjIyMjIyMjIyMjIwojIE1vZHVsZSBSZWxhdGVkCiMjIyMjIyMjIyMjIyMjIyMjCgpz"
    "ZXRfcGVybSgpIHsKICBjaG93biAkMjokMyAkMSB8fCByZXR1cm4gMQogIGNobW9kICQ0ICQxIHx8IHJldHVybiAxCiAgbG9jYWwg"
    "Q09OPSQ1CiAgWyAteiAkQ09OIF0gJiYgQ09OPXU6b2JqZWN0X3I6c3lzdGVtX2ZpbGU6czAKICBjaGNvbiAkQ09OICQxIHx8IHJl"
    "dHVybiAxCn0KCnNldF9wZXJtX3JlY3Vyc2l2ZSgpIHsKICBmaW5kICQxIC10eXBlIGQgMj4vZGV2L251bGwgfCB3aGlsZSByZWFk"
    "IGRpcjsgZG8KICAgIHNldF9wZXJtICRkaXIgJDIgJDMgJDQgJDYKICBkb25lCiAgZmluZCAkMSAtdHlwZSBmIC1vIC10eXBlIGwg"
    "Mj4vZGV2L251bGwgfCB3aGlsZSByZWFkIGZpbGU7IGRvCiAgICBzZXRfcGVybSAkZmlsZSAkMiAkMyAkNSAkNgogIGRvbmUKfQoK"
    "bWt0b3VjaCgpIHsKICBta2RpciAtcCAkezElLyp9IDI+L2Rldi9udWxsCiAgWyAteiAkMiBdICYmIHRvdWNoICQxIHx8IGVjaG8g"
    "JDIgPiAkMQogIGNobW9kIDY0NCAkMQp9Cgpib290X2FjdGlvbnMoKSB7IHJldHVybjsgfQoKIyBSZXF1aXJlIFpJUEZJTEUgdG8g"
    "YmUgc2V0CmlzX2xlZ2FjeV9zY3JpcHQoKSB7CiAgdW56aXAgLWwgIiRaSVBGSUxFIiBpbnN0YWxsLnNoIHwgZ3JlcCAtcSBpbnN0"
    "YWxsLnNoCiAgcmV0dXJuICQ/Cn0KCiMgJDEgPSBNT0RQQVRICnNldF9kZWZhdWx0X3Blcm0oKSB7CiAgc2V0X3Blcm1fcmVjdXJz"
    "aXZlICQxIDAgMCAwNzU1IDA2NDQKICBzZXRfcGVybV9yZWN1cnNpdmUgJDEvc3lzdGVtL2JpbiAwIDIwMDAgMDc1NSAwNzU1CiAg"
    "c2V0X3Blcm1fcmVjdXJzaXZlICQxL3N5c3RlbS94YmluIDAgMjAwMCAwNzU1IDA3NTUKICBzZXRfcGVybV9yZWN1cnNpdmUgJDEv"
    "c3lzdGVtL3N5c3RlbV9leHQvYmluIDAgMjAwMCAwNzU1IDA3NTUKICBzZXRfcGVybV9yZWN1cnNpdmUgJDEvc3lzdGVtL3ZlbmRv"
    "ci9iaW4gMCAyMDAwIDA3NTUgMDc1NSB1Om9iamVjdF9yOnZlbmRvcl9maWxlOnMwCn0KCiMgUmVxdWlyZSBPVVRGRCwgWklQRklM"
    "RSB0byBiZSBzZXQKaW5zdGFsbF9tb2R1bGUoKSB7CiAgcm0gLXJmICRUTVBESVIKICBta2RpciAtcCAkVE1QRElSCiAgY2hjb24g"
    "dTpvYmplY3RfcjpzeXN0ZW1fZmlsZTpzMCAkVE1QRElSCiAgY2QgJFRNUERJUgoKICBzZXR1cF9mbGFzaGFibGUKICBtb3VudF9w"
    "YXJ0aXRpb25zCiAgYXBpX2xldmVsX2FyY2hfZGV0ZWN0CgogICMgU2V0dXAgYnVzeWJveCBhbmQgYmluYXJpZXMKICBpZiAkQk9P"
    "VE1PREU7IHRoZW4KICAgIGJvb3RfYWN0aW9ucwogIGVsc2UKICAgIHJlY292ZXJ5X2FjdGlvbnMKICBmaQoKICAjIEV4dHJhY3Qg"
    "cHJvcCBmaWxlCiAgdW56aXAgLW8gIiRaSVBGSUxFIiBtb2R1bGUucHJvcCAtZCAkVE1QRElSID4mMgogIFsgISAtZiAkVE1QRElS"
    "L21vZHVsZS5wcm9wIF0gJiYgYWJvcnQgIiEgVGhpcyB6aXAgaXMgbm90IGEgTWFnaXNrIG1vZHVsZSEiCgogIGxvY2FsIE1PRERJ"
    "Uk5BTUU9bW9kdWxlcwogICRCT09UTU9ERSAmJiBNT0RESVJOQU1FPW1vZHVsZXNfdXBkYXRlCiAgbG9jYWwgTU9EVUxFUk9PVD0v"
    "ZGF0YS9hZGIvJE1PRERJUk5BTUUKICBNT0RJRD0kKGdyZXBfcHJvcCBpZCAkVE1QRElSL21vZHVsZS5wcm9wKQogIE1PRE5BTUU9"
    "JChncmVwX3Byb3AgbmFtZSAkVE1QRElSL21vZHVsZS5wcm9wKQogIE1PREFVVEg9JChncmVwX3Byb3AgYXV0aG9yICRUTVBESVIv"
    "bW9kdWxlLnByb3ApCiAgTU9EUEFUSD0kTU9EVUxFUk9PVC8kTU9ESUQKCiAgIyBDcmVhdGUgbW9kIHBhdGhzCiAgcm0gLXJmICRN"
    "T0RQQVRICiAgbWtkaXIgLXAgJE1PRFBBVEgKICBjaGNvbiB1Om9iamVjdF9yOnN5c3RlbV9maWxlOnMwICRNT0RQQVRICgogIGlm"
    "IGlzX2xlZ2FjeV9zY3JpcHQ7IHRoZW4KICAgIHVuemlwIC1vaiAiJFpJUEZJTEUiIG1vZHVsZS5wcm9wIGluc3RhbGwuc2ggdW5p"
    "bnN0YWxsLnNoICdjb21tb24vKicgLWQgJFRNUERJUiA+JjIKCiAgICAjIExvYWQgaW5zdGFsbCBzY3JpcHQKICAgIC4gJFRNUERJ"
    "Ui9pbnN0YWxsLnNoCgogICAgIyBDYWxsYmFja3MKICAgIHByaW50X21vZG5hbWUKICAgIG9uX2luc3RhbGwKCiAgICBbIC1mICRU"
    "TVBESVIvdW5pbnN0YWxsLnNoIF0gJiYgY3AgLWFmICRUTVBESVIvdW5pbnN0YWxsLnNoICRNT0RQQVRIL3VuaW5zdGFsbC5zaAog"
    "ICAgJFNLSVBNT1VOVCAmJiB0b3VjaCAkTU9EUEFUSC9za2lwX21vdW50CiAgICAkUFJPUEZJTEUgJiYgY3AgLWFmICRUTVBESVIv"
    "c3lzdGVtLnByb3AgJE1PRFBBVEgvc3lzdGVtLnByb3AKICAgIGNwIC1hZiAkVE1QRElSL21vZHVsZS5wcm9wICRNT0RQQVRIL21v"
    "ZHVsZS5wcm9wCiAgICAkUE9TVEZTREFUQSAmJiBjcCAtYWYgJFRNUERJUi9wb3N0LWZzLWRhdGEuc2ggJE1PRFBBVEgvcG9zdC1m"
    "cy1kYXRhLnNoCiAgICAkTEFURVNUQVJUU0VSVklDRSAmJiBjcCAtYWYgJFRNUERJUi9zZXJ2aWNlLnNoICRNT0RQQVRIL3NlcnZp"
    "Y2Uuc2gKCiAgICB1aV9wcmludCAiLSBTZXR0aW5nIHBlcm1pc3Npb25zIgogICAgc2V0X3Blcm1pc3Npb25zCiAgZWxzZQogICAg"
    "cHJpbnRfdGl0bGUgIiRNT0ROQU1FIiAiYnkgJE1PREFVVEgiCiAgICBwcmludF90aXRsZSAiUG93ZXJlZCBieSBNYWdpc2siCgog"
    "ICAgdW56aXAgLW8gIiRaSVBGSUxFIiBjdXN0b21pemUuc2ggLWQgJE1PRFBBVEggPiYyCgogICAgaWYgISBncmVwIC1xICdeU0tJ"
    "UFVOWklQPTEkJyAkTU9EUEFUSC9jdXN0b21pemUuc2ggMj4vZGV2L251bGw7IHRoZW4KICAgICAgdWlfcHJpbnQgIi0gRXh0cmFj"
    "dGluZyBtb2R1bGUgZmlsZXMiCiAgICAgIHVuemlwIC1vICIkWklQRklMRSIgLXggJ01FVEEtSU5GLyonIC1kICRNT0RQQVRIID4m"
    "MgogICAgICBzZXRfZGVmYXVsdF9wZXJtICRNT0RQQVRICiAgICBmaQoKICAgICMgTG9hZCBjdXN0b21pemF0aW9uIHNjcmlwdAog"
    "ICAgWyAtZiAkTU9EUEFUSC9jdXN0b21pemUuc2ggXSAmJiAuICRNT0RQQVRIL2N1c3RvbWl6ZS5zaAogIGZpCgogICMgSGFuZGxl"
    "IHJlcGxhY2UgZm9sZGVycwogIGZvciBUQVJHRVQgaW4gJFJFUExBQ0U7IGRvCiAgICB1aV9wcmludCAiLSBSZXBsYWNlIHRhcmdl"
    "dDogJFRBUkdFVCIKICAgIG1rdG91Y2ggJE1PRFBBVEgkVEFSR0VULy5yZXBsYWNlCiAgZG9uZQoKICBmb3IgVEFSR0VUIGluICRS"
    "RU1PVkU7IGRvCiAgICB1aV9wcmludCAiLSBSZW1vdmUgdGFyZ2V0OiAkVEFSR0VUIgogICAgbWtkaXIgLXAgJChkaXJuYW1lICRN"
    "T0RQQVRIJFRBUkdFVCkgMj4vZGV2L251bGwKICAgIG1rbm9kICRNT0RQQVRIJFRBUkdFVCBjIDAgMAogIGRvbmUKCiAgaWYgJEJP"
    "T1RNT0RFOyB0aGVuCiAgICAjIFVwZGF0ZSBpbmZvIGZvciBNYWdpc2sgYXBwCiAgICBta3RvdWNoIC9kYXRhL2FkYi9tb2R1bGVz"
    "LyRNT0RJRC91cGRhdGUKICAgIHJtIC1yZiAvZGF0YS9hZGIvbW9kdWxlcy8kTU9ESUQvcmVtb3ZlIDI+L2Rldi9udWxsCiAgICBy"
    "bSAtcmYgL2RhdGEvYWRiL21vZHVsZXMvJE1PRElEL2Rpc2FibGUgMj4vZGV2L251bGwKICAgIGNwIC1hZiAkTU9EUEFUSC9tb2R1"
    "bGUucHJvcCAvZGF0YS9hZGIvbW9kdWxlcy8kTU9ESUQvbW9kdWxlLnByb3AKICBmaQoKICAjIENvcHkgb3ZlciBjdXN0b20gc2Vw"
    "b2xpY3kgcnVsZXMKICBpZiBbIC1mICRNT0RQQVRIL3NlcG9saWN5LnJ1bGUgXTsgdGhlbgogICAgdWlfcHJpbnQgIi0gSW5zdGFs"
    "bGluZyBjdXN0b20gc2Vwb2xpY3kgcnVsZXMiCiAgICBjb3B5X3ByZWluaXRfZmlsZXMKICBmaQoKICAjIFJlbW92ZSBzdHVmZiB0"
    "aGF0IGRvZXNuJ3QgYmVsb25nIHRvIG1vZHVsZXMgYW5kIGNsZWFuIHVwIGFueSBlbXB0eSBkaXJlY3RvcmllcwogIHJtIC1yZiBc"
    "CiAgJE1PRFBBVEgvc3lzdGVtL3BsYWNlaG9sZGVyICRNT0RQQVRIL2N1c3RvbWl6ZS5zaCBcCiAgJE1PRFBBVEgvUkVBRE1FLm1k"
    "ICRNT0RQQVRILy5naXQqCiAgcm1kaXIgLXAgJE1PRFBBVEggMj4vZGV2L251bGwKCiAgY2QgLwogICRCT09UTU9ERSB8fCByZWNv"
    "dmVyeV9jbGVhbnVwCiAgcm0gLXJmICRUTVBESVIKCiAgdWlfcHJpbnQgIi0gRG9uZSIKfQoKIyMjIyMjIyMjIwojIFByZXNldHMK"
    "IyMjIyMjIyMjIwoKIyBEZXRlY3Qgd2hldGhlciBpbiBib290IG1vZGUKWyAteiAkQk9PVE1PREUgXSAmJiBwcyB8IGdyZXAgenln"
    "b3RlIHwgZ3JlcCAtcXYgZ3JlcCAmJiBCT09UTU9ERT10cnVlClsgLXogJEJPT1RNT0RFIF0gJiYgcHMgLUEgMj4vZGV2L251bGwg"
    "fCBncmVwIHp5Z290ZSB8IGdyZXAgLXF2IGdyZXAgJiYgQk9PVE1PREU9dHJ1ZQpbIC16ICRCT09UTU9ERSBdICYmIEJPT1RNT0RF"
    "PWZhbHNlCgpUTVBESVI9L2Rldi90bXAKTUFHSVNLQklOPSIvZGF0YS9hZGIvbWFnaXNrIgo="
)


def pick_official(rel_list, fallback_b64, label):
    for rel in rel_list:
        p = root / rel
        if p.exists() and p.stat().st_size > 200:
            print("official %s: repo %s" % (label, rel))
            return base64.b64encode(p.read_bytes()).decode()
    print("official %s: embedded fallback" % label)
    return fallback_b64


boot_patch_b64 = pick_official(
    ["scripts/boot_patch.sh", "native/src/core/boot_patch.sh",
     "app/apk/src/main/assets/boot_patch.sh", "app/core/src/main/assets/boot_patch.sh"],
    OFFICIAL_BOOT_PATCH_B64, "boot_patch.sh")
util_functions_b64 = pick_official(
    ["scripts/util_functions.sh", "app/apk/src/main/assets/util_functions.sh",
     "app/core/src/main/assets/util_functions.sh"],
    OFFICIAL_UTIL_FUNCTIONS_B64, "util_functions.sh")

# 7. 写入成品版原生界面
nex_dir = root / "app/apk/src/main/java/com/yuchuan/nex"
nex_dir.mkdir(parents=True, exist_ok=True)

webui_kt = r'''package com.yuchuan.nex

import android.annotation.SuppressLint
import android.app.Activity
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import java.io.File
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

@Suppress("DEPRECATION", "SetJavaScriptEnabled")
class WebUiActivity : Activity() {

    private lateinit var webView: WebView
    private val jobs = ConcurrentHashMap<String, SpawnJob>()
    private val seq = AtomicInteger(1)

    private class SpawnJob(val proc: Process) {
        val out = StringBuffer()
        val err = StringBuffer()
        val lock = Any()
        var done = false
        var code = -1
        var outRead = 0
        var errRead = 0
    }

    private fun b64(v: String): String = android.util.Base64.encodeToString(
        v.toByteArray(Charsets.UTF_8), android.util.Base64.NO_WRAP
    )

    @SuppressLint("SetJavaScriptEnabled", "JavascriptInterface")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val rawId = intent.getStringExtra("module_id") ?: run {
            finish()
            return
        }
        val moduleId = rawId.replace(Regex("[^A-Za-z0-9._-]"), "")
        if (moduleId.isEmpty()) {
            finish()
            return
        }

        val srcIndex = "/data/adb/modules/$moduleId/webroot/index.html"
        if (!fileExistsAsRoot(srcIndex)) {
            finish()
            return
        }

        val cacheRoot = File(cacheDir, "webui/$moduleId")
        cacheRoot.deleteRecursively()
        cacheRoot.mkdirs()
        runSu("cp -rf /data/adb/modules/$moduleId/webroot/. '${cacheRoot.absolutePath}/'")

        val index = File(cacheRoot, "index.html")
        if (!index.isFile) {
            finish()
            return
        }

        webView = WebView(this)
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.settings.allowFileAccess = true
        webView.settings.setAllowFileAccessFromFileURLs(true)
        webView.settings.setAllowUniversalAccessFromFileURLs(true)

        webView.addJavascriptInterface(Bridge(), "__yuchuan_bridge")

        val shim = """(function(){
var B=window.__yuchuan_bridge;
if(!B)return;
function d64(s){
  if(!s)return "";
  try{
    var b=atob(s),a=new Uint8Array(b.length),i;
    for(i=0;i<b.length;i++)a[i]=b.charCodeAt(i);
    if(typeof TextDecoder!=="undefined")return new TextDecoder("utf-8").decode(a);
    return decodeURIComponent(escape(b));
  }catch(e){return "";}
}
function e64(s){try{return btoa(unescape(encodeURIComponent(s||"")));}catch(e){return "";}}
function q(s){s=String(s);return "'"+s.replace(/'/g,"'\\''")+"'";}
function envStr(o){
  if(!o)return "";
  var a=[],k;
  for(k in o){if(Object.prototype.hasOwnProperty.call(o,k))a.push("export "+k+"="+q(o[k])+";");}
  return a.join(" ");
}
function norm(cmd,opts,cb){
  if(typeof opts==="function"){cb=opts;opts={};}
  if(typeof opts==="undefined"||opts===null)opts={};
  return {cmd:String(cmd),opts:opts,cb:typeof cb==="function"?cb:null};
}
function exec(cmd,opts,cb){
  var a=norm(cmd,opts,cb),r,p,errno,out,err,res;
  try{r=B.execWithOpts(a.cmd,String(a.opts.cwd||""),envStr(a.opts.env));}
  catch(e){r="1||"+e64(String(e));}
  p=String(r).split("|");
  errno=parseInt(p[0],10);if(isNaN(errno))errno=1;
  out=d64(p[1]||"");err=d64(p[2]||"");
  if(a.cb){try{a.cb(errno,out,err);}catch(e){}}
  res={errno:errno,stdout:out,stderr:err};
  return errno===0?Promise.resolve(res):Promise.reject(res);
}
function emitter(){
  var m={};
  return {
    on:function(ev,fn){(m[ev]||(m[ev]=[])).push(fn);return this;},
    once:function(ev,fn){var s=this,w=function(){s.off(ev,w);fn.apply(null,arguments);};return s.on(ev,w);},
    off:function(ev,fn){var a=m[ev]||[],i;if(fn){i=a.indexOf(fn);if(i>=0)a.splice(i,1);}else m[ev]=[];return this;},
    emit:function(ev){var a=(m[ev]||[]).slice(),i;for(i=0;i<a.length;i++){try{a[i].apply(null,Array.prototype.slice.call(arguments,1));}catch(e){}}return a.length>0;}
  };
}
function spawn(cmd,args,opts,cb){
  if(typeof args==="function"){cb=args;args=[];opts={};}
  else if(args&&!Array.isArray(args)&&typeof args==="object"){cb=opts;opts=args;args=[];}
  if(typeof opts==="function"){cb=opts;opts={};}
  opts=opts||{};args=args||[];
  var full=String(cmd),i;
  for(i=0;i<args.length;i++)full+=" "+q(args[i]);
  var cwd=String(opts.cwd||""),env=envStr(opts.env);
  if(env)full=env+" "+full;
  var id="";
  try{id=B.spawnStart(full,cwd);}catch(e){id="";}
  var cp=emitter();
  cp.stdout=emitter();cp.stderr=emitter();
  cp.stdin={write:function(){},end:function(){}};
  cp.kill=function(){try{B.spawnKill(id);}catch(e){}return true;};
  if(cb&&typeof cb==="function")cp.on("exit",cb);
  if(!id){setTimeout(function(){cp.emit("exit",-1);},0);return cp;}
  var exited=false;
  var timer=setInterval(function(){
    var s="",p,no,ne,code;
    try{s=B.spawnPoll(id);}catch(e){}
    p=String(s).split("|");
    no=d64(p[1]||"");ne=d64(p[2]||"");
    if(no)cp.stdout.emit("data",no);
    if(ne)cp.stderr.emit("data",ne);
    if(p[0]==="1"&&!exited){
      exited=true;clearInterval(timer);
      code=parseInt(p[3],10);if(isNaN(code))code=-1;
      cp.emit("exit",code);
      try{B.spawnEnd(id);}catch(e){}
    }
  },80);
  return cp;
}
function readFile(p){try{return d64(B.readFile(String(p)));}catch(e){return "";}}
function writeFile(p,c){try{return B.writeFile(String(p),e64(String(c)));}catch(e){return false;}}
var ksu=window.ksu||(window.ksu={});
ksu.exec=exec;
ksu.execCommand=function(c,cb){return exec(c,{},cb);};
ksu.spawn=spawn;
ksu.toast=function(m){try{B.toast(String(m));}catch(e){}};
ksu.fullScreen=function(v){try{B.fullScreen(!!v);}catch(e){}};
ksu.fs={readFile:readFile,writeFile:writeFile};
ksu.readFile=readFile;ksu.writeFile=writeFile;
var mmrl=window.mmrl||(window.mmrl={});
mmrl.exec=exec;mmrl.execCommand=ksu.execCommand;mmrl.spawn=spawn;
mmrl.toast=ksu.toast;mmrl.fullScreen=ksu.fullScreen;
mmrl.fs=ksu.fs;mmrl.readFile=readFile;mmrl.writeFile=writeFile;
window.__yuchuan_ksu_ready=true;
})();"""

        webView.webViewClient = object : WebViewClient() {
            override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                super.onPageStarted(view, url, favicon)
                view?.evaluateJavascript(shim, null)
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                view?.evaluateJavascript(shim, null)
            }

            override fun onPageCommitVisible(view: WebView?, url: String?) {
                super.onPageCommitVisible(view, url)
                view?.evaluateJavascript(shim, null)
            }
        }

        webView.loadUrl("file://${index.absolutePath}")
        setContentView(webView)
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }

    override fun onDestroy() {
        jobs.values.forEach { try { it.proc.destroy() } catch (e: Exception) {} }
        jobs.clear()
        super.onDestroy()
    }

    inner class Bridge {
        @JavascriptInterface
        fun execSync(cmd: String): String = runSu(cmd)

        @JavascriptInterface
        fun execWithOpts(cmd: String, cwd: String, env: String): String {
            return try {
                val prefix = (if (cwd.isEmpty()) "" else "cd '$cwd'; ") + env
                val proc = ProcessBuilder("su", "-c", prefix + cmd)
                    .redirectErrorStream(false)
                    .start()
                val out = proc.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                val err = proc.errorStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                val code = proc.waitFor()
                code.toString() + "|" + b64(out) + "|" + b64(err)
            } catch (e: Exception) {
                "1||" + b64(e.message ?: "exec failed")
            }
        }

        @JavascriptInterface
        fun spawnStart(cmd: String, cwd: String): String {
            return try {
                val full = if (cwd.isEmpty()) cmd else "cd '$cwd'; $cmd"
                val proc = ProcessBuilder("su", "-c", full).start()
                val id = "j" + seq.getAndIncrement()
                val job = SpawnJob(proc)
                jobs[id] = job
                Thread {
                    try {
                        proc.inputStream.bufferedReader(Charsets.UTF_8).forEachLine {
                            synchronized(job.lock) { job.out.append(it).append('\n') }
                        }
                    } catch (e: Exception) {}
                }.start()
                Thread {
                    try {
                        proc.errorStream.bufferedReader(Charsets.UTF_8).forEachLine {
                            synchronized(job.lock) { job.err.append(it).append('\n') }
                        }
                    } catch (e: Exception) {}
                }.start()
                Thread {
                    try { proc.waitFor() } catch (e: Exception) {}
                    synchronized(job.lock) {
                        job.code = try { proc.exitValue() } catch (e: Exception) { -1 }
                        job.done = true
                    }
                }.start()
                id
            } catch (e: Exception) {
                ""
            }
        }

        @JavascriptInterface
        fun spawnPoll(id: String): String {
            val j = jobs[id] ?: return "1|||-1"
            val o: String
            val e: String
            val done: Boolean
            val code: Int
            synchronized(j.lock) {
                o = j.out.substring(j.outRead); j.outRead = j.out.length
                e = j.err.substring(j.errRead); j.errRead = j.err.length
                done = j.done; code = j.code
            }
            return (if (done) "1" else "0") + "|" + b64(o) + "|" + b64(e) + "|" + code
        }

        @JavascriptInterface
        fun spawnKill(id: String) {
            try { jobs[id]?.proc?.destroy() } catch (e: Exception) {}
        }

        @JavascriptInterface
        fun spawnEnd(id: String) {
            jobs.remove(id)
        }

        @JavascriptInterface
        fun toast(msg: String) {
            runOnUiThread {
                Toast.makeText(this@WebUiActivity, msg, Toast.LENGTH_SHORT).show()
            }
        }

        @JavascriptInterface
        fun fullScreen(on: Boolean) {
            runOnUiThread {
                val v = window.decorView
                v.systemUiVisibility = if (on) {
                    android.view.View.SYSTEM_UI_FLAG_FULLSCREEN or
                        android.view.View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                        android.view.View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                } else {
                    0
                }
            }
        }

        @JavascriptInterface
        fun readFile(path: String): String {
            val p = path.replace(Regex("[^A-Za-z0-9._/-]"), "")
            if (p.isEmpty()) return ""
            return b64(runSu("cat '$p' 2>/dev/null"))
        }

        @JavascriptInterface
        fun writeFile(path: String, data: String): Boolean {
            return try {
                val p = path.replace(Regex("[^A-Za-z0-9._/-]"), "")
                if (p.isEmpty()) return false
                val bytes = android.util.Base64.decode(data, android.util.Base64.DEFAULT)
                val tmp = File(cacheDir, "webui_write.tmp")
                tmp.writeBytes(bytes)
                val dir = p.substringBeforeLast('/', "")
                val mk = if (dir.isEmpty()) "" else "mkdir -p '$dir' 2>/dev/null; "
                runSu(mk + "cp -f '${tmp.absolutePath}' '$p' 2>&1")
                runSu("test -f '$p' && echo YES").trim() == "YES"
            } catch (e: Exception) {
                false
            }
        }
    }

    private fun fileExistsAsRoot(path: String): Boolean {
        return runSu("test -f '$path' && echo YES").trim() == "YES"
    }

    private fun runSu(cmd: String): String {
        return try {
            val proc = ProcessBuilder("su", "-c", cmd)
                .redirectErrorStream(true)
                .start()
            val out = proc.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            proc.waitFor()
            out
        } catch (e: Exception) {
            e.message ?: ""
        }
    }
}
'''
(nex_dir / "WebUiActivity.kt").write_text(webui_kt, encoding="utf-8")

main_kt = r'''package com.yuchuan.nex

import android.app.Activity
import android.app.AlertDialog
import android.app.ProgressDialog
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.WebView
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import java.io.File
import java.io.FileOutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.zip.ZipFile

@Suppress("DEPRECATION")
class NexMainActivity : Activity() {

    companion object {
        private const val OFFICIAL_BOOT_PATCH_B64 = "__BOOT_PATCH_B64__"
        private const val OFFICIAL_UTIL_FUNCTIONS_B64 = "__UTIL_FUNCTIONS_B64__"
    }

    private fun writeEmbeddedScript(b64: String, dst: File): Boolean {
        return try {
            val data = android.util.Base64.decode(b64, android.util.Base64.DEFAULT)
            dst.writeBytes(data)
            dst.setExecutable(true, false)
            true
        } catch (e: Exception) {
            false
        }
    }


    private var currentTab = 0
    private var rootActive = false
    private var contentBox: LinearLayout? = null
    private var bottomBar: LinearLayout? = null
    private var fab: TextView? = null
    private var currentSearch = ""
    private var cachedModules: List<ModInfo> = emptyList()
    private var cachedSu: List<SuInfo> = emptyList()
    private var modulesLoading = false
    private var suLoaded = false
    private var showSystemApps = false
    private var suSortMode = 0
    private var suSortReverse = false
    private var moduleSortMode = 0

    private var checkModuleUpdates = false
    private var legacySu = true
    private var unmountModule = true
    private var hideSelinux = true
    private var suLog = false
    private var adbRoot = false
    private var restrictShell = false
    private var softReboot = false
    private var defaultUnmount = true
    private var webViewDebug = false
    private var uiStyle = "Material"
    private var accentColor = "蓝色"
    private var appProfile = "默认模板"

    private var bgMain = Color.parseColor("#0B0D10")
    private var cardBg = Color.parseColor("#17191E")
    private var cardBg2 = Color.parseColor("#1E2127")
    private val textMain = Color.parseColor("#F2F3F5")
    private val textSub = Color.parseColor("#9AA0A6")
    private val textDesc = Color.parseColor("#C4C7CC")
    private var accent = Color.parseColor("#3D7BFF")
    private val blueLight = Color.parseColor("#4CA6FF")
    private val bluePillBg = Color.parseColor("#1E3A6E")
    private val grayPillBg = Color.parseColor("#2C3036")
    private val greenAccent = Color.parseColor("#4CAF50")
    private val greenBg = Color.parseColor("#143524")
    private val redAccent = Color.parseColor("#F28B82")
    private val redBg = Color.parseColor("#3B1B1E")
    private val dividerColor = Color.parseColor("#262A31")

    data class ModInfo(
        val id: String,
        val name: String,
        val version: String,
        val author: String,
        val desc: String,
        val enabled: Boolean,
        val hasWebUi: Boolean,
        val hasAction: Boolean
    )

    data class SuInfo(
        val uid: Int,
        val label: String,
        val pkg: String,
        val policy: Int,
        val installTime: Long,
        val updateTime: Long,
        val extraCount: Int = 0
    )

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()

    private fun rounded(color: Int, radiusDp: Int, strokeColor: Int = 0, strokeDp: Int = 0): GradientDrawable {
        return GradientDrawable().apply {
            cornerRadius = dp(radiusDp).toFloat()
            setColor(color)
            if (strokeColor != 0 && strokeDp > 0) {
                setStroke(dp(strokeDp), strokeColor)
            }
        }
    }

    private fun prefs() = getSharedPreferences("yuchuan_nex", MODE_PRIVATE)

    private fun loadSettings() {
        val p = prefs()
        checkModuleUpdates = p.getBoolean("checkModuleUpdates", false)
        legacySu = p.getBoolean("legacySu", true)
        unmountModule = p.getBoolean("unmountModule", true)
        hideSelinux = p.getBoolean("hideSelinux", true)
        suLog = p.getBoolean("suLog", false)
        adbRoot = p.getBoolean("adbRoot", false)
        restrictShell = p.getBoolean("restrictShell", false)
        softReboot = p.getBoolean("softReboot", false)
        defaultUnmount = p.getBoolean("defaultUnmount", true)
        webViewDebug = p.getBoolean("webViewDebug", false)
        uiStyle = p.getString("uiStyle", "Material") ?: "Material"
        accentColor = p.getString("accentColor", "蓝色") ?: "蓝色"
        appProfile = p.getString("appProfile", "默认模板") ?: "默认模板"

        accent = when (accentColor) {
            "绿色" -> Color.parseColor("#2E9E6B")
            "紫色" -> Color.parseColor("#7C5CFF")
            "红色" -> Color.parseColor("#E5534B")
            else -> Color.parseColor("#3D7BFF")
        }
        when (uiStyle) {
            "KernelSU 风格" -> {
                bgMain = Color.parseColor("#0C1117")
                cardBg = Color.parseColor("#141B24")
                cardBg2 = Color.parseColor("#1B2430")
            }
            "极简" -> {
                bgMain = Color.parseColor("#000000")
                cardBg = Color.parseColor("#101010")
                cardBg2 = Color.parseColor("#181818")
            }
            else -> {
                bgMain = Color.parseColor("#0B0D10")
                cardBg = Color.parseColor("#17191E")
                cardBg2 = Color.parseColor("#1E2127")
            }
        }
        WebView.setWebContentsDebuggingEnabled(webViewDebug)
    }

    private fun saveBool(key: String, value: Boolean) {
        prefs().edit().putBoolean(key, value).apply()
    }

    private fun saveStr(key: String, value: String) {
        prefs().edit().putString(key, value).apply()
    }

    private fun versionLabel(): String = "v1.0.0 (31100)"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        loadSettings()
        rootActive = isRootActive()
        window.statusBarColor = bgMain
        window.navigationBarColor = bgMain

        val rootFrame = FrameLayout(this).apply {
            setBackgroundColor(bgMain)
        }

        val scroll = ScrollView(this).apply {
            setFillViewport(true)
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        contentBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(18), dp(16), dp(118))
        }
        scroll.addView(contentBox)
        rootFrame.addView(scroll)

        fab = TextView(this).apply {
            text = "+"
            textSize = 28f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            background = rounded(accent, 28)
            layoutParams = FrameLayout.LayoutParams(dp(56), dp(56)).apply {
                gravity = Gravity.BOTTOM or Gravity.END
                setMargins(0, 0, dp(20), dp(96))
            }
            visibility = View.GONE
            setOnClickListener { pickModuleZip() }
        }
        rootFrame.addView(fab)

        bottomBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(dp(10), dp(8), dp(10), dp(8))
            background = rounded(Color.parseColor("#1B1E24"), 30, Color.parseColor("#32363F"), 1)
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                dp(64)
            ).apply {
                gravity = Gravity.BOTTOM
                setMargins(dp(18), 0, dp(18), dp(18))
            }
        }
        rootFrame.addView(bottomBar)

        setContentView(rootFrame)
        rebuildBottomBar()
        switchTab(0)
    }

    override fun onResume() {
        super.onResume()
        val now = isRootActive()
        if (now != rootActive) {
            rootActive = now
            suLoaded = false
            cachedModules = emptyList()
            modulesLoading = false
            contentBox?.setPadding(dp(16), dp(18), dp(16), dp(118))
            rebuildBottomBar()
            if (!rootActive) {
                switchTab(0)
            } else {
                switchTab(currentTab)
            }
        } else {
            rebuildBottomBar()
        }
    }

    private fun rebuildBottomBar() {
        val bar = bottomBar ?: return
        bar.removeAllViews()
        bar.visibility = View.VISIBLE
        if (!rootActive) {
            fab?.visibility = View.GONE
            val item = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f)
                background = rounded(Color.parseColor("#253C6E"), 22)
                setOnClickListener { switchTab(0) }
            }
            item.addView(TextView(this).apply {
                text = "⌂"
                textSize = 18f
                setTextColor(blueLight)
                gravity = Gravity.CENTER
            })
            item.addView(TextView(this).apply {
                text = "主页"
                textSize = 11f
                setTextColor(blueLight)
                gravity = Gravity.CENTER
            })
            bar.addView(item)
            return
        }
        val titles = arrayOf("主页", "超级用户", "模块", "设置")
        val icons = arrayOf("⌂", "#", "◈", "⚙")
        for (i in titles.indices) {
            val selected = i == currentTab
            val item = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f)
                background = if (selected) rounded(Color.parseColor("#253C6E"), 22) else null
                setOnClickListener { switchTab(i) }
            }
            val tvIcon = TextView(this).apply {
                text = icons[i]
                textSize = 18f
                setTextColor(if (selected) blueLight else textSub)
                gravity = Gravity.CENTER
            }
            val tvLabel = TextView(this).apply {
                text = titles[i]
                textSize = 11f
                setTextColor(if (selected) blueLight else textSub)
                gravity = Gravity.CENTER
            }
            item.addView(tvIcon)
            item.addView(tvLabel)
            bar.addView(item)
        }
    }

    private fun switchTab(index: Int) {
        if (!rootActive && index != 0) {
            Toast.makeText(this, "请先修补 Boot 并获取 SU 权限", Toast.LENGTH_SHORT).show()
            return
        }
        currentTab = index
        rebuildBottomBar()
        fab?.visibility = if (rootActive && index == 2) View.VISIBLE else View.GONE
        val box = contentBox ?: return
        box.removeAllViews()
        when (index) {
            0 -> renderHome(box)
            1 -> renderSuperUser(box)
            2 -> renderModules(box)
            3 -> renderSettings(box)
        }
    }

    private fun addTopTitle(parent: LinearLayout, title: String, rightButtons: List<Pair<String, (View) -> Unit>> = emptyList()) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(4), 0, dp(14))
        }
        val tv = TextView(this).apply {
            text = title
            textSize = 25f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(textMain)
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        row.addView(tv)
        for ((label, action) in rightButtons) {
            val btn = TextView(this).apply {
                text = label
                textSize = 18f
                setTextColor(textMain)
                gravity = Gravity.CENTER
                setPadding(dp(10), dp(6), dp(10), dp(6))
                setOnClickListener { v: View -> action(v) }
            }
            row.addView(btn)
        }
        parent.addView(row)
    }

    private fun makeSwitch(checked: Boolean, onChange: (Boolean) -> Unit): Switch {
        val states = arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf())
        val thumbColors = ColorStateList(states, intArrayOf(Color.WHITE, Color.parseColor("#D8DAE0")))
        val trackColors = ColorStateList(states, intArrayOf(accent, Color.parseColor("#3A3F47")))
        return Switch(this).apply {
            isChecked = checked
            thumbTintList = thumbColors
            trackTintList = trackColors
            setOnCheckedChangeListener { _, isChecked -> onChange(isChecked) }
        }
    }

    private fun showRebootMenu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        val items = arrayOf(
            "重启" to "reboot",
            "用户空间重启" to "killall zygote",
            "软重启" to "setprop ctl.restart zygote",
            "重启到 Recovery" to "reboot recovery",
            "重启到 Bootloader" to "reboot bootloader",
            "重启到 Download" to "reboot download",
            "重启到 EDL" to "reboot edl"
        )
        items.forEachIndexed { idx, pair ->
            popup.menu.add(0, idx, idx, pair.first)
        }
        popup.setOnMenuItemClickListener { item ->
            val cmd = items[item.itemId].second
            if (!isRootActive()) {
                Toast.makeText(this, "当前 Root 未激活，无法执行", Toast.LENGTH_SHORT).show()
            } else {
                Thread { runSu(cmd) }.start()
            }
            true
        }
        popup.show()
    }

    private fun renderHome(parent: LinearLayout) {
        val topRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(4), 0, dp(14))
        }
        val tvTitle = TextView(this).apply {
            text = "屿川 Nex"
            textSize = 25f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(textMain)
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        topRow.addView(tvTitle)
        val powerBtn = TextView(this).apply {
            text = "⏻"
            textSize = 22f
            setTextColor(textMain)
            setPadding(dp(12), dp(6), dp(4), dp(6))
            setOnClickListener { v: View ->
                if (rootActive) showRebootMenu(v) else Toast.makeText(this@NexMainActivity, "未修补 Boot，暂无重启控制", Toast.LENGTH_SHORT).show()
            }
        }
        topRow.addView(powerBtn)
        parent.addView(topRow)

        val active = rootActive || isRootActive()
        val verLabel = versionLabel()

        val statusCard = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(18), dp(18), dp(16), dp(18))
            background = rounded(if (active) greenBg else redBg, 18)
            setOnClickListener {
                if (!active) showBootPatchDialog()
            }
        }
        val leftCol = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        leftCol.addView(TextView(this).apply {
            text = if (active) "工作中" else "未安装"
            textSize = 20f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(if (active) greenAccent else redAccent)
        })
        leftCol.addView(TextView(this).apply {
            text = statusHint(active)
            textSize = 13f
            setTextColor(if (active) Color.parseColor("#B8D8C0") else Color.parseColor("#F4B8B5"))
            setPadding(0, dp(6), 0, 0)
        })
        statusCard.addView(leftCol)
        statusCard.addView(TextView(this).apply {
            text = if (active) "✓" else "!"
            textSize = 40f
            setTextColor(if (active) greenAccent else redAccent)
            alpha = 0.9f
        })
        parent.addView(statusCard)

        val infoCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, dp(12), 0, 0) }
        }
        addInfoRow(infoCard, "#", "管理器版本", verLabel)
        addInfoRow(infoCard, "▦", "内核版本", System.getProperty("os.version") ?: "-")
        addInfoRow(infoCard, "▯", "设备型号", "${Build.MODEL ?: "-"} (${Build.DEVICE ?: "-"})")
        addInfoRow(infoCard, "◎", "系统指纹", Build.FINGERPRINT ?: "-")
        parent.addView(infoCard)

        val secCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, dp(12), 0, 0) }
        }
        val selinux = try {
            File("/sys/fs/selinux/enforce").readText().trim() == "1"
        } catch (e: Exception) {
            false
        }
        val seccomp = try {
            val st = File("/proc/self/status").readText()
            val mm = Regex("Seccomp:\\s*(\\d+)").find(st)
            val v = mm?.groupValues?.getOrNull(1)
            when (v) {
                "0" -> "未启用"
                "1" -> "严格模式"
                "2" -> "过滤模式"
                else -> if (v != null) "模式 $v" else "未知"
            }
        } catch (e: Exception) {
            "未知"
        }
        addInfoRow(secCard, "✓", "SELinux 状态", if (selinux) "强制执行" else "宽容模式")
        addInfoRow(secCard, "≡", "Seccomp 状态", seccomp)
        parent.addView(secCard)

        val patchCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = rounded(cardBg2, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, dp(12), 0, 0) }
            setOnClickListener { showBootPatchDialog() }
        }
        patchCard.addView(TextView(this).apply {
            text = if (active) "重新修补 Boot 镜像" else "修补 Boot 镜像 / 安装 Root"
            textSize = 15f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        patchCard.addView(TextView(this).apply {
            text = "使用内置核心生成修补后的 Boot 镜像，刷入后解锁全部功能"
            textSize = 12f
            setTextColor(textSub)
            setPadding(0, dp(4), 0, 0)
        })
        parent.addView(patchCard)
    }

    private fun showBootPatchDialog() {
        AlertDialog.Builder(this)
            .setTitle("修补 Boot 镜像")
            .setMessage("1. 选择原机 boot.img / init_boot.img\n2. 自动备份原分区\n3. 使用内置核心生成并刷入修补镜像\n\n是否现在选择镜像？")
            .setPositiveButton("选择镜像") { _, _ -> pickBootImage() }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun addInfoRow(parent: LinearLayout, icon: String, title: String, value: String) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(10), 0, dp(10))
        }
        row.addView(TextView(this).apply {
            text = icon
            textSize = 16f
            setTextColor(textMain)
            width = dp(30)
        })
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        col.addView(TextView(this).apply {
            text = title
            textSize = 15f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        col.addView(TextView(this).apply {
            text = value
            textSize = 12.5f
            setTextColor(textSub)
            setPadding(0, dp(3), 0, 0)
        })
        row.addView(col)
        parent.addView(row)
    }

    private fun addSearchBar(parent: LinearLayout): EditText {
        val wrapper = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(14), dp(6), dp(14), dp(6))
            background = rounded(cardBg2, 24)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(12)) }
        }
        wrapper.addView(TextView(this).apply {
            text = "⌕"
            textSize = 16f
            setTextColor(textSub)
            setPadding(0, 0, dp(8), 0)
        })
        val et = EditText(this).apply {
            setHint("搜索")
            setHintTextColor(textSub)
            setTextColor(textMain)
            setTextSize(14f)
            setSingleLine(true)
            setInputType(InputType.TYPE_CLASS_TEXT)
            setBackgroundColor(Color.TRANSPARENT)
            setPadding(0, dp(4), 0, dp(4))
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            setText(currentSearch)
            addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
                override fun afterTextChanged(s: android.text.Editable?) {
                    currentSearch = s?.toString() ?: ""
                    if (currentTab == 1) refreshSuperUserListOnly()
                    if (currentTab == 2) refreshModuleListOnly()
                }
            })
        }
        wrapper.addView(et)
        parent.addView(wrapper)
        return et
    }

    // ================= 超级用户 =================

    private fun showSuSortMenu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        val menu = popup.menu
        menu.setGroupCheckable(0, true, true)
        val labels = arrayOf("应用名", "包名", "安装时间", "更新时间")
        labels.forEachIndexed { idx, s ->
            val item = menu.add(0, idx, idx, s)
            item.isCheckable = true
            item.isChecked = (suSortMode == idx)
        }
        menu.add(1, 4, 4, "倒序")
        popup.setOnMenuItemClickListener { item ->
            when (item.itemId) {
                in 0..3 -> suSortMode = item.itemId
                4 -> suSortReverse = !suSortReverse
            }
            refreshSuperUserListOnly()
            true
        }
        popup.show()
    }

    private fun showSuMoreMenu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        popup.menu.add(0, 0, 0, if (showSystemApps) "隐藏系统应用" else "显示系统应用")
        popup.setOnMenuItemClickListener {
            showSystemApps = !showSystemApps
            suLoaded = false
            refreshSuperUserListOnly()
            true
        }
        popup.show()
    }

    private fun renderSuperUser(parent: LinearLayout) {
        addTopTitle(
            parent, "超级用户",
            listOf(
                "↓≡" to { anchor: View -> showSuSortMenu(anchor) },
                "⋮" to { anchor: View -> showSuMoreMenu(anchor) }
            )
        )
        addSearchBar(parent)
        if (!magiskReady()) {
            parent.addView(TextView(this).apply {
                text = "底层未接管：未检测到 magiskd / su。\n请先刷入本管理器修补的原厂 boot 镜像并重启。"
                textSize = 14f
                setTextColor(redAccent)
                gravity = Gravity.CENTER
                setPadding(0, dp(60), 0, dp(30))
            })
            return
        }

        if (!suLoaded) {
            parent.addView(TextView(this).apply {
                text = "正在读取超级用户列表..."
                textSize = 13f
                setTextColor(textSub)
                gravity = Gravity.CENTER
                setPadding(0, dp(40), 0, dp(40))
            })
            Thread {
                loadSuperUserData()
                runOnUiThread {
                    if (currentTab == 1) refreshSuperUserListOnly()
                }
            }.start()
        } else {
            buildSuperUserItems(parent)
        }
    }

    private fun refreshSuperUserListOnly() {
        val box = contentBox ?: return
        box.removeAllViews()
        renderSuperUser(box)
    }

    private fun buildSuperUserItems(parent: LinearLayout) {
        val q = currentSearch.trim().lowercase()
        var list = cachedSu.filter {
            q.isEmpty() || it.label.lowercase().contains(q) || it.pkg.lowercase().contains(q)
        }
        list = when (suSortMode) {
            1 -> list.sortedBy { it.pkg.lowercase() }
            2 -> list.sortedBy { it.installTime }
            3 -> list.sortedBy { it.updateTime }
            else -> list.sortedBy { it.label.lowercase() }
        }
        if (suSortReverse) list = list.reversed()

        if (list.isEmpty()) {
            parent.addView(TextView(this).apply {
                text = "#"
                textSize = 64f
                setTextColor(Color.parseColor("#6B7078"))
                gravity = Gravity.CENTER
                setPadding(0, dp(70), 0, dp(8))
            })
            parent.addView(TextView(this).apply {
                text = "尚无应用请求超级用户权限"
                textSize = 14f
                setTextColor(textSub)
                gravity = Gravity.CENTER
                setPadding(0, dp(6), 0, dp(30))
            })
            return
        }

        for (item in list) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(14), dp(12), dp(12), dp(12))
                background = rounded(cardBg, 16)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply { setMargins(0, 0, 0, dp(10)) }
            }
            val iv = ImageView(this).apply {
                layoutParams = LinearLayout.LayoutParams(dp(42), dp(42)).apply {
                    setMargins(0, 0, dp(12), 0)
                }
                try {
                    val ai = packageManager.getApplicationInfo(item.pkg, 0)
                    setImageDrawable(packageManager.getApplicationIcon(ai))
                } catch (e: Exception) {
                    setImageDrawable(rounded(Color.parseColor("#30343B"), 10))
                }
            }
            card.addView(iv)

            val col = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            }
            col.addView(TextView(this).apply {
                text = item.label
                textSize = 15f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(textMain)
            })
            col.addView(TextView(this).apply {
                text = if (item.extraCount > 0) "包含 ${item.extraCount} 个应用" else item.pkg
                textSize = 12f
                setTextColor(textSub)
                setPadding(0, dp(3), 0, 0)
            })
            card.addView(col)

            val root = item.policy == 2
            val badge = TextView(this).apply {
                text = if (root) "ROOT" else "UMOUNT"
                textSize = 11f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(if (root) blueLight else textSub)
                setPadding(dp(8), dp(4), dp(8), dp(4))
                background = rounded(if (root) bluePillBg else grayPillBg, 8)
            }
            card.addView(badge)

            val arrow = TextView(this).apply {
                text = "›"
                textSize = 20f
                setTextColor(textSub)
                setPadding(dp(8), 0, dp(2), 0)
            }
            card.addView(arrow)

            card.setOnClickListener { showSuPolicyDialog(item) }
            parent.addView(card)
        }
    }

    private fun showSuPolicyDialog(item: SuInfo) {
        val options = arrayOf("ROOT（允许）", "UMOUNT（卸载模块）", "拒绝")
        AlertDialog.Builder(this)
            .setTitle("${item.label}\n${item.pkg}")
            .setItems(options) { _, which ->
                val policy = when (which) {
                    0 -> 2
                    1 -> 1
                    else -> 0
                }
                applySuPolicy(item.uid, policy)
            }
            .show()
    }

    private fun applySuPolicy(uid: Int, policy: Int) {
        Thread {
            val result = if (magiskReady()) {
                runSu("magisk --sqlite \"DELETE FROM policies WHERE uid=$uid\" 2>&1")
                runSu("magisk --sqlite \"INSERT INTO policies (uid, policy) VALUES ($uid, $policy)\" 2>&1")
                val check = runSu("magisk --sqlite \"SELECT uid,policy FROM policies WHERE uid=$uid\" 2>/dev/null").trim()
                if (check.contains("$uid|$policy")) {
                    "策略已生效：uid=$uid → " + when (policy) { 2 -> "ROOT"; 1 -> "UMOUNT"; else -> "拒绝" }
                } else {
                    "写入失败：回读未匹配（$check）"
                }
            } else {
                "写入失败：底层未接管"
            }
            suLoaded = false
            runOnUiThread {
                Toast.makeText(this, result, Toast.LENGTH_LONG).show()
                refreshSuperUserListOnly()
            }
        }.start()
    }

    private fun showModuleSortMenu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        val menu = popup.menu
        menu.setGroupCheckable(0, true, true)
        val i0 = menu.add(0, 0, 0, "可执行优先")
        i0.isCheckable = true
        i0.isChecked = moduleSortMode == 0
        val i1 = menu.add(0, 1, 1, "已启用优先")
        i1.isCheckable = true
        i1.isChecked = moduleSortMode == 1
        popup.setOnMenuItemClickListener { item ->
            moduleSortMode = item.itemId
            refreshModuleListOnly()
            true
        }
        popup.show()
    }

    private fun renderModules(parent: LinearLayout) {
        addTopTitle(
            parent, "模块",
            listOf(
                "⇩" to { _: View -> pickModuleZip() },
                "↓≡" to { anchor: View -> showModuleSortMenu(anchor) }
            )
        )
        addSearchBar(parent)
        if (!magiskReady()) {
            parent.addView(TextView(this).apply {
                text = "底层未接管：未检测到 magiskd / su。\n请先刷入本管理器修补的原厂 boot 镜像并重启。"
                textSize = 14f
                setTextColor(redAccent)
                gravity = Gravity.CENTER
                setPadding(0, dp(60), 0, dp(30))
            })
            return
        }

        if (modulesLoading) {
            parent.addView(TextView(this).apply {
                text = "正在读取模块列表..."
                textSize = 13f
                setTextColor(textSub)
                gravity = Gravity.CENTER
                setPadding(0, dp(50), 0, dp(40))
            })
            return
        }

        if (cachedModules.isEmpty() && !modulesLoading) {
            modulesLoading = true
            parent.addView(TextView(this).apply {
                text = "正在读取模块列表..."
                textSize = 13f
                setTextColor(textSub)
                gravity = Gravity.CENTER
                setPadding(0, dp(50), 0, dp(40))
            })
            Thread {
                val data = loadModulesData()
                runOnUiThread {
                    cachedModules = data
                    modulesLoading = false
                    if (currentTab == 2) refreshModuleListOnly()
                }
            }.start()
        } else {
            buildModuleItems(parent)
        }
    }

    private fun refreshModuleListOnly() {
        val box = contentBox ?: return
        box.removeAllViews()
        renderModules(box)
    }

    private fun buildModuleItems(parent: LinearLayout) {
        val q = currentSearch.trim().lowercase()
        var list = cachedModules.filter {
            q.isEmpty() || it.name.lowercase().contains(q) || it.id.lowercase().contains(q)
        }
        list = if (moduleSortMode == 0) {
            list.sortedWith(compareByDescending<ModInfo> { it.hasAction }.thenByDescending { it.enabled })
        } else {
            list.sortedWith(compareByDescending<ModInfo> { it.enabled }.thenByDescending { it.hasAction })
        }

        if (list.isEmpty()) {
            parent.addView(TextView(this).apply {
                text = "◈"
                textSize = 54f
                setTextColor(Color.parseColor("#6B7078"))
                gravity = Gravity.CENTER
                setPadding(0, dp(70), 0, dp(8))
            })
            parent.addView(TextView(this).apply {
                text = "未安装任何模块"
                textSize = 14f
                setTextColor(textSub)
                gravity = Gravity.CENTER
                setPadding(0, dp(6), 0, dp(30))
            })
            return
        }

        for (mod in list) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dp(15), dp(14), dp(15), dp(12))
                background = rounded(cardBg, 16)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply { setMargins(0, 0, 0, dp(12)) }
            }
            val topRow = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.TOP
            }
            val textCol = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            }
            textCol.addView(TextView(this).apply {
                text = mod.name
                textSize = 16f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(textMain)
            })
            if (mod.version.isNotEmpty()) {
                textCol.addView(TextView(this).apply {
                    text = "版本: ${mod.version}"
                    textSize = 12f
                    setTextColor(textSub)
                    setPadding(0, dp(3), 0, 0)
                })
            }
            if (mod.author.isNotEmpty()) {
                textCol.addView(TextView(this).apply {
                    text = "作者: ${mod.author}"
                    textSize = 12f
                    setTextColor(textSub)
                    setPadding(0, dp(2), 0, 0)
                })
            }
            if (mod.desc.isNotEmpty()) {
                textCol.addView(TextView(this).apply {
                    text = mod.desc
                    textSize = 12.5f
                    setTextColor(textDesc)
                    setPadding(0, dp(5), 0, 0)
                })
            }
            topRow.addView(textCol)

            val sw = makeSwitch(mod.enabled) { checked -> toggleModule(mod.id, checked) }
            topRow.addView(sw)
            card.addView(topRow)

            card.addView(View(this).apply {
                setBackgroundColor(dividerColor)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    dp(1)
                ).apply { setMargins(0, dp(10), 0, dp(10)) }
            })

            val btnRow = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
            }
            if (mod.hasAction) {
                btnRow.addView(makePillBtn("▶ 执行") { runModuleAction(mod.id) })
            }
            if (mod.hasWebUi) {
                btnRow.addView(makePillBtn("< >") { openWebUi(mod.id) })
            }
            val spacer = View(this).apply {
                layoutParams = LinearLayout.LayoutParams(0, 1, 1f)
            }
            btnRow.addView(spacer)
            btnRow.addView(makePillBtn("卸载") { confirmRemoveModule(mod.id) })
            card.addView(btnRow)
            parent.addView(card)
        }
    }

    private fun makePillBtn(label: String, onClick: () -> Unit): TextView {
        return TextView(this).apply {
            text = label
            textSize = 12.5f
            setTextColor(textMain)
            setPadding(dp(12), dp(7), dp(12), dp(7))
            background = rounded(Color.parseColor("#2A2E35"), 16)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, dp(8), 0) }
            setOnClickListener { onClick() }
        }
    }

    // ================= 设置 =================

    private fun showChoiceDialog(title: String, options: Array<String>, current: String, onPick: (String) -> Unit) {
        AlertDialog.Builder(this)
            .setTitle(title)
            .setItems(options) { _, which ->
                onPick(options[which])
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun renderSettings(parent: LinearLayout) {
        addTopTitle(parent, "设置")

        val group0 = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(8))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(14)) }
        }
        addSwitchRow(group0, "⇩", "检查模块更新", "启动时检查模块提供的更新源", checkModuleUpdates) {
            checkModuleUpdates = it
            saveBool("checkModuleUpdates", it)
            Thread {
                val srcs = if (it) countUpdateSources() else 0
                val data = loadModulesData()
                runOnUiThread {
                    cachedModules = data
                    Toast.makeText(this, if (it) "已开启，检测到 $srcs 个模块提供更新源" else "已关闭模块更新检查", Toast.LENGTH_SHORT).show()
                    if (currentTab == 2) refreshModuleListOnly()
                }
            }.start()
        }
        parent.addView(group0)

        val group1 = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(8))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(14)) }
        }
        addClickRow(group1, "▤", "界面风格", "当前：$uiStyle", uiStyle) {
            showChoiceDialog("界面风格", arrayOf("Material", "KernelSU 风格", "极简"), uiStyle) { picked ->
                uiStyle = picked
                saveStr("uiStyle", picked)
                loadSettings()
                recreate()
            }
        }
        addClickRow(group1, "◐", "主题设置", "当前强调色：$accentColor", "›") {
            showChoiceDialog("主题设置", arrayOf("蓝色", "绿色", "紫色", "红色"), accentColor) { picked ->
                accentColor = picked
                saveStr("accentColor", picked)
                loadSettings()
                recreate()
            }
        }
        addClickRow(group1, "▯", "App Profile 模板", "当前：$appProfile", "›") {
            showChoiceDialog("App Profile 模板", arrayOf("默认模板", "隐藏 Root 模板", "游戏兼容模板", "自定义模板"), appProfile) { picked ->
                appProfile = picked
                saveStr("appProfile", picked)
                defaultUnmount = picked != "隐藏 Root 模板"
                saveBool("defaultUnmount", defaultUnmount)
                suLoaded = false
                Toast.makeText(this, "已应用 $picked，新应用默认策略=${if (defaultUnmount) "UMOUNT" else "拒绝"}", Toast.LENGTH_SHORT).show()
                switchTab(3)
            }
        }
        parent.addView(group1)

        val group2 = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(8))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(14)) }
        }
        addValueRow(group2, "✓", "SU 状态", "点击查看当前 su 路径与 Magisk 核心版本", "检测") {
            Thread {
                val p = runSu("command -v su || ls /system/bin/su 2>/dev/null").trim()
                val v = runSu("magisk -V 2>/dev/null").trim()
                val info = if (magiskReady()) {
                    "su 路径：${p.ifEmpty { "未找到" }}\nmagisk 核心版本：${v.ifEmpty { "未知" }}"
                } else {
                    "底层未接管：未检测到 magiskd / su"
                }
                runOnUiThread {
                    AlertDialog.Builder(this@NexMainActivity)
                        .setTitle("SU 状态")
                        .setMessage(info)
                        .setPositiveButton("确定", null)
                        .show()
                }
            }.start()
        }
        addSwitchRow(group2, "ADB", "ADB Root", "以 Root 权限运行 adbd 守护进程", adbRoot) {
            adbRoot = it
            saveBool("adbRoot", it)
            Thread {
                val r = runSu("setprop service.adb.root ${if (it) 1 else 0} 2>/dev/null; getprop service.adb.root").trim()
                runOnUiThread {
                    Toast.makeText(this, if (r.isNotEmpty()) "service.adb.root=$r" else "设置失败（需 Root 权限）", Toast.LENGTH_SHORT).show()
                }
            }.start()
        }
        addSwitchRow(group2, "↻", "使用软重启代替重启", "安装、更新或开关模块时以软重启代替完整重启", softReboot) {
            softReboot = it
            saveBool("softReboot", it)
            Toast.makeText(this, if (it) "已启用：模块操作后将软重启" else "已关闭：模块操作需完整重启", Toast.LENGTH_SHORT).show()
        }
        parent.addView(group2)

        val group3 = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(8))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(14)) }
        }
        addSwitchRow(group3, "≡", "默认卸载模块", "未授权应用默认采用 UMOUNT 策略", defaultUnmount) {
            defaultUnmount = it
            saveBool("defaultUnmount", it)
            suLoaded = false
            Toast.makeText(this, if (it) "已设为 UMOUNT（影响新应用默认策略）" else "已设为拒绝（影响新应用默认策略）", Toast.LENGTH_SHORT).show()
            if (currentTab == 1) refreshSuperUserListOnly()
        }
        addSwitchRow(group3, "< >", "WebView 调试", "可用于调试 WebUI，请仅在需要时启用", webViewDebug) {
            webViewDebug = it
            saveBool("webViewDebug", it)
            WebView.setWebContentsDebuggingEnabled(it)
            Toast.makeText(this, if (it) "WebView 调试已启用" else "WebView 调试已关闭", Toast.LENGTH_SHORT).show()
        }
        parent.addView(group3)
    }

    private fun addSwitchRow(
        parent: LinearLayout,
        icon: String,
        title: String,
        sub: String,
        checked: Boolean,
        onChange: (Boolean) -> Unit
    ) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(10), 0, dp(10))
        }
        row.addView(TextView(this).apply {
            text = icon
            textSize = 16f
            setTextColor(textMain)
            width = dp(34)
        })
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        col.addView(TextView(this).apply {
            text = title
            textSize = 15f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        if (sub.isNotEmpty()) {
            col.addView(TextView(this).apply {
                text = sub
                textSize = 12f
                setTextColor(textSub)
                setPadding(0, dp(2), 0, 0)
            })
        }
        row.addView(col)
        row.addView(makeSwitch(checked, onChange))
        parent.addView(row)
    }

    private fun addClickRow(
        parent: LinearLayout,
        icon: String,
        title: String,
        sub: String,
        rightText: String,
        onClick: () -> Unit = {}
    ) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(11), 0, dp(11))
            setOnClickListener { onClick() }
        }
        row.addView(TextView(this).apply {
            text = icon
            textSize = 16f
            setTextColor(textMain)
            width = dp(34)
        })
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        col.addView(TextView(this).apply {
            text = title
            textSize = 15f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        if (sub.isNotEmpty()) {
            col.addView(TextView(this).apply {
                text = sub
                textSize = 12f
                setTextColor(textSub)
                setPadding(0, dp(2), 0, 0)
            })
        }
        row.addView(col)
        if (rightText.isNotEmpty()) {
            row.addView(TextView(this).apply {
                text = rightText
                textSize = 13f
                setTextColor(textSub)
            })
        }
        parent.addView(row)
    }

    private fun addValueRow(
        parent: LinearLayout,
        icon: String,
        title: String,
        sub: String,
        value: String,
        onClick: () -> Unit = {}
    ) {
        addClickRow(parent, icon, title, sub, value, onClick)
    }

    // ================= 核心读写 =================

    private fun runSu(cmd: String): String {
        return try {
            val proc = ProcessBuilder("su", "-c", cmd)
                .redirectErrorStream(true)
                .start()
            val out = proc.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            proc.waitFor()
            out
        } catch (e: Exception) {
            ""
        }
    }

    private fun magiskReady(): Boolean {
        if (!isRootActive()) return false
        return runSu("magisk -V 2>/dev/null").trim().isNotEmpty()
    }





    private fun countUpdateSources(): Int {
        var n = 0
        val out = runSu("ls -1 /data/adb/modules 2>/dev/null")
        for (id in out.lines().map { it.trim() }.filter { it.isNotEmpty() }) {
            val u = runSu("cat /data/adb/modules/$id/updateJson 2>/dev/null").trim()
            if (u.startsWith("http")) n++
        }
        return n
    }

    private fun runProc(workDir: File, vararg cmd: String): String {
        return try {
            val pb = ProcessBuilder(*cmd)
            pb.directory(workDir)
            pb.environment()["LD_LIBRARY_PATH"] = applicationInfo.nativeLibraryDir
            pb.redirectErrorStream(true)
            val proc = pb.start()
            val out = proc.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            proc.waitFor()
            out
        } catch (e: Exception) {
            e.message ?: ""
        }
    }

    private fun runProcStreaming(workDir: File, vararg cmd: String, onLine: (String) -> Unit): String {
        return try {
            val pb = ProcessBuilder(*cmd)
            pb.directory(workDir)
            pb.environment()["LD_LIBRARY_PATH"] = applicationInfo.nativeLibraryDir
            pb.redirectErrorStream(true)
            val proc = pb.start()
            val sb = StringBuilder()
            proc.inputStream.bufferedReader(Charsets.UTF_8).useLines { lines ->
                for (line in lines) {
                    sb.append(line).append('\n')
                    try { onLine(line) } catch (e: Exception) {}
                }
            }
            proc.waitFor()
            sb.toString()
        } catch (e: Exception) {
            e.message ?: ""
        }
    }

    private fun bootPatchStage(line: String): String? {
        return when {
            line.contains("Unpacking boot image") -> "① 解包原厂 boot 镜像"
            line.contains("Checking ramdisk status") -> "② 检测 ramdisk 状态"
            line.contains("Patching ramdisk") -> "③ 注入 magiskinit 与 magisk.xz"
            line.contains("Repacking boot image") -> "④ 重打包 new-boot.img"
            line.contains("__NEX_CP_BEGIN__") -> "⑤ 校验 ramdisk 注入是否生效"
            line.contains("__NEX_SELF_BEGIN__") -> "⑦ 对导出镜像自校验（刷前定死）"
            line.startsWith("- ") || line.startsWith("! ") -> "日志：$line"
            else -> null
        }
    }

    private fun magiskdBinPresent(): Boolean {
        return try {
            File("/system/bin/su").exists() || File("/system/xbin/su").exists() ||
                File("/system/bin/magisk").exists() || File("/data/adb/magisk/magisk").exists()
        } catch (e: Exception) { false }
    }

    private fun statusHint(active: Boolean): String {
        if (active) return "版本：${versionLabel()}"
        return if (magiskdBinPresent())
            "magiskd 已启动 · 等待 SU 授权（重装本 App 触发弹窗并点允许）"
        else
            "magiskd 未启动 · 请刷入本 App 修补的 boot 镜像"
    }

    private fun isRootActive(): Boolean {
        val out = runSu("id")
        return out.contains("uid=0")
    }

    private fun loadSuperUserData() {
        val list = ArrayList<SuInfo>()
        val uidPolicy = HashMap<Int, Int>()
        val out = runSu("magisk --sqlite 'SELECT uid, policy FROM policies' 2>/dev/null")
        for (line in out.lines()) {
            val parts = line.split("|")
            if (parts.size >= 2) {
                val uid = parts[0].trim().toIntOrNull() ?: continue
                val policy = parts[1].trim().toIntOrNull() ?: continue
                uidPolicy[uid] = policy
            }
        }
        val apps = try {
            packageManager.getInstalledApplications(0)
        } catch (e: Exception) {
            emptyList<android.content.pm.ApplicationInfo>()
        }
        val byUid = LinkedHashMap<Int, ArrayList<android.content.pm.ApplicationInfo>>()
        for (ai in apps) {
            if (!showSystemApps && (ai.flags and android.content.pm.ApplicationInfo.FLAG_SYSTEM) != 0) continue
            val arr = byUid[ai.uid] ?: ArrayList<android.content.pm.ApplicationInfo>().also { byUid[ai.uid] = it }
            arr.add(ai)
        }
        for ((uid, arr) in byUid) {
            val first = arr[0]
            val label = try {
                packageManager.getApplicationLabel(first).toString()
            } catch (e: Exception) {
                first.packageName
            }
            val policy = uidPolicy[uid] ?: if (defaultUnmount) 1 else 0
            val inst = try {
                packageManager.getPackageInfo(first.packageName, 0).firstInstallTime
            } catch (e: Exception) {
                0L
            }
            val upd = try {
                packageManager.getPackageInfo(first.packageName, 0).lastUpdateTime
            } catch (e: Exception) {
                0L
            }
            list.add(SuInfo(uid, label, first.packageName, policy, inst, upd, arr.size))
        }
        for ((uid, policy) in uidPolicy) {
            if (!byUid.containsKey(uid)) {
                list.add(SuInfo(uid, "UID $uid", "uid:$uid", policy, 0L, 0L, 0))
            }
        }
        cachedSu = list
        suLoaded = true
    }

    private fun findModuleBaseDirs(): List<String> {
        val dirs = ArrayList<String>()
        if (runSu("test -d /data/adb/modules && echo YES").trim() == "YES") {
            dirs.add("/data/adb/modules")
        }
        return dirs
    }

    private fun loadModulesData(): List<ModInfo> {
        val list = ArrayList<ModInfo>()
        val seen = HashSet<String>()
        for (base in findModuleBaseDirs()) {
            val out = runSu("ls -1 $base 2>/dev/null")
            val ids = out.lines().map { it.trim() }.filter { it.isNotEmpty() }
            for (id in ids) {
                if (!seen.add(id)) continue
                val dir = "$base/$id"
                val propOut = runSu("cat $dir/module.prop 2>/dev/null")
                var name = id
                var version = ""
                var author = ""
                var desc = ""
                for (l in propOut.lines()) {
                    when {
                        l.startsWith("name=") -> name = l.removePrefix("name=").trim()
                        l.startsWith("version=") -> version = l.removePrefix("version=").trim()
                        l.startsWith("author=") -> author = l.removePrefix("author=").trim()
                        l.startsWith("description=") -> desc = l.removePrefix("description=").trim()
                    }
                }
                val disabled = runSu("test -f $dir/disable && echo YES || echo NO").trim() == "YES"
                val hasWebUi = runSu("test -f $dir/webroot/index.html && echo YES || echo NO").trim() == "YES"
                val hasAction = runSu("test -f $dir/action.sh && echo YES || echo NO").trim() == "YES"
                list.add(ModInfo(id, name, version, author, desc, !disabled, hasWebUi, hasAction))
            }
        }
        return list
    }

    private fun moduleDir(id: String): String = "/data/adb/modules/$id"

    private fun toggleModule(id: String, enable: Boolean) {
        Thread {
            val dir = moduleDir(id)
            if (isRootActive()) {
                if (enable) runSu("rm -f $dir/disable") else runSu("touch $dir/disable")
            }
            runOnUiThread {
                if (softReboot) {
                    Thread { runSu("setprop ctl.restart zygote") }.start()
                    Toast.makeText(this, "已${if (enable) "启用" else "禁用"}模块，正在软重启", Toast.LENGTH_SHORT).show()
                } else {
                    Toast.makeText(this, "已${if (enable) "启用" else "禁用"}模块，重启后生效", Toast.LENGTH_SHORT).show()
                }
                cachedModules = cachedModules.map {
                    if (it.id == id) it.copy(enabled = enable) else it
                }
                refreshModuleListOnly()
            }
        }.start()
    }

    private fun runModuleAction(id: String) {
        Thread {
            val dir = moduleDir(id)
            val out = runSu("sh $dir/action.sh 2>&1")
            runOnUiThread {
                AlertDialog.Builder(this)
                    .setTitle("模块执行结果")
                    .setMessage(out.ifEmpty { "已执行（无输出）" }.take(800))
                    .setPositiveButton("确定", null)
                    .show()
            }
        }.start()
    }

    private fun confirmRemoveModule(id: String) {
        AlertDialog.Builder(this)
            .setTitle("卸载模块")
            .setMessage("确定要卸载模块 $id 吗？重启后生效。")
            .setPositiveButton("卸载") { _, _ -> removeModule(id) }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun removeModule(id: String) {
        Thread {
            val dir = moduleDir(id)
            if (isRootActive()) {
                runSu("touch $dir/disable; touch $dir/remove")
            }
            runOnUiThread {
                if (softReboot) {
                    Thread { runSu("setprop ctl.restart zygote") }.start()
                    Toast.makeText(this, "已标记卸载，正在软重启", Toast.LENGTH_SHORT).show()
                } else {
                    Toast.makeText(this, "已标记卸载，重启后生效", Toast.LENGTH_SHORT).show()
                }
                cachedModules = cachedModules.filter { it.id != id }
                refreshModuleListOnly()
            }
        }.start()
    }

    private fun openWebUi(moduleId: String) {
        val dir = moduleDir(moduleId)
        if (runSu("test -f $dir/webroot/index.html && echo YES").trim() != "YES") {
            Toast.makeText(this, "该模块没有 webroot/index.html", Toast.LENGTH_SHORT).show()
            return
        }
        val intent = Intent(this, WebUiActivity::class.java).putExtra("module_id", moduleId)
        startActivity(intent)
    }

    private fun pickModuleZip() {
        try {
            val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                type = "application/zip"
                addCategory(Intent.CATEGORY_OPENABLE)
            }
            startActivityForResult(Intent.createChooser(intent, "选择模块 zip"), 1001)
        } catch (e: Exception) {
            Toast.makeText(this, "无法打开文件选择器", Toast.LENGTH_SHORT).show()
        }
    }

    private fun pickBootImage() {
        try {
            val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                type = "*/*"
                addCategory(Intent.CATEGORY_OPENABLE)
            }
            startActivityForResult(Intent.createChooser(intent, "选择 boot.img / init_boot.img"), 2001)
        } catch (e: Exception) {
            Toast.makeText(this, "无法打开文件选择器", Toast.LENGTH_SHORT).show()
        }
    }

    private fun copyIfExists(src: File, dst: File): Boolean {
        if (!src.exists() || src.length() == 0L) return false
        src.copyTo(dst, overwrite = true)
        dst.setExecutable(true, false)
        return true
    }

    private fun installModuleZip(zipFile: File): String {
        if (!magiskReady()) {
            return "底层未接管：未检测到 magiskd / su，无法安装模块。请先刷入本管理器修补的原厂 boot 镜像并重启。"
        }
        val magiskOut = runSu("magisk --install-module '${zipFile.absolutePath}' 2>&1")
        if (magiskOut.contains("Done")) return magiskOut
        return try {
            val zf = ZipFile(zipFile)
            var modId = ""
            val prop = zf.getEntry("module.prop")
            if (prop != null) {
                val text = zf.getInputStream(prop).bufferedReader().use { it.readText() }
                for (line in text.lines()) {
                    if (line.startsWith("id=")) {
                        modId = line.removePrefix("id=").trim()
                        break
                    }
                }
            }
            zf.close()
            if (modId.isEmpty()) return "安装失败：zip 内缺少 module.prop 的 id 字段；magisk 输出：$magiskOut"
            val target = "/data/adb/modules_update/$modId"
            runSu("rm -rf '$target' && mkdir -p '$target' 2>&1")
            val outDir = File(cacheDir, "mod_extract_$modId")
            outDir.deleteRecursively()
            outDir.mkdirs()
            val zf2 = ZipFile(zipFile)
            val entries = zf2.entries()
            while (entries.hasMoreElements()) {
                val e = entries.nextElement()
                if (e.isDirectory) continue
                val f = File(outDir, e.name)
                f.parentFile?.mkdirs()
                zf2.getInputStream(e).use { input ->
                    FileOutputStream(f).use { output -> input.copyTo(output) }
                }
            }
            zf2.close()
            val cpOut = runSu("cp -rf '${outDir.absolutePath}/.' '$target/' && chmod -R 755 '$target' 2>&1")
            val verify = runSu("test -d '$target' && test -f '$target/module.prop' && echo OK").trim()
            if (verify != "OK") return "安装失败：无法写入 $target\nmagisk 输出：$magiskOut\n$cpOut"
            "已解压模块到 $target，重启生效"
        } catch (e: Exception) {
            "安装失败：${e.message}\nmagisk 输出：$magiskOut"
        }
    }

    private fun exportPatchedBoot(src: File, name: String): String {
        return if (Build.VERSION.SDK_INT >= 29) {
            try {
                val values = android.content.ContentValues().apply {
                    put(android.provider.MediaStore.Downloads.DISPLAY_NAME, name)
                    put(android.provider.MediaStore.Downloads.MIME_TYPE, "application/octet-stream")
                    put(android.provider.MediaStore.Downloads.RELATIVE_PATH, android.os.Environment.DIRECTORY_DOWNLOADS)
                }
                val target = contentResolver.insert(
                    android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, values
                ) ?: return ""
                contentResolver.openOutputStream(target)?.use { out ->
                    src.inputStream().use { inp -> inp.copyTo(out) }
                } ?: return ""
                "/sdcard/Download/$name"
            } catch (e: Exception) {
                ""
            }
        } else {
            try {
                val dir = android.os.Environment.getExternalStoragePublicDirectory(
                    android.os.Environment.DIRECTORY_DOWNLOADS
                )
                dir.mkdirs()
                val dst = File(dir, name)
                src.copyTo(dst, overwrite = true)
                dst.absolutePath
            } catch (e: Exception) {
                ""
            }
        }
    }

    private fun selfVerifyImage(img: File): String {
        val nativeDir = File(applicationInfo.nativeLibraryDir)
        val vd = File(cacheDir, "boot_verify_work")
        vd.deleteRecursively(); vd.mkdirs()
        val mb = File(nativeDir, "libmagiskboot.so")
        if (!mb.exists() || mb.length() <= 0L) return "自校验不可用：缺 libmagiskboot.so"
        val probe = "echo '__NEX_SELF_BEGIN__'; ./magiskboot unpack boot.img >/dev/null 2>&1; " +
            "./magiskboot cpio ramdisk.cpio test 2>&1; rc=\$?; echo '__NEX_SELF_RC__'\$rc; " +
            "echo '__NEX_CFG_BEGIN__'; ./magiskboot cpio ramdisk.cpio 'extract .backup/.magisk config.orig' restore >/dev/null 2>&1; " +
            "cat config.orig 2>/dev/null; echo '__NEX_CFG_END__'"
        val link = File(vd, "magiskboot")
        val linked = try {
            android.system.Os.symlink(mb.absolutePath, link.absolutePath); true
        } catch (e: Exception) { false }
        if (!linked) { mb.copyTo(link, overwrite = true); link.setExecutable(true, false) }
        img.copyTo(File(vd, "boot.img"), overwrite = true)
        val out = runProc(vd, "sh", "-c", probe)
        val rc = parseSelfRc(out)
        val cfg = extractCfg(out)
        val missing = ArrayList<String>()
        for (k in arrayOf("KEEPVERITY", "KEEPFORCEENCRYPT", "SHA1")) {
            if (!cfg.contains(k + "=")) missing.add(k)
        }
        val cfgNote = when {
            cfg.isBlank() -> "config 未读出（仅提示，不阻断；cpio test=1 已是官方注入判定）"
            missing.isEmpty() -> "config 完整"
            else -> "config 缺 " + missing.joinToString(", ") + "（仅提示，不阻断）"
        }
        val head = when (rc) {
            1 -> "镜像自校验：通过（cpio test=1，官方判定已注入 magiskinit / magisk.xz；" + cfgNote + "）"
            0 -> "镜像自校验：失败（cpio test=0，ramdisk 仍是原厂，刷了也不会起 magiskd）"
            2 -> "镜像自校验：失败（cpio test=2，被不支持的程序改过）"
            else -> "镜像自校验：无法判定（rc=$rc，magiskboot unpack 没跑起来）"
        }
        return head + "\n\ncpio test rc=$rc\n\n.backup/.magisk config：\n" +
            (cfg.ifBlank { "（读不到 config）" }) + "\n\n" + out.takeLast(500)
    }

    private fun parseSelfRc(log: String): Int {
        val i = log.lastIndexOf("__NEX_SELF_RC__")
        if (i < 0) return -1
        val tail = log.substring(i + "__NEX_SELF_RC__".length).trim()
        val n = StringBuilder()
        for (c in tail) { if (c in '0'..'9' || c == '-') n.append(c) else break }
        return try { n.toString().toInt() } catch (e: Exception) { -1 }
    }

    private fun extractCfg(log: String): String {
        val a = log.indexOf("__NEX_CFG_BEGIN__")
        val b = log.lastIndexOf("__NEX_CFG_END__")
        if (a < 0 || b <= a) return ""
        return log.substring(a + "__NEX_CFG_BEGIN__".length, b).trim()
    }

    private fun patchBootImage(input: File, output: File, onProgress: (String) -> Unit = {}): String {
        val nativeDir = File(applicationInfo.nativeLibraryDir)
        val work = File(cacheDir, "boot_patch_work")
        work.deleteRecursively()
        work.mkdirs()

        val bootCopy = File(work, "boot.img")
        input.copyTo(bootCopy, overwrite = true)

        // 官方脚本：编译期 Base64 内嵌写进 APK，运行时落盘，不赌 assets
        if (!writeEmbeddedScript(OFFICIAL_BOOT_PATCH_B64, File(work, "boot_patch.sh")) ||
            !writeEmbeddedScript(OFFICIAL_UTIL_FUNCTIONS_B64, File(work, "util_functions.sh"))) {
            return "无法写出官方修补脚本"
        }

        // app 私有 cache 是 noexec 挂载，复制到此处 chmod 也执行不了；
        // 符号链接指向 /data/app 下真实 lib*.so（可执行分区），让 ./magiskboot 能跑。
        val bins = arrayOf(
            "libmagiskboot.so" to "magiskboot",
            "libmagiskinit.so" to "magiskinit",
            "libmagisk.so" to "magisk",
            "libmagisk64.so" to "magisk64",
            "libmagisk32.so" to "magisk32",
            "libinit-ld.so" to "init-ld",
            "libinit_ld.so" to "init-ld",
            "libmagiskpolicy.so" to "magiskpolicy",
            "libstub.so" to "stub.apk"
        )
        for ((so, name) in bins) {
            val f = File(nativeDir, so)
            if (!f.exists() || f.length() <= 0L) continue
            val dst = File(work, name)
            if (dst.exists()) dst.delete()
            val linked = try {
                android.system.Os.symlink(f.absolutePath, dst.absolutePath)
                true
            } catch (e: Exception) {
                false
            }
            if (!linked) {
                f.copyTo(dst, overwrite = true)
                dst.setExecutable(true, false)
            }
        }
        val mag = File(work, "magisk")
        val mag64 = File(work, "magisk64")
        if (!mag.exists() && mag64.exists()) {
            try { android.system.Os.symlink(mag64.absolutePath, mag.absolutePath) } catch (e: Exception) {}
        }
        if (!mag64.exists() && mag.exists()) {
            try { android.system.Os.symlink(mag.absolutePath, mag64.absolutePath) } catch (e: Exception) {}
        }
        val missing = ArrayList<String>()
        for (need in arrayOf("magiskboot", "magiskinit", "magisk")) {
            if (!File(work, need).exists()) missing.add(need)
        }
        if (missing.isNotEmpty()) {
            return "缺少官方修补所需核心：${missing.joinToString(", ")}\n（APK 的 lib/<abi>/ 下应有对应 lib*.so）"
        }

        val env = "BOOTMODE=true KEEPVERITY=true KEEPFORCEENCRYPT=true "
        // 官方 boot_patch.sh 自己用 "cpio <ramdisk> test" 判定 ramdisk 状态：
        // 0=原厂 1=已注入 Magisk 2=不支持。修补完必须变成 1，否则是假成功镜像。
        val probe = "echo '__NEX_CP_BEGIN__'; ./magiskboot cpio ramdisk.cpio test 2>&1; rc=\$?; echo '__NEX_CP_RC__'\$rc"
        onProgress("准备官方修补环境…")
        var log = runProcStreaming(work, "sh", "-c",
            env + "MAGISKBIN='${work.absolutePath}' " +
                "sh '${File(work, "boot_patch.sh").absolutePath}' '${bootCopy.absolutePath}' 2>&1; " + probe) { line ->
            val st = bootPatchStage(line)
            if (st != null) onProgress(st)
        }
        var newBoot = File(work, "new-boot.img")
        var cpRc = parseCpRc(log)
        var valid = cpRc == 1 && newBoot.exists() && newBoot.length() >= 1024L

        // 主路径没真正注入（或 noexec 被拒）→ 换 /data/local/tmp 真实复制二进制重跑
        if (!valid) {
            onProgress("校验未过，切换 /data/local/tmp 真实二进制重跑…")
            val tmp = "/data/local/tmp/nex_boot_patch"
            runSu("rm -rf '$tmp' && mkdir -p '$tmp' && cp -rL '${work.absolutePath}/.' '$tmp/' && chmod -R 755 '$tmp' 2>&1")
            val log2 = runSu("cd '$tmp' && " + env + "MAGISKBIN='$tmp' " +
                "sh boot_patch.sh boot.img 2>&1; " + probe)
            runSu("cp -f '$tmp/new-boot.img' '${newBoot.absolutePath}' 2>/dev/null; chmod 644 '${newBoot.absolutePath}'")
            log = log + "\n--- /data/local/tmp 重跑 ---\n" + log2
            cpRc = parseCpRc(log2)
            valid = cpRc == 1 && newBoot.exists() && newBoot.length() >= 1024L
        }

        if (!valid) {
            val why = when {
                cpRc == 0 -> "ramdisk 仍是原厂状态（cpio test=0），magiskinit / magisk.xz 没注入进去"
                cpRc == 2 -> "ramdisk 被不支持的程序改过（cpio test=2）"
                else -> "cpio 注入校验未通过（rc=$cpRc）"
            }
            return "修补未生效，已阻止导出坏镜像：\n$why\n\n${log.take(1400)}"
        }
        newBoot.copyTo(output, overwrite = true)
        return "修补成功"
    }

    private fun parseCpRc(log: String): Int {
        val i = log.lastIndexOf("__NEX_CP_RC__")
        if (i < 0) return -1
        val tail = log.substring(i + "__NEX_CP_RC__".length).trim()
        val n = StringBuilder()
        for (c in tail) {
            if (c in '0'..'9' || c == '-') n.append(c) else break
        }
        return try { n.toString().toInt() } catch (e: Exception) { -1 }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK || data?.data == null) return
        val uri: Uri = data.data!!

        if (requestCode == 1001) {
            Thread {
                try {
                    val tmp = File(cacheDir, "install_module.zip")
                    contentResolver.openInputStream(uri)?.use { input ->
                        FileOutputStream(tmp).use { output -> input.copyTo(output) }
                    }
                    val out = installModuleZip(tmp)
                    val success = out.startsWith("已解压模块") || out.contains("Done")
                    runOnUiThread {
                        val b = AlertDialog.Builder(this)
                            .setTitle(if (success) "模块安装结果" else "模块安装失败")
                            .setMessage(out.take(600))
                            .setPositiveButton("确定", null)
                        if (success && softReboot) {
                            b.setNegativeButton("立即软重启") { _, _ ->
                                Thread { runSu("setprop ctl.restart zygote") }.start()
                            }
                        }
                        b.show()
                        if (success) {
                            cachedModules = loadModulesData()
                            refreshModuleListOnly()
                        }
                    }
                } catch (e: Exception) {
                    runOnUiThread {
                        Toast.makeText(this, "安装失败: ${e.message}", Toast.LENGTH_LONG).show()
                    }
                }
            }.start()
        } else if (requestCode == 2001) {
            val dlg = ProgressDialog(this).apply {
                setTitle("正在修补 Boot 镜像")
                setMessage("准备中…")
                setProgressStyle(ProgressDialog.STYLE_HORIZONTAL)
                isIndeterminate = true
                setCancelable(false)
                setCanceledOnTouchOutside(false)
            }
            dlg.show()
            val stage: (String) -> Unit = { s2 -> runOnUiThread { if (!isFinishing) dlg.setMessage(s2) } }
            Thread {
                try {
                    stage("读取所选镜像…")
                    val bootIn = File(cacheDir, "selected_boot.img")
                    contentResolver.openInputStream(uri)?.use { input ->
                        FileOutputStream(bootIn).use { output -> input.copyTo(output) }
                    }
                    val patchOut = File(cacheDir, "patched_boot.img")
                    patchOut.delete()
                    val log = patchBootImage(bootIn, patchOut, stage)
                    if (!patchOut.exists() || patchOut.length() < 1024L) {
                        runOnUiThread {
                            dlg.dismiss()
                            AlertDialog.Builder(this)
                                .setTitle("修补结果")
                                .setMessage(log)
                                .setPositiveButton("知道了", null)
                                .show()
                        }
                        return@Thread
                    }
                    stage("⑥ 导出到 Download…")
                    val ts = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.getDefault()).format(Date())
                    val name = "nex_patched_boot_$ts.img"
                    val exported = exportPatchedBoot(patchOut, name)
                    if (exported.isEmpty()) {
                        runOnUiThread {
                            dlg.dismiss()
                            AlertDialog.Builder(this)
                                .setTitle("导出失败")
                                .setMessage("镜像已生成，但写入 Download 失败，无法刷入。请检查存储权限后重试。")
                                .setPositiveButton("知道了", null)
                                .show()
                        }
                        return@Thread
                    }
                    stage("⑦ 对导出镜像自校验（刷前定死）…")
                    val vr = selfVerifyImage(File(exported))
                    val vrOk = vr.startsWith("镜像自校验：通过")
                    val hasSu = isRootActive()
                    runOnUiThread {
                        dlg.dismiss()
                        if (!vrOk) {
                            AlertDialog.Builder(this)
                                .setTitle("镜像自校验失败 · 已阻止刷入")
                                .setMessage("文件：\n$exported\n\n$vr\n\n这张弹窗截图发我，按 rc / config 缺项一次修掉，别刷这个文件。")
                                .setPositiveButton("知道了", null)
                                .show()
                            return@runOnUiThread
                        }
                        val fname = File(exported).name
                        val cmd = "fastboot flash boot $fname"
                        val builder = AlertDialog.Builder(this)
                            .setTitle("修补完成 · 自校验通过")
                            .setMessage("已输出到：\n$exported\n\n$vr\n\n" +
                                "电脑进 fastboot 后执行（文件名别选错）：\n  $cmd\n  fastboot reboot\n\n" +
                                "重启进桌面才会变绿「工作中」；仍红就把本弹窗截图发我。\n\n" +
                                if (hasSu) "也可点下面「备份并刷入」由 App 直接写分区。"
                                else "当前未获取 Root，只能走 fastboot / 第三方 Recovery。")
                        if (hasSu) {
                            builder.setPositiveButton("备份并刷入") { _, _ ->
                                Thread {
                                    val dev = runSu(
                                        "for n in init_boot boot; do " +
                                        "p=\$(find /dev/block/by-name -maxdepth 1 -name \"\$n\" 2>/dev/null | head -n 1); " +
                                        "if [ -n \"\$p\" ]; then echo \"\$p\"; break; fi; " +
                                        "done"
                                    ).trim()
                                    if (dev.isEmpty()) {
                                        runOnUiThread {
                                            Toast.makeText(this, "未找到 boot / init_boot 分区，请用 fastboot 手动刷入", Toast.LENGTH_LONG).show()
                                        }
                                    } else {
                                        val backup = "/sdcard/Download/nex_boot_backup_$ts.img"
                                        runSu("dd if='$dev' of='$backup' bs=4096 2>&1")
                                        val r = runSu("dd if='$exported' of='$dev' bs=4096 2>&1")
                                        runOnUiThread {
                                            AlertDialog.Builder(this)
                                                .setTitle("刷入完成")
                                                .setMessage("分区：$dev\n原分区已备份到：\n$backup\n\n刷入输出：\n${r.take(160)}\n\n重启后生效")
                                                .setPositiveButton("重启") { _, _ ->
                                                    Thread { runSu("reboot") }.start()
                                                }
                                                .setNegativeButton("稍后手动重启", null)
                                                .show()
                                        }
                                    }
                                }.start()
                            }
                        }
                        builder.setNegativeButton("稍后手动刷入", null).show()
                    }
                } catch (e: Exception) {
                    runOnUiThread {
                        dlg.dismiss()
                        Toast.makeText(this, "修补失败: ${e.message}", Toast.LENGTH_LONG).show()
                    }
                }
            }.start()
        }
    }
}
'''
main_kt = main_kt.replace("__BOOT_PATCH_B64__", boot_patch_b64) \
                 .replace("__UTIL_FUNCTIONS_B64__", util_functions_b64)
(nex_dir / "NexMainActivity.kt").write_text(main_kt, encoding="utf-8")

# 8. Manifest 安全替换与注册
for rel in ("app/apk/src/main/AndroidManifest.xml", "app/core/src/main/AndroidManifest.xml"):
    mp = root / rel
    if not mp.exists():
        continue
    m = mp.read_text(encoding="utf-8")
    m2 = re.sub(
        r'<category\s+android:name="android\.intent\.category\.LAUNCHER"\s*/>',
        '<category android:name="android.intent.category.DEFAULT" />',
        m,
    )
    m2 = re.sub(r'android:icon="[^"]*"', 'android:icon="@drawable/ic_launcher_final"', m2)
    m2 = re.sub(r'(<application\b(?![^>]*android:icon=)[^>]*?)>',
                r'\1 android:icon="@drawable/ic_launcher_final">', m2, count=1)
    if "QUERY_ALL_PACKAGES" not in m2:
        m2 = m2.replace("<application",
                        '<uses-permission android:name="android.permission.QUERY_ALL_PACKAGES" />\n    <application', 1)
    if m2 != m:
        mp.write_text(m2, encoding="utf-8")

launcher_activity = '''
        <activity
            android:name="com.yuchuan.nex.NexMainActivity"
            android:exported="true"
            android:label="屿川 Nex"
            android:icon="@drawable/ic_launcher_final"
            android:theme="@android:style/Theme.DeviceDefault.NoActionBar">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
        <activity
            android:name="com.yuchuan.nex.WebUiActivity"
            android:exported="false"
            android:label="WebUI"
            android:theme="@android:style/Theme.DeviceDefault.NoActionBar" />
'''
for rel in ("app/apk/src/main/AndroidManifest.xml", "app/core/src/main/AndroidManifest.xml"):
    mp = root / rel
    if not mp.exists():
        continue
    m = mp.read_text(encoding="utf-8")
    if "com.yuchuan.nex.NexMainActivity" not in m and "</application>" in m:
        m = m.replace("</application>", launcher_activity + "    </application>", 1)
        mp.write_text(m, encoding="utf-8")
        break


# 9. 编译期统一管理器身份：把 magiskd / App 认定为 Manager 的包名改成屿川 Nex
# 只替换「引号内完整字符串」，不动 package 声明与目录结构，不破坏编译。
MGR_OLD = "com.topjohnwu.magisk"
MGR_NEW = "com.yuchuan.nex"

def patch_manager_identity():
    exts = {".cpp", ".hpp", ".h", ".c", ".cc", ".kt", ".java", ".xml",
            ".gradle", ".kts", ".rs", ".py", ".sh", ".prop", ".json"}
    skip = {".git", "build", ".gradle", "out", ".cxx", "node_modules"}
    pat = re.compile(r'(["\'])' + re.escape(MGR_OLD) + r'(["\'])')
    hits = []
    for base in ("native", "app", "scripts"):
        b = root / base
        if not b.is_dir():
            continue
        for f in b.rglob("*"):
            if not f.is_file() or f.suffix.lower() not in exts:
                continue
            if any(x in skip for x in f.parts):
                continue
            try:
                txt = f.read_text(encoding="utf-8")
            except Exception:
                continue
            ns, n = pat.subn(lambda m: m.group(1) + MGR_NEW + m.group(2), txt)
            if n:
                f.write_text(ns, encoding="utf-8")
                hits.append((str(f.relative_to(root)), n))
    if hits:
        print("manager identity -> %s (%d files):" % (MGR_NEW, len(hits)))
        for rel, n in hits:
            print("   %s x%d" % (rel, n))
    else:
        print("manager identity: no quoted '%s' literal found (see build log)" % MGR_OLD)

patch_manager_identity()

print("All YuChuan Nex release UI patches applied.")
