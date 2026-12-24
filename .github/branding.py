import pathlib
import re

root = pathlib.Path(".")


def read_file(path):
    p = root / path
    if not p.exists():
        return None
    return p.read_text(encoding="utf-8")


def write_file(path, content):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def sub(path, old, new, required=True):
    p = root / path
    if not p.exists():
        if required:
            raise SystemExit(f"file not found: {path}")
        return False
    s = p.read_text(encoding="utf-8")
    if old not in s:
        if new in s:
            return True
        if required:
            raise SystemExit(f"pattern not found: {path} -> {old!r}")
        return False
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print(f"patched {path}")
    return True


def regex_sub(path, pattern, repl, required=False):
    p = root / path
    if not p.exists():
        if required:
            raise SystemExit(f"file not found: {path}")
        return False
    s = p.read_text(encoding="utf-8")
    ns, n = re.subn(pattern, repl, s)
    if n == 0:
        if required:
            raise SystemExit(f"regex not matched: {path} -> {pattern}")
        return False
    if ns != s:
        p.write_text(ns, encoding="utf-8")
        print(f"patched {path}")
    return True


# 1. 图标文件强制校验，缺失直接退出，避免静默编译坏包
art_rel = "app/core/src/main/res/drawable/ic_launcher_art.png"
art = root / art_rel
if not art.exists() or art.stat().st_size == 0:
    raise SystemExit("missing or empty icon file: " + art_rel)

# 2. 基础名称、颜色、更新、主题、资源映射（保留第一轮）
manifest = "app/core/src/main/AndroidManifest.xml"
sub(manifest, 'android:label="Magisk"', 'android:label="屿川 Nex"', required=False)
regex_sub(
    "app/core/src/main/res/values/colors.xml",
    r'(<color\s+name="ic_launcher_background">)#[0-9A-Fa-f]{6}(</color>)',
    r"\g<1>#0B1220\g<2>",
    required=False,
)

config_kt = "app/core/src/main/java/com/topjohnwu/magisk/core/Config.kt"
regex_sub(
    config_kt,
    r"preference\(Key\.CHECK_UPDATES,\s*true\)",
    "preference(Key.CHECK_UPDATES, false)",
    required=False,
)
regex_sub(
    config_kt,
    r"preference\(Key\.CHECK_MODULE_UPDATES,\s*true\)",
    "preference(Key.CHECK_MODULE_UPDATES, false)",
    required=False,
)

resources_xml = "app/core/src/main/res/values/resources.xml"
regex_sub(
    resources_xml,
    r'(<drawable\s+name="ic_launcher">)@drawable/[^<]+(</drawable>)',
    r"\g<1>@drawable/ic_launcher_art\g<2>",
    required=False,
)

theme_kt = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MagiskTheme.kt"
sub(
    theme_kt,
    "Color(0xFF00AF9C)",
    "Color(0xFF3D7BFF)",
    required=False,
)
regex_sub(
    theme_kt,
    r"val\s+isDarkTheme\s*=\s*mode\.isDark\([^)]*\)",
    "val isDarkTheme = true",
    required=False,
)

themes_xml = "app/core/src/main/res/values/themes.xml"
regex_sub(
    themes_xml,
    r"@drawable/ic_magisk_padded",
    "@drawable/ic_launcher_art",
    required=False,
)
regex_sub(
    themes_xml,
    r"@drawable/ic_logo",
    "@drawable/ic_launcher_art",
    required=False,
)

# 3. 自适应图标三件套统一绑定 ic_launcher_art（background/foreground/monochrome）
blank_xml = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <solid android:color="#00000000" />
</shape>
"""
write_file("app/core/src/main/res/drawable/ic_launcher_blank.xml", blank_xml)

adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_art" />
    <foreground android:drawable="@drawable/ic_launcher_art" />
    <monochrome android:drawable="@drawable/ic_launcher_art" />
</adaptive-icon>
"""
write_file("app/core/src/main/res/drawable-v26/ic_launcher.xml", adaptive_xml)
if (root / "app/core/src/main/res/mipmap-anydpi-v26").exists():
    write_file("app/core/src/main/res/mipmap-anydpi-v26/ic_launcher.xml", adaptive_xml)
print("patched adaptive launcher icon")

# 4. 首页 AppCard 内原版 Magisk Logo 替换为自定义图标（不删 AppCard）
ui_kt_files = list((root / "app/apk/src/main/java").rglob("*.kt"))
for fp in ui_kt_files:
    s = fp.read_text(encoding="utf-8")
    ns = s
    for old_draw in (
        "R.drawable.ic_logo",
        "R.drawable.ic_magisk",
        "R.drawable.ic_magisk_padded",
    ):
        ns = ns.replace(old_draw, "R.drawable.ic_launcher_art")
    if ns != s:
        fp.write_text(ns, encoding="utf-8")
        print(f"patched home/app icon ref: {fp.relative_to(root)}")

