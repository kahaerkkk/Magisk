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

# 4. 资源映射与自适应图标三件套
sub("app/core/src/main/res/values/resources.xml",
    '<drawable name="ic_launcher">@drawable/ic_logo</drawable>',
    '<drawable name="ic_launcher">@drawable/ic_launcher_art</drawable>')

sub("app/core/src/main/res/values/themes.xml",
    '@drawable/ic_magisk_padded', '@drawable/ic_launcher_art')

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
    <foreground android:drawable="@drawable/ic_launcher_art" />
    <monochrome android:drawable="@drawable/ic_launcher_art" />
</adaptive-icon>
'''
for rel in (
    "app/core/src/main/res/drawable-v26/ic_launcher.xml",
    "app/core/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
):
    p = root / rel
    if rel.startswith("app/core/src/main/res/drawable-v26") or p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(launcher, encoding="utf-8")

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

xml_icon_re = re.compile(r"@drawable/ic_(?:logo|magisk)(?:_padded)?(?:_outline)?\b")
for fp in (root / "app/core/src/main/res").rglob("*.xml"):
    if "strings.xml" in fp.name:
        continue
    s = fp.read_text(encoding="utf-8")
    ns = xml_icon_re.sub("@drawable/ic_launcher_art", s)
    if ns != s:
        fp.write_text(ns, encoding="utf-8")

# 6. 全局去 Magisk 文本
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
                ("stringResource(R.string.magisk)", '"屿川 Nex"'),
                ("getString(R.string.magisk)", '"屿川 Nex"'),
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

# 7. 内置 WebUiActivity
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

# 8. 从 Manifest 找原版启动 Activity，改成我们的 KSU 风格主面板
manifest_rel = "app/core/src/main/AndroidManifest.xml"
manifest_path = root / manifest_rel
orig_activity = "com.topjohnwu.magisk.ui.MainActivity"

if manifest_path.exists():
    m = manifest_path.read_text(encoding="utf-8")
    act_re = re.compile(r"<activity\b[^>]*android:name=\"([^\"]+)\"[^>]*>[\s\S]*?</activity>")
    for match in act_re.finditer(m):
        block = match.group(0)
        if "android.intent.action.MAIN" in block and "android.intent.category.LAUNCHER" in block:
            raw_name = match.group(1)
            if raw_name.startswith("."):
                orig_activity = "com.topjohnwu.magisk" + raw_name
            elif not raw_name.startswith("com."):
                orig_activity = "com.topjohnwu.magisk." + raw_name
            else:
                orig_activity = raw_name
            # 去掉原 activity 的 LAUNCHER intent-filter
            cleaned = re.sub(
                r"<intent-filter>[\s\S]*?android\.intent\.action\.MAIN[\s\S]*?android\.intent\.category\.LAUNCHER[\s\S]*?</intent-filter>",
                "",
                block,
                count=1,
            )
            m = m.replace(block, cleaned, 1)
            break

    if "com.topjohnwu.magisk.ui.yuchuan.YuChuanMainActivity" not in m and "</application>" in m:
        launcher_activity = '''
        <activity
            android:name="com.topjohnwu.magisk.ui.yuchuan.YuChuanMainActivity"
            android:exported="true"
            android:label="屿川 Nex"
            android:theme="@android:style/Theme.DeviceDefault.NoActionBar">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
'''
        m = m.replace("</application>", launcher_activity + "    </application>", 1)
    manifest_path.write_text(m, encoding="utf-8")
    print("manifest updated, original activity: " + orig_activity)

# 9. 写入 KSU 风格纯原生面板 YuChuanMainActivity.kt
main_kt_rel = "app/apk/src/main/java/com/topjohnwu/magisk/ui/yuchuan/YuChuanMainActivity.kt"
main_kt = r'''package com.topjohnwu.magisk.ui.yuchuan

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import java.io.File

class YuChuanMainActivity : Activity() {

    private val originalActivity = "__ORIGINAL_ACTIVITY__"
    private var currentTab = 0
    private var contentBox: LinearLayout? = null
    private var bottomBar: LinearLayout? = null
    private var fab: TextView? = null
    private var currentSearch = ""
    private var cachedModules: List<ModInfo> = emptyList()
    private var cachedSu: List<SuInfo> = emptyList()
    private var suLoaded = false
    private var zygiskOn = false
    private var randomNameOn = true

