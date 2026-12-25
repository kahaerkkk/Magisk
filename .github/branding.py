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

    @Suppress("DEPRECATION")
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
(nex_dir / "WebUiActivity.kt").write_text(webui_kt, encoding="utf-8")

main_kt = r'''package com.yuchuan.nex

import android.app.Activity
import android.app.AlertDialog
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
            text = if (active) "版本：$verLabel" else "点击安装 / 修补 Boot"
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
            if (isRootActive()) {
                runSu("magisk --sqlite \"DELETE FROM policies WHERE uid=$uid\" 2>/dev/null")
                runSu("magisk --sqlite \"INSERT INTO policies (uid, policy) VALUES ($uid, $policy)\" 2>/dev/null")
            }
            suLoaded = false
            runOnUiThread {
                Toast.makeText(this, "策略已更新，重启应用生效", Toast.LENGTH_SHORT).show()
                refreshSuperUserListOnly()
            }
        }.start()
    }

    // ================= 模块 =================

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
        addSwitchRow(group0, "⇩", "检查模块更新", "在应用启动后自动检查是否有最新版", checkModuleUpdates) {
            checkModuleUpdates = it
            saveBool("checkModuleUpdates", it)
            Thread {
                val data = loadModulesData()
                val srcs = if (it) countUpdateSources() else 0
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
                applyConfValue("app_profile", picked)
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
        addValueRow(group2, "✓", "传统 SU 命令支持", "允许通过 /system/bin/su 获取 Root 权限", if (legacySu) "启用（默认）" else "已禁用") {
            legacySu = !legacySu
            saveBool("legacySu", legacySu)
            applyConfSwitch("legacy_su", legacySu)
            Thread {
                val p = runSu("command -v su || ls /system/bin/su 2>/dev/null").trim()
                runOnUiThread {
                    Toast.makeText(this, if (p.isNotEmpty()) "当前 su：$p" else "未检测到 /system/bin/su", Toast.LENGTH_SHORT).show()
                }
            }.start()
            switchTab(3)
        }
        addSwitchRow(group2, "⊘", "卸载模块（内核级）", "在内核给需要的应用卸载模块", unmountModule) {
            unmountModule = it
            saveBool("unmountModule", it)
            applyConfSwitch("unmount_module", it)
        }
        addSwitchRow(group2, "✓", "隐藏 SELinux 修改", "阻止应用检测 SELinux 修改", hideSelinux) {
            hideSelinux = it
            saveBool("hideSelinux", it)
            applyConfSwitch("hide_selinux", it)
        }
        addSwitchRow(group2, "≡", "SU 日志", "将 Root 相关事件记录到 SU 日志文件中", suLog) {
            suLog = it
            saveBool("suLog", it)
            applyConfSwitch("su_log", it)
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
        addSwitchRow(group2, "✓", "限制 Shell 仅可通过 ADB 获取 Root", "授权 Shell 后的额外检查，防止应用提权到 shell 后进一步获取 Root", restrictShell) {
            restrictShell = it
            saveBool("restrictShell", it)
            applyConfSwitch("restrict_shell", it)
        }
        addSwitchRow(group2, "↻", "使用软重启代替重启", "安装、更新或开关模块时使用软重启代替完整重启", softReboot) {
            softReboot = it
            saveBool("softReboot", it)
            applyConfSwitch("soft_reboot", it)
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
        addSwitchRow(group3, "≡", "默认卸载模块", "App Profile 中「卸载模块」的全局默认值", defaultUnmount) {
            defaultUnmount = it
            saveBool("defaultUnmount", it)
            applyConfSwitch("default_unmount", it)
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

    private fun writeNexConf(key: String, value: String): String {
        val cmd = "mkdir -p /data/adb/nex; " +
            "grep -v '^$key=' /data/adb/nex/settings.conf > /data/adb/nex/settings.conf.tmp 2>/dev/null; " +
            "echo '$key=$value' >> /data/adb/nex/settings.conf.tmp; " +
            "mv -f /data/adb/nex/settings.conf.tmp /data/adb/nex/settings.conf; " +
            "grep '^$key=' /data/adb/nex/settings.conf"
        return runSu(cmd).trim()
    }

    private fun applyConfValue(confKey: String, value: String) {
        Thread {
            val receipt = writeNexConf(confKey, value)
            runOnUiThread {
                Toast.makeText(this@NexMainActivity,
                    if (receipt.isNotEmpty()) "已写入：$receipt" else "写入失败（需 Root 权限）",
                    Toast.LENGTH_SHORT).show()
            }
        }.start()
    }

    private fun applyConfSwitch(confKey: String, value: Boolean) {
        applyConfValue(confKey, if (value) "1" else "0")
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

    private fun isRootActive(): Boolean {
        val out = runSu("id")
        return out.contains("uid=0")
    }

    private fun loadSuperUserData() {
        val list = ArrayList<SuInfo>()
        val uidMap = LinkedHashMap<Int, Int>()
        val out = runSu("magisk --sqlite 'SELECT uid, policy FROM policies' 2>/dev/null")
        for (line in out.lines()) {
            val parts = line.split("|")
            if (parts.size >= 2) {
                val uid = parts[0].trim().toIntOrNull() ?: continue
                val policy = parts[1].trim().toIntOrNull() ?: continue
                uidMap[uid] = policy
            }
        }
        for ((uid, policy) in uidMap) {
            val pkgs = try {
                packageManager.getPackagesForUid(uid)
            } catch (e: Exception) {
                null
            }
            if (pkgs != null && pkgs.isNotEmpty()) {
                val first = pkgs[0]
                val ai = try {
                    packageManager.getApplicationInfo(first, 0)
                } catch (e: Exception) {
                    null
                }
                if (!showSystemApps && ai != null && (ai.flags and android.content.pm.ApplicationInfo.FLAG_SYSTEM) != 0) {
                    continue
                }
                val label = try {
                    if (ai != null) packageManager.getApplicationLabel(ai).toString() else first
                } catch (e: Exception) {
                    first
                }
                val inst = try {
                    packageManager.getPackageInfo(first, 0).firstInstallTime
                } catch (e: Exception) {
                    0L
                }
                val upd = try {
                    packageManager.getPackageInfo(first, 0).lastUpdateTime
                } catch (e: Exception) {
                    0L
                }
                list.add(SuInfo(uid, label, first, policy, inst, upd, pkgs.size))
            } else {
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
        val magiskOut = runSu("magisk --install-module '${zipFile.absolutePath}' 2>&1")
        if (magiskOut.contains("Done") || magiskOut.contains("success", true)) {
            return magiskOut
        }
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
            if (modId.isEmpty()) modId = "nex_mod_${System.currentTimeMillis()}"
            val target = "/data/adb/modules_update/$modId"
            runSu("rm -rf '$target' && mkdir -p '$target'")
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
            runSu("cp -rf '${outDir.absolutePath}/.' '$target/' && chmod -R 755 '$target'")
            "已解压模块到 $target，重启生效"
        } catch (e: Exception) {
            "安装失败：${e.message}"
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

    private fun patchBootImage(input: File, output: File): String {
        val nativeDir = File(applicationInfo.nativeLibraryDir)
        val work = File(cacheDir, "boot_patch_work")
        work.deleteRecursively()
        work.mkdirs()

        val bootCopy = File(work, "boot.img")
        input.copyTo(bootCopy, overwrite = true)

        val mb = File(work, "magiskboot")
        if (!copyIfExists(File(nativeDir, "libmagiskboot.so"), mb)) {
            val fallback = File("/data/adb/magisk/magiskboot")
            if (!copyIfExists(fallback, mb)) {
                return "未找到内置 magiskboot 核心"
            }
        }

        val unpackOut = runProc(work, mb.absolutePath, "unpack", "boot.img")
        val ramdisk = File(work, "ramdisk.cpio")
        val hasRamdisk = ramdisk.exists() && ramdisk.length() > 0L

        val magiskInit = File(work, "magiskinit")
        val magiskPolicy = File(work, "magiskpolicy")
        val magiskBin = File(work, "magisk64")
        val magisk32 = File(work, "magisk32")
        val stubApk = File(work, "stub.apk")

        copyIfExists(File(nativeDir, "libmagiskinit.so"), magiskInit)
        copyIfExists(File(nativeDir, "libmagiskpolicy.so"), magiskPolicy)
        if (!copyIfExists(File(nativeDir, "libmagisk64.so"), magiskBin)) {
            copyIfExists(File(nativeDir, "libmagisk.so"), magiskBin)
        }
        copyIfExists(File(nativeDir, "libmagisk32.so"), magisk32)
        if (!copyIfExists(File(nativeDir, "libstub.so"), stubApk)) {
            try {
                assets.open("stub.apk").use { inp ->
                    FileOutputStream(stubApk).use { out -> inp.copyTo(out) }
                }
            } catch (_: Exception) {
            }
        }

        if (!hasRamdisk || !magiskInit.exists() || !magiskBin.exists()) {
            return "该镜像无可用 ramdisk 或缺少 magiskinit / magisk64 核心，简化修补不适用，请用官方修补方案"
        }

        if (hasRamdisk && magiskInit.exists()) {
            runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "mkdir 0755 overlay.d")
            runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "mkdir 0755 overlay.d/sbin")
            runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "add 0755 init magiskinit")
            if (magiskPolicy.exists()) {
                runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "add 0644 overlay.d/sbin/magiskpolicy magiskpolicy")
            }
            if (magiskBin.exists()) {
                runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "add 0644 overlay.d/sbin/magisk64 magisk64")
            }
            if (magisk32.exists()) {
                runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "add 0644 overlay.d/sbin/magisk32 magisk32")
            }
            if (stubApk.exists()) {
                runProc(work, mb.absolutePath, "cpio", "ramdisk.cpio", "add 0644 overlay.d/sbin/stub.apk stub.apk")
            }
        }

        val repackOut = runProc(work, mb.absolutePath, "repack", "boot.img", output.absolutePath)
        if (!output.exists() || output.length() < 1024L) {
            return "修补未生成有效 Boot：\n$unpackOut\n$repackOut"
        }
        return "修补成功"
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
                    runOnUiThread {
                        AlertDialog.Builder(this)
                            .setTitle("模块安装结果")
                            .setMessage(out.ifEmpty { "已提交，重启生效" }.take(600))
                            .setPositiveButton("确定", null)
                            .show()
                        cachedModules = loadModulesData()
                        refreshModuleListOnly()
                    }
                } catch (e: Exception) {
                    runOnUiThread {
                        Toast.makeText(this, "安装失败: ${e.message}", Toast.LENGTH_LONG).show()
                    }
                }
            }.start()
        } else if (requestCode == 2001) {
            Thread {
                try {
                    val bootIn = File(cacheDir, "selected_boot.img")
                    contentResolver.openInputStream(uri)?.use { input ->
                        FileOutputStream(bootIn).use { output -> input.copyTo(output) }
                    }
                    val patchOut = File(cacheDir, "patched_boot.img")
                    patchOut.delete()
                    val log = patchBootImage(bootIn, patchOut)
                    if (!patchOut.exists() || patchOut.length() < 1024L) {
                        runOnUiThread {
                            AlertDialog.Builder(this)
                                .setTitle("修补结果")
                                .setMessage(log)
                                .setPositiveButton("知道了", null)
                                .show()
                        }
                        return@Thread
                    }
                    val ts = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.getDefault()).format(Date())
                    val name = "nex_patched_boot_$ts.img"
                    val exported = exportPatchedBoot(patchOut, name)
                    if (exported.isEmpty()) {
                        runOnUiThread {
                            AlertDialog.Builder(this)
                                .setTitle("导出失败")
                                .setMessage("镜像已生成，但写入 Download 失败，无法刷入。请检查存储权限后重试。")
                                .setPositiveButton("知道了", null)
                                .show()
                        }
                        return@Thread
                    }
                    val hasSu = isRootActive()
                    runOnUiThread {
                        val builder = AlertDialog.Builder(this)
                            .setTitle("修补完成")
                            .setMessage("已输出到：\n$exported\n\n" +
                                if (hasSu) "是否立即自动备份并刷入对应分区？"
                                else "当前未获取 Root，请用 fastboot 或第三方 Recovery 刷入此镜像；刷入重启后即可解锁全部功能。")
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
                        Toast.makeText(this, "修补失败: ${e.message}", Toast.LENGTH_LONG).show()
                    }
                }
            }.start()
        }
    }
}
'''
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

print("All YuChuan Nex release UI patches applied.")
