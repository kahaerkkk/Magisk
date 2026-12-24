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


def find_matching_paren(text, open_idx):
    depth = 0
    in_str = False
    quote = ""
    in_line_comment = False
    in_block_comment = False
    i = open_idx
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                in_str = False
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ('"', "'"):
            in_str = True
            quote = ch
            i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def split_top_level_args(arg_text):
    args = []
    cur = []
    depth = 0
    in_str = False
    quote = ""
    i = 0
    while i < len(arg_text):
        ch = arg_text[i]
        if in_str:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(arg_text):
                cur.append(arg_text[i + 1])
                i += 2
                continue
            if ch == quote:
                in_str = False
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = True
            quote = ch
            cur.append(ch)
            i += 1
            continue
        if ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        args.append(tail)
    return args


def convert_icon_to_image(text):
    out = []
    i = 0
    while True:
        m = re.search(r"\bIcon\s*\(", text[i:])
        if not m:
            out.append(text[i:])
            break
        start = i + m.start()
        open_idx = i + m.end() - 1
        close_idx = find_matching_paren(text, open_idx)
        if close_idx == -1:
            out.append(text[i:])
            break
        call = text[start : close_idx + 1]
        if "ic_launcher_art" in call:
            inner = text[open_idx + 1 : close_idx]
            args = split_top_level_args(inner)
            filtered = [a for a in args if not re.match(r"^tint\s*=", a)]
            new_inner = ", ".join(filtered)
            call = f"Image({new_inner})"
        out.append(text[i:start])
        out.append(call)
        i = close_idx + 1
    return "".join(out)


