#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 屿川 Nex 品牌化补丁 · 第三轮（第二轮品牌化 + A 纯换皮）
# 原则：只做 UI / 文字 / 图标 / 颜色替换，不动布局结构。
# 不触碰 native、boot 修补、Zygisk、su 授权、模块加载、脚本执行逻辑。
# 核心品牌补丁失败直接非零退出；纯配色项 best-effort 并显式汇报，绝不静默。

import pathlib
import re

root = pathlib.Path(".")
BRAND = "屿川 Nex"
ART_REL = "app/core/src/main/res/drawable/ic_launcher_art.png"
THEME = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt"


def fail(msg):
    raise SystemExit("[branding][ERROR] " + msg)


def ok(msg):
    print("[branding] " + msg)


def warn(msg):
    print("[branding][WARNING] " + msg)


def sub(path, old, new):
    """精确替换（全量）；已打过则跳过；锚点丢失直接报错。"""
    p = root / path
    if not p.is_file():
        fail("file not found: " + path)
    s = p.read_text(encoding="utf-8")
    if old in s:
        p.write_text(s.replace(old, new), encoding="utf-8")
        ok("patched " + path)
    elif new in s:
        ok("already patched " + path)
    else:
        fail("pattern not found in %s: %r" % (path, old[:100]))


# ============================================================
# 0. 前置校验：图标必须存在且是真实 PNG（防 Git LFS 指针文件）
# ============================================================
art = root / ART_REL
if not art.is_file():
    fail("missing icon file: " + ART_REL)
if art.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
    fail("icon is not a real PNG (Git LFS pointer?): " + ART_REL)
ok("icon file verified")

# ============================================================
# 1. 第一/二轮全部旧补丁，原样保留
# ============================================================
sub("app/core/src/main/AndroidManifest.xml",
    'android:label="Magisk"',
    'android:label="屿川 Nex"')

sub("app/core/src/main/res/values/colors.xml",
    '<color name="ic_launcher_background">#00AF9C</color>',
    '<color name="ic_launcher_background">#0B1220</color>')

sub("app/core/src/main/java/com/topjohnwu/magisk/core/Config.kt",
    "preference(Key.CHECK_UPDATES, true)",
    "preference(Key.CHECK_UPDATES, false)")

sub("app/core/src/main/res/values/resources.xml",
    '<drawable name="ic_launcher">@drawable/ic_logo</drawable>',
    '<drawable name="ic_launcher">@drawable/ic_launcher_art</drawable>')

sub(THEME, "Color(0xFF00AF9C)", "Color(0xFF3D7BFF)")

sub(THEME,
    "val isDarkTheme = mode.isDark(isDark)",
    "val isDarkTheme = true")

sub("app/core/src/main/res/values/themes.xml",
    '@drawable/ic_magisk_padded',
    '@drawable/ic_launcher_art')

blank = '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <solid android:color="#00000000" />
</shape>
'''
(root / "app/core/src/main/res/drawable/ic_launcher_blank.xml").write_text(blank, encoding="utf-8")

# 自适应图标：三层全部绑定自定义图标（修复单色图标空白）
launcher = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_art" />
    <foreground android:drawable="@drawable/ic_launcher_art" />
    <monochrome android:drawable="@drawable/ic_launcher_art" />
</adaptive-icon>
'''
v26 = root / "app/core/src/main/res/drawable-v26"
v26.mkdir(parents=True, exist_ok=True)
(v26 / "ic_launcher.xml").write_text(launcher, encoding="utf-8")
ok("patched launcher icon (bg/fg/monochrome all bound to art)")

# ============================================================
# 2. 首页结构补丁（旧逻辑，锚点丢失明确报错）
# ============================================================
hs = "app/apk/src/main/java/com/topjohnwu/magisk/ui/home/HomeScreen.kt"
p = root / hs
s = p.read_text(encoding="utf-8")

if "second = {}" in s:
    ok("support section already removed")
else:
    try:
        i = s.index("            second = {")
        j = s.index("            },\n        )", i) + len("            },")
    except ValueError:
        fail("support section anchor changed in " + hs)
    s = s[:i] + "            second = {}" + s[j:]
    p.write_text(s, encoding="utf-8")
    ok("removed support section")