    private val bgMain = Color.parseColor("#0E1013")
    private val cardBg = Color.parseColor("#181A1F")
    private val cardBg2 = Color.parseColor("#1E2024")
    private val textMain = Color.parseColor("#F2F3F5")
    private val textSub = Color.parseColor("#9AA0A6")
    private val textDesc = Color.parseColor("#C4C7CC")
    private val blueAccent = Color.parseColor("#3D7BFF")
    private val blueLight = Color.parseColor("#4CA6FF")
    private val greenAccent = Color.parseColor("#4CAF50")
    private val greenBg = Color.parseColor("#153826")
    private val redAccent = Color.parseColor("#F28B82")
    private val redBg = Color.parseColor("#3B1B1E")
    private val grayBadge = Color.parseColor("#2C3036")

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
        val label: String,
        val pkg: String,
        val policy: Int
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

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = bgMain
        window.navigationBarColor = bgMain

        val rootFrame = FrameLayout(this).apply {
            setBackgroundColor(bgMain)
        }

        val scroll = ScrollView(this).apply {
            isFillViewport = true
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        contentBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(18), dp(16), dp(110))
        }
        scroll.addView(contentBox)
        rootFrame.addView(scroll)

        fab = TextView(this).apply {
            text = "+"
            textSize = 28f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            background = rounded(blueAccent, 28)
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
            background = rounded(Color.parseColor("#1C1F24"), 30, Color.parseColor("#343840"), 1)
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

    private fun rebuildBottomBar() {
        val bar = bottomBar ?: return
        bar.removeAllViews()
        val titles = arrayOf("主页", "超级用户", "模块", "设置")
        val icons = arrayOf("⌂", "#", "🧩", "⚙")
        for (i in titles.indices) {
            val selected = i == currentTab
            val item = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f)
                background = if (selected) rounded(Color.parseColor("#263447"), 22) else null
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
        currentTab = index
        rebuildBottomBar()
        fab?.visibility = if (index == 2) View.VISIBLE else View.GONE
        val box = contentBox ?: return
        box.removeAllViews()
        when (index) {
            0 -> renderHome(box)
            1 -> renderSuperUser(box)
            2 -> renderModules(box)
            3 -> renderSettings(box)
        }
    }

    private fun addTopTitle(parent: LinearLayout, title: String, actionText: String? = null, onAction: (() -> Unit)? = null) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(6), 0, dp(14))
        }
        val tv = TextView(this).apply {
            text = title
            textSize = 25f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(textMain)
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        row.addView(tv)
        if (actionText != null && onAction != null) {
            val btn = TextView(this).apply {
                text = actionText
                textSize = 20f
                setTextColor(textMain)
                setPadding(dp(10), dp(6), dp(4), dp(6))
                setOnClickListener { onAction() }
            }
            row.addView(btn)
        }
        parent.addView(row)
    }

    private fun renderHome(parent: LinearLayout) {
        addTopTitle(parent, "屿川 Nex", "↻") { switchTab(0) }
        val active = isRootActive()
        val pkgInfo = try {
            packageManager.getPackageInfo(packageName, 0)
        } catch (e: Exception) {
            null
        }
        val verName = pkgInfo?.versionName ?: "31100"
        val verCode = if (android.os.Build.VERSION.SDK_INT >= 28) pkgInfo?.longVersionCode ?: 31100L else 31100L

        // 状态大卡片
        val statusCard = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(18), dp(18), dp(14), dp(18))
            background = rounded(if (active) greenBg else redBg, 18)
        }
        val leftCol = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        leftCol.addView(TextView(this).apply {
            text = if (active) "工作中" else "未激活"
            textSize = 21f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(if (active) greenAccent else redAccent)
        })
        leftCol.addView(TextView(this).apply {
            text = "版本：$verName ($verCode)"
            textSize = 13f
            setTextColor(if (active) Color.parseColor("#B8D8C0") else Color.parseColor("#F4B8B5"))
            setPadding(0, dp(6), 0, 0)
        })
        statusCard.addView(leftCol)
        statusCard.addView(TextView(this).apply {
            text = if (active) "✓" else "!"
            textSize = 44f
            setTextColor(if (active) greenAccent else redAccent)
            alpha = 0.85f
        })
        parent.addView(statusCard)

        // 信息卡
        val infoCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, dp(12), 0, 0) }
        }
        addInfoRow(infoCard, "#", "管理器版本", "v$verName ($verCode)")
        addInfoRow(infoCard, "▦", "内核版本", System.getProperty("os.version") ?: "-")
        addInfoRow(infoCard, "▯", "设备型号", android.os.Build.MODEL ?: "-")
        addInfoRow(infoCard, "◎", "系统指纹", android.os.Build.FINGERPRINT ?: "-")
        parent.addView(infoCard)

        // 状态卡
        val secCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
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
            if (mm?.groupValues?.getOrNull(1) == "2") "已启用" else "未启用"
        } catch (e: Exception) {
            "未知"
        }
        addInfoRow(secCard, "🛡", "SELinux 状态", if (selinux) "强制执行" else "宽容模式")
        addInfoRow(secCard, "≡", "Seccomp 状态", seccomp)
        parent.addView(secCard)

        // 保留原版入口（Boot修补/安装/Zygisk等）
        val origCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = rounded(cardBg2, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, dp(12), 0, 0) }
            setOnClickListener { openOriginal() }
        }
        origCard.addView(TextView(this).apply {
            text = "安装 / 修补 Boot 镜像（原版功能）"
            textSize = 15f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        origCard.addView(TextView(this).apply {
            text = "保留 Boot 修补、Zygisk 开关、模块安装与完整高级设置"
            textSize = 12f
            setTextColor(textSub)
            setPadding(0, dp(4), 0, 0)
        })
        parent.addView(origCard)
    }

    private fun addInfoRow(parent: LinearLayout, icon: String, title: String, value: String) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(8), 0, dp(8))
        }
        row.addView(TextView(this).apply {
            text = icon
            textSize = 16f
            setTextColor(textMain)
            width = dp(28)
        })
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        col.addView(TextView(this).apply {
            text = title
            textSize = 14f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        col.addView(TextView(this).apply {
            text = value
            textSize = 12.5f
            setTextColor(textSub)
            setPadding(0, dp(2), 0, 0)
        })
        row.addView(col)
        parent.addView(row)
    }

    private fun addSearchBar(parent: LinearLayout): EditText {
        val et = EditText(this).apply {
            hint = "搜索"
            setHintTextColor(textSub)
            setTextColor(textMain)
            textSize = 14f
            singleLine = true
            inputType = InputType.TYPE_CLASS_TEXT
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = rounded(cardBg2, 22)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(12)) }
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
        parent.addView(et)
        return et
    }

    private fun renderSuperUser(parent: LinearLayout) {
        addTopTitle(parent, "超级用户")
        addSearchBar(parent)

        if (!suLoaded) {
            val loading = TextView(this).apply {
                text = "正在读取超级用户列表..."
                textSize = 13f
                setTextColor(textSub)
                gravity = Gravity.CENTER
                setPadding(0, dp(40), 0, dp(40))
            }
            parent.addView(loading)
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
        val list = cachedSu.filter {
            q.isEmpty() || it.label.lowercase().contains(q) || it.pkg.lowercase().contains(q)
        }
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
                setPadding(dp(14), dp(14), dp(14), dp(14))
                background = rounded(cardBg, 16)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply { setMargins(0, 0, 0, dp(10)) }
            }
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
                text = item.pkg
                textSize = 12f
                setTextColor(textSub)
                setPadding(0, dp(3), 0, 0)
            })
            card.addView(col)
            val badge = TextView(this).apply {
                val root = item.policy == 2
                text = if (root) "ROOT" else "UMOUNT"
                textSize = 11f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(if (root) blueLight else textSub)
                setPadding(dp(8), dp(4), dp(8), dp(4))
                background = rounded(if (root) Color.parseColor("#1E3A6E") else grayBadge, 8)
            }
            card.addView(badge)
            parent.addView(card)
        }
    }

    private fun renderModules(parent: LinearLayout) {
        addTopTitle(parent, "模块", "↻") {
            cachedModules = loadModulesData()
            refreshModuleListOnly()
        }
        addSearchBar(parent)

        if (cachedModules.isEmpty()) {
            Thread {
                cachedModules = loadModulesData()
                runOnUiThread {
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
        val list = cachedModules.filter {
            q.isEmpty() || it.name.lowercase().contains(q) || it.id.lowercase().contains(q)
        }
        if (list.isEmpty()) {
            parent.addView(TextView(this).apply {
                text = "🧩"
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

            val sw = Switch(this).apply {
                isChecked = mod.enabled
                setOnCheckedChangeListener { _, checked ->
                    toggleModule(mod.id, checked)
                }
            }
            topRow.addView(sw)
            card.addView(topRow)

            val btnRow = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(0, dp(10), 0, 0)
            }
            if (mod.hasAction) {
                btnRow.addView(makeSmallBtn("▶ 执行") { runModuleAction(mod.id) })
            }
            if (mod.hasWebUi) {
                btnRow.addView(makeSmallBtn("<> WebUI") { openWebUi(mod.id) })
            }
            val spacer = View(this).apply {
                layoutParams = LinearLayout.LayoutParams(0, 1, 1f)
            }
            btnRow.addView(spacer)
            btnRow.addView(makeSmallBtn("🗑 卸载") { removeModule(mod.id) })
            card.addView(btnRow)
            parent.addView(card)
        }
    }

    private fun makeSmallBtn(label: String, onClick: () -> Unit): TextView {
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

    private fun renderSettings(parent: LinearLayout) {
        addTopTitle(parent, "设置")

        val group1 = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(14)) }
        }
        group1.addView(TextView(this).apply {
            text = "Root / 模块"
            textSize = 13f
            setTextColor(blueLight)
            setPadding(0, dp(4), 0, dp(8))
        })
        addSwitchRow(group1, "Zygisk", "模块化 Zygisk 开关（Magisk 环境生效）", zygiskOn) {
            toggleZygisk(it)
        }
        addSwitchRow(group1, "随机文件名", "随机修补映像和 tar 文件名", randomNameOn) {
            randomNameOn = it
        }
        addSwitchRow(group1, "WebView 调试", "用于调试模块 WebUI", false) {}
        parent.addView(group1)

        val group2 = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = rounded(cardBg, 18)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { setMargins(0, 0, 0, dp(14)) }
        }
        group2.addView(TextView(this).apply {
            text = "高级"
            textSize = 13f
            setTextColor(blueLight)
            setPadding(0, dp(4), 0, dp(8))
        })
        addClickRow(group2, "安装 / 修补 Boot 镜像", "打开原版安装与修补界面") {
            openOriginal()
        }
        addClickRow(group2, "原版完整控制面板", "保留 Zygisk、模块加载、超级用户授权等") {
            openOriginal()
        }
        addClickRow(group2, "发送日志", "查看 / 导出诊断日志") {
            Toast.makeText(this, "日志入口已保留在原版面板", Toast.LENGTH_SHORT).show()
            openOriginal()
        }
        addClickRow(group2, "关于", "屿川 Nex · 包名 $packageName") {
            Toast.makeText(this, "屿川 Nex (基于 Magisk 定制)\n包名：$packageName", Toast.LENGTH_LONG).show()
        }
        parent.addView(group2)
    }

    private fun addSwitchRow(parent: LinearLayout, title: String, sub: String, checked: Boolean, onChange: (Boolean) -> Unit) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(10), 0, dp(10))
        }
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
            text = sub
            textSize = 12f
            setTextColor(textSub)
            setPadding(0, dp(2), 0, 0)
        })
        row.addView(col)
        val sw = Switch(this).apply {
            isChecked = checked
            setOnCheckedChangeListener { _, isChecked -> onChange(isChecked) }
        }
        row.addView(sw)
        parent.addView(row)
    }

    private fun addClickRow(parent: LinearLayout, title: String, sub: String, onClick: () -> Unit) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(11), 0, dp(11))
            setOnClickListener { onClick() }
        }
        row.addView(TextView(this).apply {
            text = title
            textSize = 15f
            setTextColor(textMain)
            setTypeface(typeface, Typeface.BOLD)
        })
        row.addView(TextView(this).apply {
            text = sub
            textSize = 12f
            setTextColor(textSub)
            setPadding(0, dp(2), 0, 0)
        })
        parent.addView(row)
    }

    // ===== 数据与 Root 操作 =====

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

    private fun isRootActive(): Boolean {
        val out = runSu("id")
        return out.contains("uid=0")
    }

    private fun loadSuperUserData() {
        val list = ArrayList<SuInfo>()
        val out = runSu("magisk --sqlite 'SELECT uid, policy FROM policies' 2>/dev/null")
        for (line in out.lines()) {
            val parts = line.split("|")
            if (parts.size >= 2) {
                val uid = parts[0].trim().toIntOrNull() ?: continue
                val policy = parts[1].trim().toIntOrNull() ?: continue
                val pkgs = try {
                    packageManager.getPackagesForUid(uid)
                } catch (e: Exception) {
                    null
                }
                if (pkgs != null && pkgs.isNotEmpty()) {
                    for (pkg in pkgs) {
                        val label = try {
                            val ai = packageManager.getApplicationInfo(pkg, 0)
                            packageManager.getApplicationLabel(ai).toString()
                        } catch (e: Exception) {
                            pkg
                        }
                        list.add(SuInfo(label, pkg, policy))
                    }
                } else {
                    list.add(SuInfo("UID $uid", "uid:$uid", policy))
                }
            }
        }
        cachedSu = list
        suLoaded = true
    }

    private fun loadModulesData(): List<ModInfo> {
        val list = ArrayList<ModInfo>()
        val out = runSu("ls -1 /data/adb/modules 2>/dev/null")
        val ids = out.lines().map { it.trim() }.filter { it.isNotEmpty() }
        for (id in ids) {
            val propOut = runSu("cat /data/adb/modules/$id/module.prop 2>/dev/null")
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
            val disabled = runSu("test -f /data/adb/modules/$id/disable && echo YES || echo NO").trim() == "YES"
            val hasWebUi = runSu("test -f /data/adb/modules/$id/webroot/index.html && echo YES || echo NO").trim() == "YES"
            val hasAction = runSu("test -f /data/adb/modules/$id/action.sh && echo YES || echo NO").trim() == "YES"
            list.add(ModInfo(id, name, version, author, desc, !disabled, hasWebUi, hasAction))
        }
        return list
    }

    private fun toggleModule(id: String, enable: Boolean) {
        Thread {
            if (enable) {
                runSu("rm -f /data/adb/modules/$id/disable")
            } else {
                runSu("touch /data/adb/modules/$id/disable")
            }
            runOnUiThread {
                Toast.makeText(this, "已${if (enable) "启用" else "禁用"}模块，重启后生效", Toast.LENGTH_SHORT).show()
            }
        }.start()
    }

    private fun runModuleAction(id: String) {
        Thread {
            val out = runSu("sh /data/adb/modules/$id/action.sh 2>&1")
            runOnUiThread {
                Toast.makeText(this, out.take(120).ifEmpty { "已执行" }, Toast.LENGTH_SHORT).show()
            }
        }.start()
    }

    private fun removeModule(id: String) {
        Thread {
            runSu("touch /data/adb/modules/$id/disable; touch /data/adb/modules/$id/remove")
            runOnUiThread {
                Toast.makeText(this, "已标记卸载，重启后生效", Toast.LENGTH_SHORT).show()
                cachedModules = cachedModules.filter { it.id != id }
                refreshModuleListOnly()
            }
        }.start()
    }

    private fun openWebUi(moduleId: String) {
        val intent = Intent().setClassName(
            packageName,
            "com.topjohnwu.magisk.ui.webui.WebUiActivity"
        ).putExtra("module_id", moduleId)
        startActivity(intent)
    }

    private fun toggleZygisk(enable: Boolean) {
        zygiskOn = enable
        Thread {
            val v = if (enable) 1 else 0
            runSu("magisk --sqlite \"UPDATE settings SET value=$v WHERE key='zygisk'\" 2>/dev/null")
            runOnUiThread {
                Toast.makeText(this, "Zygisk 已切换，重启后生效", Toast.LENGTH_SHORT).show()
            }
        }.start()
    }

    private fun openOriginal() {
        try {
            val intent = Intent().setClassName(packageName, originalActivity)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            startActivity(intent)
        } catch (e: Exception) {
            Toast.makeText(this, "无法打开原版页面: ${e.message}", Toast.LENGTH_SHORT).show()
        }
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

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 1001 && resultCode == RESULT_OK && data?.data != null) {
            val uri: Uri = data.data!!
            Thread {
                try {
                    val tmp = File(cacheDir, "install_module.zip")
                    contentResolver.openInputStream(uri)?.use { input ->
                        tmp.outputStream().use { output -> input.copyTo(output) }
                    }
                    val out = runSu("magisk --install-module '${tmp.absolutePath}' 2>&1")
                    runOnUiThread {
                        Toast.makeText(this, out.take(120).ifEmpty { "模块已安装，重启生效" }, Toast.LENGTH_LONG).show()
                        cachedModules = loadModulesData()
                        refreshModuleListOnly()
                    }
                } catch (e: Exception) {
                    runOnUiThread {
                        Toast.makeText(this, "安装失败: ${e.message}", Toast.LENGTH_SHORT).show()
                    }
                }
            }.start()
        }
    }
}
'''
main_kt = main_kt.replace("__ORIGINAL_ACTIVITY__", orig_activity)
mp = root / main_kt_rel
mp.parent.mkdir(parents=True, exist_ok=True)
mp.write_text(main_kt, encoding="utf-8")
print("created YuChuanMainActivity.kt")

print("All YuChuan Nex KSU-style panel patches applied.")