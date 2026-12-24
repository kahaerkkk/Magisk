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

# 4. 资源映射与自适应图标三件套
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

# 5. 替换 Kotlin / XML 旧图标引用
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

# 6. HomeScreen.kt：移除通知卡与支持区，保留 AppCard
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

# 7. 隐藏日志 Tab（关键修复：只加在布尔判断锚点后，绝不替换 UI 分支的 Tab.LOG ->）
ms = "app/apk/src/main/java/com/topjohnwu/magisk/ui/MainScreen.kt"
ms_path = root / ms
if ms_path.exists():
    t = ms_path.read_text(encoding="utf-8")
    anchor = "                Tab.MODULES -> Info.env.isActive && LocalModule.loaded()\n"
    if "Tab.LOG -> false" not in t and anchor in t:
        idx = t.index(anchor)
        nearby = t[max(0, idx - 250):idx + 250]
        if "Tab.LOG ->" not in nearby:
            t = t.replace(anchor, anchor + "                Tab.LOG -> false\n", 1)
            ms_path.write_text(t, encoding="utf-8")
            print("patched " + ms)
        else:
            print("skipped Tab.LOG insertion: nearby Tab.LOG branch exists")

# 8. 移除更新设置（保持大括号平衡才删）
ss = "app/apk/src/main/java/com/topjohnwu/magisk/ui/settings/SettingsScreen.kt"
ss_path = root / ss
if ss_path.exists():
    v = ss_path.read_text(encoding="utf-8")
    orig_v = v
    for start_mark, end_mark in (
        ("        // Update Channel\n", "        // DoH Toggle\n"),
        ("        // Update Checker\n", "        // Download Path\n"),
    ):
        if start_mark in v and end_mark in v:
            i = v.index(start_mark)
            j = v.index(end_mark)
            if i < j:
                cand = v[:i] + v[j:]
                if cand.count("{") == orig_v.count("{") and cand.count("}") == orig_v.count("}"):
                    v = cand
    if v != ss_path.read_text(encoding="utf-8"):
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

# 10. 模块 WebUI（加固版，编译零风险）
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
write_file_path = root / webui_kt_rel
write_file_path.parent.mkdir(parents=True, exist_ok=True)
write_file_path.write_text(webui_kt, encoding="utf-8")
print("created WebUiActivity.kt")

# 注册 Activity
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

# 安全注入 ModuleScreen.kt（反射取 id，避免任何 Unresolved reference）
mod_screen_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/module/ModuleScreen.kt"
mod_path = root / mod_screen_rel
if mod_path.exists():
    ms_txt = mod_path.read_text(encoding="utf-8")
    if "YuChuanWebUiButton" not in ms_txt:
        helper = '''
@androidx.compose.runtime.Composable
private fun YuChuanWebUiButton(moduleObj: Any?) {
    if (moduleObj == null) return
    val moduleId = try {
        val m = moduleObj.javaClass.methods.firstOrNull {
            it.name == "getId" && it.parameterTypes.isEmpty()
        }
        m?.invoke(moduleObj) as? String
    } catch (_: Exception) {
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
            } catch (_: Exception) {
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
        blacklist = {"Modifier", "modifier", "state", "uiState", "viewModel", "true", "false", "null"}
        injected = False
        matches = list(re.finditer(r"(?m)^([ \t]*)(ModuleCard|ModuleItem)\s*\(", ms_txt))
        for call_m in matches:
            line_start = call_m.start()
            prev_line_start = ms_txt.rfind("\n", 0, line_start) + 1
            prefix = ms_txt[max(0, prev_line_start - 30):line_start]
            if "fun " in prefix:
                continue
            indent = call_m.group(1)
            open_idx = ms_txt.find("(", call_m.start())
            depth = 0
            close_idx = None
            for idx in range(open_idx, len(ms_txt)):
                if ms_txt[idx] == "(":
                    depth += 1
                elif ms_txt[idx] == ")":
                    depth -= 1
                    if depth == 0:
                        close_idx = idx + 1
                        break
            if not close_idx:
                continue
            end_idx = close_idx
            rest = ms_txt[end_idx:]
            ws_m = re.match(r"\s*\{", rest)
            if ws_m:
                brace_start = end_idx + ws_m.end() - 1
                bdepth = 0
                bclose = None
                for idx in range(brace_start, len(ms_txt)):
                    if ms_txt[idx] == "{":
                        bdepth += 1
                    elif ms_txt[idx] == "}":
                        bdepth -= 1
                        if bdepth == 0:
                            bclose = idx + 1
                            break
                if bclose:
                    end_idx = bclose
            call_text = ms_txt[line_start:end_idx]
            args_text = ms_txt[open_idx+1:close_idx-1]
            var_name = None
            nm = re.search(r"\b(?:module|localModule|item)\s*=\s*([A-Za-z_]\w*)", args_text)
            if nm:
                var_name = nm.group(1)
            else:
                fm = re.match(r"\s*([A-Za-z_]\w*)\s*(?:,|$|\n)", args_text)
                if fm:
                    var_name = fm.group(1)
                elif re.match(r"\s*it\s*(?:,|$|\n)", args_text):
                    prev = ms_txt[max(0, line_start - 500):line_start]
                    lm = re.findall(r"\{[ \t]*([A-Za-z_]\w*)[ \t]*->", prev)
                    if lm:
                        var_name = lm[-1]
            if not var_name or var_name in blacklist:
                continue
            wrapped = (
                f"{indent}androidx.compose.foundation.layout.Column {{\n"
                f"{indent}    YuChuanWebUiButton({var_name})\n"
                f"{indent}    {call_text.lstrip()}\n"
                f"{indent}}}"
            )
            ms_txt = ms_txt[:line_start] + wrapped + ms_txt[end_idx:]
            injected = True
            break
        if injected:
            ms_txt = ms_txt.rstrip() + "\n\n" + helper + "\n"
            mod_path.write_text(ms_txt, encoding="utf-8")
            print(f"patched WebUI button in {mod_screen_rel}")
        else:
            print(f"WARNING: skipped unsafe WebUI injection in {mod_screen_rel}")

print("All YuChuan Nex patches applied.")