s = p.read_text(encoding="utf-8")
notice = ("                if (uiState.isNoticeVisible) {\n"
          "                    NoticeCard(onHide = viewModel::hideNotice)\n"
          "                }\n\n")
if notice in s:
    p.write_text(s.replace(notice, "", 1), encoding="utf-8")
    ok("removed notice card")
elif "NoticeCard(" in s:
    fail("notice card pattern changed in " + hs)
else:
    ok("notice card already removed")

ms = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MainScreen.kt"
pm = root / ms
t = pm.read_text(encoding="utf-8")
anchor = "                Tab.MODULES -> Info.env.isActive && LocalModule.loaded()\n"
if "Tab.LOG -> false" in t:
    ok("log tab already hidden")
elif anchor in t:
    t = t.replace(anchor, anchor + "                Tab.LOG -> false\n", 1)
    pm.write_text(t, encoding="utf-8")
    ok("hid log tab")
else:
    fail("log tab anchor not found in " + ms)

ss = "app/apk/src/main/java/com/topjohnwu/magisk/ui/settings/SettingsScreen.kt"
ps = root / ss
v = ps.read_text(encoding="utf-8")
if "        // Update Channel\n" in v:
    for a, b in [("        // Update Channel\n", "        // DoH Toggle\n"),
                 ("        // Update Checker\n", "        // Download Path\n")]:
        if a not in v or b not in v:
            fail("update settings anchors changed in " + ss)
        i = v.index(a)
        j = v.index(b, i)
        v = v[:i] + v[j:]
    ps.write_text(v, encoding="utf-8")
    ok("removed update settings")
elif "// Update Checker" in v:
    fail("update settings partially changed in " + ss)
else:
    ok("update settings already removed")

sub("app/core/src/main/java/com/topjohnwu/magisk/core/download/Subject.kt",
    'override val title: String get() = "Magisk-${json.version}(${json.versionCode})"',
    'override val title: String get() = "Nex-${json.version}(${json.versionCode})"')

# ============================================================
# 3. 首页 AppCard 图标修复：三层保障
# ============================================================
MODULES = ["app/apk/src/main", "app/core/src/main", "app/stub/src/main"]

DRAWABLE_REF_RE = re.compile(
    r"R\.drawable\.(ic_magisk_padded|ic_magisk|ic_logo)\b")

for mod in MODULES:
    base = root / mod
    if not base.is_dir():
        continue
    for f in base.rglob("*.kt"):
        s = f.read_text(encoding="utf-8")
        n = DRAWABLE_REF_RE.sub("R.drawable.ic_launcher_art", s)
        if n != s:
            f.write_text(n, encoding="utf-8")
            ok("icon refs -> art: " + str(f))

BITMAP_ALIAS = '''<?xml version="1.0" encoding="utf-8"?>
<bitmap xmlns:android="http://schemas.android.com/apk/res/android"
    android:src="@drawable/ic_launcher_art"
    android:gravity="center" />
'''
ALIAS_RE_TMPL = r'(<drawable name="%s">)@drawable/[A-Za-z0-9_]+(</drawable>)'


def retarget_drawable(name):
    done = False
    res = root / "app/core/src/main/res"
    for f in res.glob("drawable*/%s.xml" % name):
        f.write_text(BITMAP_ALIAS, encoding="utf-8")
        ok("overwrote drawable file: " + str(f))
        done = True
    pat = re.compile(ALIAS_RE_TMPL % name)
    for vf in res.glob("values*/*.xml"):
        s = vf.read_text(encoding="utf-8")
        if pat.search(s):
            vf.write_text(pat.sub(r"\1@drawable/ic_launcher_art\2", s),
                          encoding="utf-8")
            ok("retargeted alias %s in %s" % (name, vf))
            done = True
    if not done:
        ok("note: %s not found as file/alias, skipped" % name)


for name in ["ic_logo", "ic_magisk", "ic_magisk_padded"]:
    retarget_drawable(name)

