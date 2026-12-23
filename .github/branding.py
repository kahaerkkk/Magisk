import pathlib

root = pathlib.Path(".")

def sub(path, old, new):
    p = root / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        if new in s:
            return
        raise SystemExit("pattern not found: " + path)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("patched " + path)

art = root / "app/core/src/main/res/drawable/ic_launcher_art.png"
if not art.exists():
    raise SystemExit("missing icon file: app/core/src/main/res/drawable/ic_launcher_art.png")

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

sub("app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt",
    "Color(0xFF00AF9C)",
    "Color(0xFF3D7BFF)")

sub("app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt",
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

launcher = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_art" />
    <foreground android:drawable="@drawable/ic_launcher_blank" />
    <monochrome android:drawable="@drawable/ic_launcher_blank" />
</adaptive-icon>
'''
(root / "app/core/src/main/res/drawable-v26/ic_launcher.xml").write_text(launcher, encoding="utf-8")
print("patched launcher icon")

hs = "app/apk/src/main/java/com/topjohnwu/magisk/ui/home/HomeScreen.kt"
p = root / hs
s = p.read_text(encoding="utf-8")
i = s.index("            second = {")
j = s.index("            },\n        )", i) + len("            },")
s = s[:i] + "            second = {}" + s[j:]
p.write_text(s, encoding="utf-8")
print("removed support section")

s = p.read_text(encoding="utf-8")
notice = "                if (uiState.isNoticeVisible) {\n                    NoticeCard(onHide = viewModel::hideNotice)\n                }\n\n"
if notice in s:
    s = s.replace(notice, "", 1)
    p.write_text(s, encoding="utf-8")
    print("removed notice card")

ms = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MainScreen.kt"
pm = root / ms
t = pm.read_text(encoding="utf-8")
anchor = "                Tab.MODULES -> Info.env.isActive && LocalModule.loaded()\n"
if "Tab.LOG -> false" not in t and anchor in t:
    t = t.replace(anchor, anchor + "                Tab.LOG -> false\n", 1)
    pm.write_text(t, encoding="utf-8")
    print("hid log tab")

hs2 = root / hs
u = hs2.read_text(encoding="utf-8")
appcard = """                AppCard(
                    modifier = Modifier.fillMaxWidth(),
                    state = uiState.appState,
                    version = uiState.managerInstalledVersion,
                    remoteVersion = uiState.managerRemoteVersion,
                    progress = uiState.managerProgress,
                    onManagerPressed = viewModel::onManagerPressed,
                )
"""
if appcard in u:
    u = u.replace(appcard, "", 1)
    hs2.write_text(u, encoding="utf-8")
    print("removed app card")

ss = "app/apk/src/main/java/com/topjohnwu/magisk/ui/settings/SettingsScreen.kt"
ps = root / ss
v = ps.read_text(encoding="utf-8")
if "// Update Channel\n" in v:
    i = v.index("        // Update Channel\n")
    j = v.index("        // DoH Toggle\n")
    v = v[:i] + v[j:]
    i = v.index("        // Update Checker\n")
    j = v.index("        // Download Path\n")
    v = v[:i] + v[j:]
    ps.write_text(v, encoding="utf-8")
    print("removed update settings")

for rel in ["app/core/src/main/res/values/strings.xml",
            "app/core/src/main/res/values-zh-rCN/strings.xml"]:
    fp = root / rel
    txt = fp.read_text(encoding="utf-8")
    if "Magisk" in txt:
        txt = txt.replace("Magisk", "屿川 Nex")
        fp.write_text(txt, encoding="utf-8")
        print("debranded " + rel)

sub("app/core/src/main/java/com/topjohnwu/magisk/core/download/Subject.kt",
    'override val title: String get() = "Magisk-${json.version}(${json.versionCode})"',
    'override val title: String get() = "Nex-${json.version}(${json.versionCode})"')