def clear_composable_body(text, fun_name):
    pat = re.compile(rf"(@Composable\s*(?:@\w+(?:\([^)]*\))?\s*)*)?(fun\s+{re.escape(fun_name)}\w*\s*\([^)]*\)\s*)\{{")
    m = pat.search(text)
    if not m:
        return text, False
    if m.group(1) is None:
        return text, False
    brace_start = text.find("{", m.start())
    if brace_start == -1:
        return text, False
    depth = 0
    end = None
    for i in range(brace_start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if not end:
        return text, False
    return text[:brace_start] + "{\n    }" + text[end:], True


# 1. 图标文件校验
art_rel = "app/core/src/main/res/drawable/ic_launcher_art.png"
art = root / art_rel
if not art.exists() or art.stat().st_size == 0:
    raise SystemExit("missing or empty icon file: " + art_rel)

# 2. 清理历史误替换
for fp in (root / "app").rglob("*"):
    if fp.is_file() and fp.suffix in (".kt", ".xml", ".java"):
        s = fp.read_text(encoding="utf-8")
        if "ic_launcher_art_outline" in s:
            fp.write_text(s.replace("ic_launcher_art_outline", "ic_launcher_art"), encoding="utf-8")
            print("fixed outline ref: " + str(fp.relative_to(root)))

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

# 4. 资源映射与自适应图标
regex_sub("app/core/src/main/res/values/resources.xml",
          r'(<drawable\s+name="ic_launcher">)@drawable/[^<]+(</drawable>)',
          r'\g<1>@drawable/ic_launcher_art\g<2>')

regex_sub("app/core/src/main/res/values/themes.xml",
          r"@drawable/ic_(?:magisk|logo)(?:_padded)?(?:_outline)?\b",
          "@drawable/ic_launcher_art")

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

# 5. 替换旧图标引用
kt_icon_re = re.compile(
    r"(?:com\.topjohnwu\.magisk\.(?:core\.)?)?R\.drawable\.ic_(?:logo|magisk)(?:_padded)?(?:_outline)?\b"
)
for base in ("app/apk/src/main/java", "app/core/src/main/java"):
    for fp in (root / base).rglob("*.kt"):
        s = fp.read_text(encoding="utf-8")
        ns = kt_icon_re.sub("R.drawable.ic_launcher_art", s)
        if ns != s:
            fp.write_text(ns, encoding="utf-8")
            print("patched kt icon ref: " + str(fp.relative_to(root)))

xml_icon_re = re.compile(r"@drawable/ic_(?:logo|magisk)(?:_padded)?(?:_outline)?\b")
for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    if "strings.xml" in fp.name:
        continue
    s = fp.read_text(encoding="utf-8")
    ns = xml_icon_re.sub("@drawable/ic_launcher_art", s)
    if ns != s:
        fp.write_text(ns, encoding="utf-8")
        print("patched xml icon ref: " + str(fp.relative_to(root)))

# 6. 首页图标改 Image，彩色显示不发灰（括号安全解析）
for base in ("app/apk/src/main/java", "app/core/src/main/java"):
    for fp in (root / base).rglob("*.kt"):
        s = fp.read_text(encoding="utf-8")
        ns = convert_icon_to_image(s)
        if ns != s:
            fp.write_text(ns, encoding="utf-8")
            print("converted launcher Icon to Image: " + str(fp.relative_to(root)))

# 7. HomeScreen.kt：去通知卡/支持区，加 KSU 风格状态卡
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
            s = s[:start] + indent + "second = { YuChuanStatusCard() }," + s[end:]

    status_card = r'''
@androidx.compose.runtime.Composable
private fun YuChuanStatusCard() {
    androidx.compose.ui.viewinterop.AndroidView(
        factory = { c ->
            val dp = c.resources.displayMetrics.density
            val rootView = android.widget.LinearLayout(c).apply {
                orientation = android.widget.LinearLayout.VERTICAL
                setPadding((16 * dp).toInt(), (16 * dp).toInt(), (16 * dp).toInt(), (16 * dp).toInt())
                background = android.graphics.drawable.GradientDrawable().apply {
                    cornerRadius = 16 * dp
                    setColor(android.graphics.Color.parseColor("#181A1F"))
                }
            }

            fun addRow(k: String, v: String, valueColor: Int = android.graphics.Color.parseColor("#E6E8EC")) {
                val row = android.widget.LinearLayout(c).apply {
                    orientation = android.widget.LinearLayout.HORIZONTAL
                    setPadding(0, (6 * dp).toInt(), 0, (6 * dp).toInt())
                }
                val tvKey = android.widget.TextView(c).apply {
                    text = k
                    textSize = 13f
                    setTextColor(android.graphics.Color.parseColor("#9AA0A6"))
                    layoutParams = android.widget.LinearLayout.LayoutParams(
                        0, android.view.ViewGroup.LayoutParams.WRAP_CONTENT, 0.36f
                    )
                }
                val tvVal = android.widget.TextView(c).apply {
                    text = v
                    textSize = 13f
                    setTextColor(valueColor)
                    layoutParams = android.widget.LinearLayout.LayoutParams(
                        0, android.view.ViewGroup.LayoutParams.WRAP_CONTENT, 0.64f
                    )
                }
                row.addView(tvKey)
                row.addView(tvVal)
                rootView.addView(row)
            }

            val active = try { com.topjohnwu.magisk.core.Info.env.isActive } catch (e: Throwable) { false }
            val enforced = try {
                java.io.File("/sys/fs/selinux/enforce").readText().trim() == "1"
            } catch (e: Throwable) { false }
            val seccomp = try {
                val st = java.io.File("/proc/self/status").readText()
                val mm = Regex("Seccomp:\\s*(\\d+)").find(st)
                if (mm?.groupValues?.getOrNull(1) == "2") "已启用" else "未启用"
            } catch (e: Throwable) { "未知" }

            val title = android.widget.TextView(c).apply {
                text = if (active) "工作中" else "未安装 / 未激活"
                textSize = 18f
                setTextColor(
                    if (active) android.graphics.Color.parseColor("#4CAF50")
                    else android.graphics.Color.parseColor("#F28B82")
                )
                setPadding(0, 0, 0, (8 * dp).toInt())
            }
            rootView.addView(title)
            addRow("工作状态", if (active) "Root 环境已激活" else "Root 环境未激活",
                if (active) android.graphics.Color.parseColor("#4CAF50")
                else android.graphics.Color.parseColor("#F28B82"))
            addRow("内核版本", System.getProperty("os.version") ?: "-")
            addRow("设备型号", android.os.Build.MODEL ?: "-")
            addRow("系统指纹", android.os.Build.FINGERPRINT ?: "-")
            addRow("SELinux 状态", if (enforced) "强制执行" else "宽容模式")
            addRow("Seccomp 状态", seccomp)
            rootView
        }
    )
}
'''
    if "private fun YuChuanStatusCard" not in s:
        s = s.rstrip() + "\n\n" + status_card + "\n"
    hs_path.write_text(s, encoding="utf-8")
    print("patched " + hs)

# 8. 底栏强制 4 栏：主页 / 超级用户 / 模块 / 设置，隐藏日志（绝不插重复分支）
ms = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MainScreen.kt"
ms_path = root / ms
if ms_path.exists():
    t = ms_path.read_text(encoding="utf-8")
    lines = t.splitlines(keepends=True)
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("Tab.MODULES ->") and "Screen(" not in line and "{" not in line:
            ind = line[: len(line) - len(line.lstrip())]
            out.append(f"{ind}Tab.MODULES -> true\n")
            continue
        if stripped.startswith("Tab.SUPERUSER ->") and "Screen(" not in line and "{" not in line:
            ind = line[: len(line) - len(line.lstrip())]
            out.append(f"{ind}Tab.SUPERUSER -> true\n")
            continue
        if stripped.startswith("Tab.LOG ->") and "Screen(" not in line and "{" not in line:
            ind = line[: len(line) - len(line.lstrip())]
            out.append(f"{ind}Tab.LOG -> false\n")
            continue
        out.append(line)
    t2 = "".join(out)

    if "Tab.LOG ->" not in t2:
        anchor = "                Tab.MODULES -> true\n"
        if anchor in t2:
            t2 = t2.replace(anchor, anchor + "                Tab.LOG -> false\n", 1)

    if "Tab.SUPERUSER ->" not in t2:
        anchor = "                Tab.MODULES -> true\n"
        if anchor in t2:
            t2 = t2.replace(anchor, "                Tab.SUPERUSER -> true\n" + anchor, 1)

    if t2 != t:
        ms_path.write_text(t2, encoding="utf-8")
        print("patched 4 tabs in " + ms)

# 9. 设置页移除更新通道 / 检查更新 / DoH（只清空确认的 @Composable Unit 函数）
ss = "app/apk/src/main/java/com/topjohnwu/magisk/ui/settings/SettingsScreen.kt"
ss_path = root / ss
if ss_path.exists():
    v = ss_path.read_text(encoding="utf-8")
    for fn in (
        "UpdateChannel", "UpdateChannelSection", "UpdateChecker", "CheckUpdate",
        "UpdateItem", "Doh", "DoH", "DohToggle", "DohItem", "DnsOverHttps",
    ):
        v, ok = clear_composable_body(v, fn)
        if ok:
            print(f"cleared composable {fn} in {ss}")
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

# 10. 全局彻底去 Magisk 显示文本
def debrand_xml_text(text):
    def repl(m):
        inner = m.group(0)
        if "http://" in inner or "https://" in inner or "com.topjohnwu" in inner:
            return inner
        return inner.replace("Magisk", "屿川 Nex")
    return re.sub(r"(?<=>)[^<>]+(?=<)", repl, text)

for fp in (root / "app").rglob("strings.xml"):
    if "values" not in fp.parent.name:
        continue
    txt = fp.read_text(encoding="utf-8")
    ns = debrand_xml_text(txt)
    if ns != txt:
        fp.write_text(ns, encoding="utf-8")
        print("debranded strings: " + str(fp.relative_to(root)))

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
            print("debranded kt UI text: " + str(fp.relative_to(root)))

sub("app/core/src/main/java/com/topjohnwu/magisk/core/download/Subject.kt",
    'override val title: String get() = "Magisk-${json.version}(${json.versionCode})"',
    'override val title: String get() = "屿川 Nex-${json.version}(${json.versionCode})"')

# 11. 模块 WebUI（仅存在 webroot/index.html 的模块显示）
webui_kt_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/webui/WebUiActivity.kt"
webui_kt = r'''package com.topjohnwu.magisk.ui.webui

import android.annotation.SuppressLint
import android.app.Activity
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import java.io.File

@Suppress("DEPRECATION", "SetJavaScriptEnabled")
class WebUiActivity : Activity() {

    private lateinit var webView: WebView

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

        val shim = "(function(){" +
            "function exec(cmd,opts,cb){" +
            "if(typeof opts==='function'){cb=opts;opts={};}" +
            "try{var out=window.__yuchuan_bridge.execSync(String(cmd));" +
            "if(typeof cb==='function')cb(0,out,'');" +
            "return Promise.resolve({errno:0,stdout:out,stderr:''});" +
            "}catch(e){" +
            "if(typeof cb==='function')cb(1,'',String(e));" +
            "return Promise.reject(e);" +
            "}}" +
            "window.ksu=window.ksu||{};" +
            "window.ksu.exec=exec;" +
            "window.ksu.execCommand=function(c,cb){return exec(c,{},cb);};" +
            "window.mmrl=window.mmrl||{};" +
            "window.mmrl.exec=exec;" +
            "})();"

        webView.webViewClient = object : WebViewClient() {
            override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                super.onPageStarted(view, url, favicon)
                view?.evaluateJavascript(shim, null)
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                view?.evaluateJavascript(shim, null)
            }
        }

        webView.loadUrl("file://${index.absolutePath}")
        setContentView(webView)
    }

    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }

    inner class Bridge {
        @JavascriptInterface
        fun execSync(cmd: String): String = runSu(cmd)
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
wp = root / webui_kt_rel
wp.parent.mkdir(parents=True, exist_ok=True)
wp.write_text(webui_kt, encoding="utf-8")
print("created WebUiActivity.kt")

manifest_candidates = [
    "app/apk/src/main/AndroidManifest.xml",
    "app/core/src/main/AndroidManifest.xml",
]
act = '''
        <activity
            android:name="com.topjohnwu.magisk.ui.webui.WebUiActivity"
            android:exported="false"
            android:label="WebUI"
            android:theme="@android:style/Theme.DeviceDefault.NoActionBar" />
'''
for rel in manifest_candidates:
    mp = root / rel
    if mp.exists():
        m = mp.read_text(encoding="utf-8")
        if "com.topjohnwu.magisk.ui.webui.WebUiActivity" not in m and "</application>" in m:
            m = m.replace("</application>", act + "    </application>", 1)
            mp.write_text(m, encoding="utf-8")
            print("registered WebUiActivity in " + rel)
            break

# 模块 WebUI 按钮：只在 ModuleCard/ModuleItem 函数内部的按钮行注入，绝不包 Column
webui_helper = '''
@androidx.compose.runtime.Composable
private fun YuChuanWebUiButton(moduleObj: Any?) {
    if (moduleObj == null) return
    val moduleId = try {
        val methods = moduleObj.javaClass.methods
        val direct = methods.firstOrNull { it.name == "getId" && it.parameterTypes.isEmpty() }
            ?.invoke(moduleObj) as? String
        direct ?: run {
            val inner = methods.firstOrNull { it.name == "getModule" && it.parameterTypes.isEmpty() }
                ?.invoke(moduleObj)
            inner?.javaClass?.methods?.firstOrNull { it.name == "getId" && it.parameterTypes.isEmpty() }
                ?.invoke(inner) as? String
        }
    } catch (e: Exception) {
        null
    } ?: return
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val hasWebUiState = androidx.compose.runtime.remember(moduleId) {
        androidx.compose.runtime.mutableStateOf(false)
    }
    androidx.compose.runtime.LaunchedEffect(moduleId) {
        val id = moduleId.replace(Regex("[^A-Za-z0-9._-]"), "")
        if (id.isNotEmpty()) {
            val ok = try {
                val p = ProcessBuilder("su", "-c", "test -f /data/adb/modules/$id/webroot/index.html && echo YES")
                    .redirectErrorStream(true).start()
                val out = p.inputStream.bufferedReader().use { it.readText() }
                p.waitFor()
                out.trim() == "YES"
            } catch (e: Exception) {
                false
            }
            hasWebUiState.value = ok
        }
    }
    if (hasWebUiState.value) {
        androidx.compose.ui.viewinterop.AndroidView(
            factory = { c ->
                android.widget.Button(c).apply {
                    text = "WebUI"
                    setOnClickListener {
                        val intent = android.content.Intent(
                            ctx,
                            com.topjohnwu.magisk.ui.webui.WebUiActivity::class.java
                        ).putExtra("module_id", moduleId)
                        ctx.startActivity(intent)
                    }
                }
            }
        )
    }
}
'''

injected_mod = False
for fp in (root / "app/apk/src/main/java").rglob("*.kt"):
    txt = fp.read_text(encoding="utf-8")
    if "YuChuanWebUiButton" in txt:
        injected_mod = True
        continue
    fm = re.search(r"fun\s+(?:ModuleCard|ModuleItem|LocalModuleCard)\s*\(\s*([A-Za-z_]\w*)\s*:", txt)
    if not fm:
        continue
    var_name = fm.group(1)
    brace_idx = txt.find("{", fm.end())
    if brace_idx == -1:
        continue
    # 在函数体内找卸载/操作按钮锚点
    btn_m = re.search(r"(?m)^([ \t]*)(UninstallButton|ActionButton|ExecuteButton)\s*\(", txt[brace_idx:])
    if not btn_m:
        continue
    abs_pos = brace_idx + btn_m.start()
    ind = btn_m.group(1)
    insert_text = f"{ind}YuChuanWebUiButton({var_name})\n"
    txt = txt[:abs_pos] + insert_text + txt[abs_pos:]
    txt = txt.rstrip() + "\n\n" + webui_helper + "\n"
    fp.write_text(txt, encoding="utf-8")
    injected_mod = True
    print("injected WebUI button into " + str(fp.relative_to(root)))
    break

if not injected_mod:
    print("WARNING: ModuleCard anchor not found, skipped WebUI button safely")

print("All YuChuan Nex patches applied.")