# ============================================================
# 4. 全局去品牌（只改用户可见文本，不碰类名/包名/URL/脚本）
# ============================================================
LIT_RE = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"')
TPL_RE = re.compile(r'(\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_]*)')
TEXT_RE = re.compile(r'>([^<>]+)<')
ATTR_RE = re.compile(
    r'(android:(?:text|label|title|hint|contentDescription)=")([^"]*)(")')
CDATA_RE = re.compile(r'(<!\[CDATA\[)([\s\S]*?)(\]\]>)')


def guarded(s):
    return ("://" in s) or ("topjohnwu" in s) or ("magisk" in s)


def fix_literal(m):
    lit = m.group(0)
    if lit.startswith('"""') or "Magisk" not in lit or guarded(lit):
        return lit
    parts = TPL_RE.split(lit)
    for i in range(0, len(parts), 2):
        parts[i] = parts[i].replace("Magisk", BRAND)
    return "".join(parts)


def fix_text(m):
    t = m.group(1)
    if "Magisk" in t and not guarded(t):
        t = t.replace("Magisk", BRAND)
    return ">" + t + "<"


def fix_attr(m):
    t = m.group(2)
    if "Magisk" in t and not guarded(t):
        t = t.replace("Magisk", BRAND)
    return m.group(1) + t + m.group(3)


def fix_cdata(m):
    t = m.group(2)
    if "Magisk" in t and not guarded(t):
        t = t.replace("Magisk", BRAND)
    return m.group(1) + t + m.group(3)


kt_count = 0
xml_count = 0
for mod in MODULES:
    base = root / mod
    if not base.is_dir():
        continue
    for f in base.rglob("*.kt"):
        s = f.read_text(encoding="utf-8")
        n = LIT_RE.sub(fix_literal, s)
        if n != s:
            f.write_text(n, encoding="utf-8")
            kt_count += 1
            ok("debranded kt: " + str(f))
    xml_files = list((base / "res").rglob("*.xml"))
    mf = base / "AndroidManifest.xml"
    if mf.is_file():
        xml_files.append(mf)
    for f in xml_files:
        s = f.read_text(encoding="utf-8")
        n = TEXT_RE.sub(fix_text, s)
        n = ATTR_RE.sub(fix_attr, n)
        n = CDATA_RE.sub(fix_cdata, n)
        if n != s:
            f.write_text(n, encoding="utf-8")
            xml_count += 1
            ok("debranded xml: " + str(f))

ok("debrand summary: %d kt files, %d xml files" % (kt_count, xml_count))

# ============================================================
# 5. 第三轮 A 换皮：Miux 风格配色（纯颜色参数替换，不动布局）
#    best-effort：命中就改，未命中显式 WARNING，最后统一汇报
# ============================================================
reskin_applied = []
reskin_missing = []


def set_scheme_color(name, argb):
    """替换 Compose colorScheme 里指定参数的色值。"""
    p = root / THEME
    s = p.read_text(encoding="utf-8")
    pat = re.compile(
        r'((?<![A-Za-z0-9_])' + name + r'\s*=\s*Color\()0x[0-9A-Fa-f]{8}(\))')
    n, cnt = pat.subn(lambda m: m.group(1) + "0x" + argb + m.group(2), s)
    if cnt:
        p.write_text(n, encoding="utf-8")
        reskin_applied.append("%s x%d" % (name, cnt))
    else:
        reskin_missing.append(name)


for name, argb in [
    ("primary",               "FF3D7BFF"),  # 品牌蓝主色
    ("primaryContainer",      "FF1B2C55"),
    ("onPrimaryContainer",    "FFD6E2FF"),
    ("secondaryContainer",    "FF22304F"),  # 导航选中 pill 深蓝底
    ("background",            "FF000000"),  # 纯黑背景
    ("onBackground",          "FFE8EAEE"),
    ("surface",               "FF000000"),
    ("onSurface",             "FFE8EAEE"),
    ("surfaceVariant",        "FF16181D"),  # 深灰卡片
    ("onSurfaceVariant",      "FF9BA1AB"),
    ("surfaceContainer",      "FF16181D"),
    ("surfaceContainerLow",   "FF121419"),
    ("surfaceContainerLowest","FF000000"),
    ("surfaceContainerHigh",  "FF1B1E24"),
    ("surfaceContainerHighest","FF20242B"),
    ("surfaceBright",         "FF20242B"),
    ("outline",               "FF2A2E36"),
    ("outlineVariant",        "FF23262C"),
]:
    set_scheme_color(name, argb)