for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    s = fp.read_text(encoding="utf-8")
    ns = s
    for old_draw in ("@drawable/ic_logo", "@drawable/ic_magisk_padded"):
        ns = ns.replace(old_draw, "@drawable/ic_launcher_art")
    if ns != s:
        fp.write_text(ns, encoding="utf-8")
        print(f"patched res icon ref: {fp.relative_to(root)}")

# 5. 清理首页通知卡、支持开发/捐赠区、关注我们（保留 AppCard 与核心状态卡）
hs_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/home/HomeScreen.kt"
hs_path = root / hs_rel
if hs_path.exists():
    s = hs_path.read_text(encoding="utf-8")

    # 移除通知卡片 NoticeCard
    s = re.sub(
        r"[ \t]*if\s*\(\s*uiState\.isNoticeVisible\s*\)\s*\{[\s\S]*?NoticeCard\([^)]*\)[\s\S]*?\}\s*\n?",
        "",
        s,
        count=1,
    )

    # 移除 Support / Follow 区域：安全匹配 second = { ... }
    def clear_second_block(text):
        m = re.search(r"([ \t]*)second\s*=\s*\{", text)
        if not m:
            return text
        start = m.start()
        brace_start = text.find("{", m.start())
        depth = 0
        i = brace_start
        while i < len(text):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    if end < len(text) and text[end] == ",":
                        end += 1
                    indent = m.group(1)
                    return text[:start] + indent + "second = {}," + text[end:]
            i += 1
        return text

    s = clear_second_block(s)

    # 兜底：移除单独的 SupportSection / Patreon / PayPal 文案块
    if "Patreon" in s or "PayPal" in s:
        s = re.sub(
            r"[ \t]*(?:SupportSection|SupportCard|FollowUs|SupportDialog)\s*\([^)]*\)\s*\n?",
            "",
            s,
        )

    hs_path.write_text(s, encoding="utf-8")
    print(f"patched {hs_rel}")

# 6. 隐藏 Log 标签（MainScreen.kt）
ms_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MainScreen.kt"
ms_path = root / ms_rel
if ms_path.exists():
    t = ms_path.read_text(encoding="utf-8")
    anchor = "                Tab.MODULES -> Info.env.isActive && LocalModule.loaded()\n"
    if "Tab.LOG -> false" not in t and anchor in t:
        t = t.replace(anchor, anchor + "                Tab.LOG -> false\n", 1)
        ms_path.write_text(t, encoding="utf-8")
        print(f"patched {ms_rel}")

# 7. 移除更新设置界面（SettingsScreen.kt，安全索引不崩）
ss_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/settings/SettingsScreen.kt"
ss_path = root / ss_rel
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
    print(f"patched {ss_rel}")

# 8. 全局去硬编码 Magisk 显示文本（仅改可见文案，不动包名/类名/命令/路径）
# 8.1 strings.xml 全语言目录
for fp in (root / "app/core/src/main/res").glob("values*/strings.xml"):
    txt = fp.read_text(encoding="utf-8")
    if "Magisk" in txt:
        txt = txt.replace("Magisk", "屿川 Nex")
        fp.write_text(txt, encoding="utf-8")
        print(f"debranded strings: {fp.relative_to(root)}")

# 8.2 Kotlin 字符串字面量内的显示文本
string_lit_re = re.compile(r'"(?:\\.|[^"\\])*"')

def debrand_kt_strings(text):
    def repl(m):
        lit = m.group(0)
        inner = lit[1:-1]
        # 跳过包名、URL、路径、shell 命令、资源 ID 等
        low = inner.lower()
        if (
            "http://" in low
            or "https://" in low
            or "com.topjohnwu.magisk" in low
            or low.startswith("/")
            or "magiskboot" in low
            or "magiskpolicy" in low
            or "/data/adb/magisk" in low
            or inner.startswith("R.")
        ):
            return lit
        if re.search(r"\bMagisk\b", inner):
            return '"' + inner.replace("Magisk", "屿川 Nex") + '"'
        return lit

    return string_lit_re.sub(repl, text)

for base in ("app/apk/src/main/java", "app/core/src/main/java"):
    for fp in (root / base).rglob("*.kt"):
        txt = fp.read_text(encoding="utf-8")
        ns = debrand_kt_strings(txt)
        if ns != txt:
            fp.write_text(ns, encoding="utf-8")
            print(f"debranded kt display text: {fp.relative_to(root)}")

