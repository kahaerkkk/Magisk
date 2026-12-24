import pathlib
import re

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
    print("patched " + path)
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
        print("patched " + path)
    return True


# 1. 图标文件必须存在且非空
art_rel = "app/core/src/main/res/drawable/ic_launcher_art.png"
art = root / art_rel
if not art.exists() or art.stat().st_size == 0:
    raise SystemExit("missing or empty icon file: " + art_rel)

# 2. 修复 ic_launcher_art_outline 未解析引用
for fp in (root / "app").rglob("*"):
    if fp.is_file() and fp.suffix in (".kt", ".xml", ".java"):
        s = fp.read_text(encoding="utf-8")
        if "ic_launcher_art_outline" in s:
            fp.write_text(s.replace("ic_launcher_art_outline", "ic_launcher_art"), encoding="utf-8")
            print("fixed outline icon ref: " + str(fp.relative_to(root)))

# 3. 基础品牌、颜色、关闭更新、强制深色
sub("app/core/src/main/AndroidManifest.xml",
    'android:label="Magisk"',
    'android:label="屿川 Nex"')

regex_sub("app/core/src/main/res/values/colors.xml",
          r'(<color\s+name="ic_launcher_background">)#[0-9A-Fa-f]{6}(</color>)',
          r'\g<1>#0B1220\g<2>')

config_kt = "app/core/src/main/java/com/topjohnwu/magisk/core/Config.kt"
regex_sub(config_kt,
          r"preference\(Key\.CHECK_UPDATES,\s*true\)",
          "preference(Key.CHECK_UPDATES, false)")
regex_sub(config_kt,
          r"preference\(Key\.CHECK_MODULE_UPDATES,\s*true\)",
          "preference(Key.CHECK_MODULE_UPDATES, false)")

theme_kt = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt"
sub(theme_kt, "Color(0xFF00AF9C)", "Color(0xFF3D7BFF)")
sub(theme_kt, "0xFF00AF9C", "0xFF3D7BFF")
regex_sub(theme_kt,
          r"val\s+isDarkTheme\s*=\s*mode\.isDark\([^)]*\)",
          "val isDarkTheme = true")

# 4. 资源映射与自适应图标三件套统一绑定 ic_launcher_art
regex_sub("app/core/src/main/res/values/resources.xml",
          r'(<drawable\s+name="ic_launcher">)@drawable/[^<]+(</drawable>)',
          r'\g<1>@drawable/ic_launcher_art\g<2>')

regex_sub("app/core/src/main/res/values/themes.xml",
          r"@drawable/ic_magisk_padded", "@drawable/ic_launcher_art")
regex_sub("app/core/src/main/res/values/themes.xml",
          r"@drawable/ic_logo", "@drawable/ic_launcher_art")

blank_xml = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <solid android:color="#00000000" />
</shape>
"""
(root / "app/core/src/main/res/drawable/ic_launcher_blank.xml").write_text(blank_xml, encoding="utf-8")

adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_art" />
    <foreground android:drawable="@drawable/ic_launcher_art" />
    <monochrome android:drawable="@drawable/ic_launcher_art" />
</adaptive-icon>
"""
for rel in (
    "app/core/src/main/res/drawable-v26/ic_launcher.xml",
    "app/core/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
):
    p = root / rel
    if rel.startswith("app/core/src/main/res/drawable-v26") or p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(adaptive_xml, encoding="utf-8")
        print("patched " + rel)

# 5. 统一首页及 UI 里的旧图标引用
for fp in (root / "app/apk/src/main/java").rglob("*.kt"):
    s = fp.read_text(encoding="utf-8")
    ns = s
    for old_draw in (
        "R.drawable.ic_logo",
        "R.drawable.ic_magisk",
        "R.drawable.ic_magisk_padded",
        "com.topjohnwu.magisk.R.drawable.ic_logo",
    ):
        ns = ns.replace(old_draw, "R.drawable.ic_launcher_art")
    if ns != s:
        fp.write_text(ns, encoding="utf-8")
        print("patched icon ref: " + str(fp.relative_to(root)))

for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    if "strings.xml" in fp.name:
        continue
    s = fp.read_text(encoding="utf-8")
    ns = s
    for old_draw in ("@drawable/ic_logo", "@drawable/ic_magisk_padded", "@drawable/ic_magisk"):
        ns = ns.replace(old_draw, "@drawable/ic_launcher_art")
    if ns != s:
        fp.write_text(ns, encoding="utf-8")
        print("patched res icon ref: " + str(fp.relative_to(root)))