# 5.1 原版青绿色残留全局清扫（任何 kt 里的 0xFF00AF9C）
teal_hits = 0
for mod in MODULES:
    base = root / mod
    if not base.is_dir():
        continue
    for f in base.rglob("*.kt"):
        s = f.read_text(encoding="utf-8")
        if "0xFF00AF9C" in s:
            teal_hits += s.count("0xFF00AF9C")
            f.write_text(s.replace("0xFF00AF9C", "0xFF3D7BFF"), encoding="utf-8")
if teal_hits:
    reskin_applied.append("teal->brand x%d" % teal_hits)

# 5.2 首页"正常"状态绿改品牌蓝（best-effort，常见绿色值清单）
GREENS = ["0xFF4CAF50", "0xFF66BB6A", "0xFF00C853",
          "0xFF00E676", "0xFF43A047", "0xFF2E7D32"]
green_hits = 0
ui_dir = root / "app/apk/src/main/java/com/topjohnwu/magisk/ui"
for f in ui_dir.rglob("*.kt"):
    s = f.read_text(encoding="utf-8")
    n = s
    for g in GREENS:
        if g in n:
            green_hits += n.count(g)
            n = n.replace(g, "0xFF3D7BFF")
    if n != s:
        f.write_text(n, encoding="utf-8")
if green_hits:
    reskin_applied.append("status green->brand x%d" % green_hits)
else:
    reskin_missing.append("status-green(需 HomeScreen 真实源码钉锚点)")

# 5.3 XML 颜色资源（传统视图/弹窗用），存在才改
def set_xml_color(rel, name, hexv):
    fp = root / rel
    if not fp.is_file():
        return
    s = fp.read_text(encoding="utf-8")
    pat = re.compile(r'(<color name="%s">)#[0-9A-Fa-f]{6,8}(</color>)' % name)
    n, cnt = pat.subn(lambda m: m.group(1) + "#" + hexv + m.group(2), s)
    if cnt:
        fp.write_text(n, encoding="utf-8")
        reskin_applied.append("%s:%s" % (rel.split("/")[-2], name))


for rel in ["app/core/src/main/res/values/colors.xml",
            "app/core/src/main/res/values-night/colors.xml"]:
    set_xml_color(rel, "colorPrimary", "3D7BFF")
    set_xml_color(rel, "colorPrimaryDark", "2A56C6")
    set_xml_color(rel, "colorAccent", "3D7BFF")

ok("reskin applied: " + (", ".join(reskin_applied) if reskin_applied else "none"))
if reskin_missing:
    warn("reskin NOT applied (anchors absent): " + ", ".join(reskin_missing))
    warn("send MagiskTheme.kt content to pin these anchors; build continues safely")

# ============================================================
# 6. 收尾自检：可见文本无 Magisk 残留，图标三层绑定完整
# ============================================================
leftovers = []
for mod in MODULES:
    base = root / mod
    if not base.is_dir():
        continue
    for f in base.rglob("*.kt"):
        for m in LIT_RE.finditer(f.read_text(encoding="utf-8")):
            lit = m.group(0)
            if (not lit.startswith('"""') and "Magisk" in lit
                    and not guarded(lit)):
                leftovers.append(str(f))
                break
    for f in (base / "res").rglob("*.xml"):
        s = f.read_text(encoding="utf-8")
        for m in TEXT_RE.finditer(s):
            if "Magisk" in m.group(1) and not guarded(m.group(1)):
                leftovers.append(str(f))
                break
if leftovers:
    fail("visible 'Magisk' still present in: " + ", ".join(sorted(set(leftovers))))

lc = (v26 / "ic_launcher.xml").read_text(encoding="utf-8")
for layer in ["background", "foreground", "monochrome"]:
    if '<%s android:drawable="@drawable/ic_launcher_art" />' % layer not in lc:
        fail("adaptive icon layer not bound to art: " + layer)

ok("audit passed: no visible Magisk text, all icon layers bound")
ok("YuChuan Nex branding round 3 (phase A) complete")