# 8.3 XML 布局/属性硬编码文案
for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    if "strings.xml" in fp.name:
        continue
    txt = fp.read_text(encoding="utf-8")
    ns = txt
    for attr in ("text", "title", "summary", "hint", "contentDescription"):
        ns = re.sub(
            rf'(android:{attr}=")([^"]*\bMagisk\b[^"]*)(")',
            lambda m: m.group(1) + m.group(2).replace("Magisk", "屿川 Nex") + m.group(3),
            ns,
        )
    if ns != txt:
        fp.write_text(ns, encoding="utf-8")
        print(f"debranded xml attr: {fp.relative_to(root)}")

# 8.4 下载标题等 Subject.kt
sub(
    "app/core/src/main/java/com/topjohnwu/magisk/core/download/Subject.kt",
    'override val title: String get() = "Magisk-${json.version}(${json.versionCode})"',
    'override val title: String get() = "屿川 Nex-${json.version}(${json.versionCode})"',
    required=False,
)

# 9. 新增模块 WebUI 支持（选项1：仅当模块存在 webroot/index.html 才显示入口）
webui_kt_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/webui/WebUiActivity.kt"
webui_kt = r'''package com.topjohnwu.magisk.ui.webui

import android.annotation.SuppressLint
import android.app.Activity
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import java.io.File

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
        @Suppress("DEPRECATION")
        webView.settings.allowFileAccessFromFileURLs = true
        @Suppress("DEPRECATION")
        webView.settings.allowUniversalAccessFromFileURLs = true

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

    @Deprecated("Deprecated in Java")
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
write_file(webui_kt_rel, webui_kt)
print("created WebUiActivity.kt")

# 注册 WebUiActivity 到 AndroidManifest.xml（不引用未定义主题，避免资源错）
manifest_path = root / manifest
if manifest_path.exists():
    m = manifest_path.read_text(encoding="utf-8")
    if "com.topjohnwu.magisk.ui.webui.WebUiActivity" not in m:
        act = '''
        <activity
            android:name="com.topjohnwu.magisk.ui.webui.WebUiActivity"
            android:exported="false"
            android:label="WebUI" />
'''
        if "</application>" in m:
            m = m.replace("</application>", act + "    </application>", 1)
            manifest_path.write_text(m, encoding="utf-8")
            print("registered WebUiActivity in AndroidManifest.xml")

# 模块列表加入 WebUI 入口：仅当模块存在 webroot/index.html 时显示
mod_screen_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/module/ModuleScreen.kt"
mod_path = root / mod_screen_rel
if mod_path.exists():
    ms = mod_path.read_text(encoding="utf-8")
    if "YuChuanWebUiButton" not in ms:
        helper = '''
@androidx.compose.runtime.Composable
private fun YuChuanWebUiButton(moduleId: String) {
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val hasWebUi = androidx.compose.runtime.remember(moduleId) {
        val id = moduleId.replace(Regex("[^A-Za-z0-9._-]"), "")
        if (id.isEmpty()) {
            false
        } else {
            try {
                val p = ProcessBuilder("su", "-c", "test -f /data/adb/modules/$id/webroot/index.html && echo YES")
                    .redirectErrorStream(true).start()
                val out = p.inputStream.bufferedReader().use { it.readText() }
                p.waitFor()
                out.trim() == "YES"
            } catch (_: Exception) {
                false
            }
        }
    }
    if (hasWebUi) {
        androidx.compose.material3.TextButton(
            onClick = {
                val intent = android.content.Intent(
                    ctx,
                    com.topjohnwu.magisk.ui.webui.WebUiActivity::class.java
                ).putExtra("module_id", moduleId)
                ctx.startActivity(intent)
            }
        ) {
            androidx.compose.material3.Text("WebUI")
        }
    }
}
'''
        # 找 module 卡片里的 action/uninstall 按钮锚点注入；优先插在 UninstallButton 前
        injected = False
        id_expr = "module.localModule.id" if "localModule" in ms else "module.id"
        patterns = [
            (r"([ \t]*)(UninstallButton\s*\()", rf"\1YuChuanWebUiButton({id_expr})\n\1\2"),
            (r"([ \t]*)(ActionButton\s*\()", rf"\1YuChuanWebUiButton({id_expr})\n\1\2"),
            (r"([ \t]*)(onUninstall\s*=)", rf"\1YuChuanWebUiButton({id_expr})\n\1\2"),
        ]
        for pat, rep in patterns:
            ns, n = re.subn(pat, rep, ms, count=1)
            if n > 0:
                ms = ns
                injected = True
                break
        if injected:
            ms = ms.rstrip() + "\n\n" + helper + "\n"
            mod_path.write_text(ms, encoding="utf-8")
            print(f"patched WebUI entry in {mod_screen_rel}")
        else:
            print(f"WARNING: could not find module card button anchor in {mod_screen_rel}")
    else:
        print("WebUI entry already patched")

print("All YuChuan Nex patches applied.")