# 6. HomeScreen.kt：移除通知卡与支持/关注区，保留 AppCard
hs = "app/apk/src/main/java/com/topjohnwu/magisk/ui/home/HomeScreen.kt"
hs_path = root / hs
if hs_path.exists():
    s = hs_path.read_text(encoding="utf-8")
    s = re.sub(
        r"[ \t]*if\s*\(\s*uiState\.isNoticeVisible\s*\)\s*\{[\s\S]*?NoticeCard\([^)]*\)[\s\S]*?\}\s*\n?",
        "",
        s,
        count=1,
    )
    m = re.search(r"([ \t]*)second\s*=\s*\{", s)
    if m:
        start = m.start()
        brace_start = s.find("{", m.start())
        depth = 0
        end = None
        for idx in range(brace_start, len(s)):
            if s[idx] == "{":
                depth += 1
            elif s[idx] == "}":
                depth -= 1
                if depth == 0:
                    end = idx + 1
                    if end < len(s) and s[end] == ",":
                        end += 1
                    break
        if end:
            indent = m.group(1)
            s = s[:start] + indent + "second = {}," + s[end:]
    hs_path.write_text(s, encoding="utf-8")
    print("patched " + hs)

# 7. 隐藏日志 Tab
ms = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MainScreen.kt"
ms_path = root / ms
if ms_path.exists():
    t = ms_path.read_text(encoding="utf-8")
    anchor = "                Tab.MODULES -> Info.env.isActive && LocalModule.loaded()\n"
    if "Tab.LOG -> false" not in t and anchor in t:
        t = t.replace(anchor, anchor + "                Tab.LOG -> false\n", 1)
        ms_path.write_text(t, encoding="utf-8")
        print("patched " + ms)

# 8. 移除更新设置
ss = "app/apk/src/main/java/com/topjohnwu/magisk/ui/settings/SettingsScreen.kt"
ss_path = root / ss
if ss_path.exists():
    v = ss_path.read_text(encoding="utf-8")
    for start_mark, end_mark in (
        ("        // Update Channel\n", "        // DoH Toggle\n"),
        ("        // Update Checker\n", "        // Download Path\n"),
    ):
        if start_mark in v and end_mark in v:
            i = v.index(start_mark)
            j = v.index(end_mark)
            if i < j:
                v = v[:i] + v[j:]
    ss_path.write_text(v, encoding="utf-8")
    print("patched " + ss)

# 9. 全局去硬编码 Magisk 显示文本
for fp in (root / "app/core/src/main/res").glob("values*/strings.xml"):
    txt = fp.read_text(encoding="utf-8")
    lines = []
    changed = False
    for line in txt.splitlines(keepends=True):
        if "http://" in line or "https://" in line or "com.topjohnwu" in line:
            lines.append(line)
        elif "Magisk" in line:
            lines.append(line.replace("Magisk", "屿川 Nex"))
            changed = True
        else:
            lines.append(line)
    if changed:
        fp.write_text("".join(lines), encoding="utf-8")
        print("debranded " + str(fp.relative_to(root)))

for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    if "strings.xml" in fp.name:
        continue
    txt = fp.read_text(encoding="utf-8")
    ns = txt
    for attr in ("text", "title", "summary", "hint", "contentDescription"):
        ns = re.sub(
            rf'(android:{attr}=")([^"]*\bMagisk\b[^"]*)(")',
            lambda x: x.group(1) + x.group(2).replace("Magisk", "屿川 Nex") + x.group(3),
            ns,
        )
    if ns != txt:
        fp.write_text(ns, encoding="utf-8")
        print("debranded xml attr: " + str(fp.relative_to(root)))

for base in ("app/apk/src/main/java", "app/core/src/main/java"):
    for fp in (root / base).rglob("*.kt"):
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
            if '"Magisk"' in line or '"Magisk-' in line:
                nl = line.replace('"Magisk"', '"屿川 Nex"').replace('"Magisk-', '"屿川 Nex-')
                if nl != line:
                    changed = True
                lines.append(nl)
            else:
                lines.append(line)
        if changed:
            fp.write_text("".join(lines), encoding="utf-8")
            print("debranded kt UI text: " + str(fp.relative_to(root)))

sub("app/core/src/main/java/com/topjohnwu/magisk/core/download/Subject.kt",
    'override val title: String get() = "Magisk-${json.version}(${json.versionCode})"',
    'override val title: String get() = "屿川 Nex-${json.version}(${json.versionCode})"')

print("All YuChuan Nex branding patches applied.")