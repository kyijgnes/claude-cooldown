package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.os.SystemClock
import android.view.MotionEvent
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.kyijgnes.cooldown.play.PlayRulesTest
import com.kyijgnes.cooldown.play.PlayStage
import com.kyijgnes.cooldown.play.PlayStore
import com.kyijgnes.cooldown.play.PlayWords
import com.kyijgnes.cooldown.play.Yard
import com.kyijgnes.cooldown.wallpaper.Buddy
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSystemClock
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.time.Duration
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlin.math.abs

/**
 * 캐릭터 화면과 첫 화면의 놀이: 진짜 화면(`BuddyActivity`·`ClaudiView`)에 진짜 손가락 입력(`MotionEvent`)을 창 맨 위에서부터 준다.
 * 설계 6절의 손가락 표가 화면에서도 다 되는지, 스크롤이 손가락을 안 가져가는지, 열린 옷장이 놀이터 안에 드는지 본다.
 *
 * 그림은 시험이 스스로 그린다. 미리보기는 `build/미리보기/놀이화면_*.png`.
 * `COOLDOWN_PHONE_PACK=<zip>` 이면 그 팩으로도 같은 장면을 그린다(`놀이화면_실제_*.png`, 그림은 build 에만 남는다).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = PlayScreenPreviewTest.PHONE)
class PlayScreenPreviewTest {
    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }

    @Before
    fun clean() {
        BuddyPack.root(ctx).deleteRecursively()
        for (p in listOf("buddy", "play", "sense")) ctx.getSharedPreferences(p, 0).edit().clear().commit()
        BuddyStageView.hiddenAt = 0L
    }

    // ---------------------------------------------------------------- 시험 팩: 사례의 놀이 자료에 그림을 그려 넣는다
    private fun png(w: Int, h: Int, paint: (Canvas, Paint) -> Unit): ByteArray {
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        paint(Canvas(bmp), Paint(Paint.ANTI_ALIAS_FLAG))
        return ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
    }

    private fun Paint.ink(color: Int, wide: Float = 0f) = apply {
        this.color = color
        style = if (wide > 0) Paint.Style.STROKE else Paint.Style.FILL
        strokeWidth = wide
    }

    private fun hue(name: String) = Color.HSVToColor(floatArrayOf(((name.hashCode() % 360) + 360) % 360f, 0.45f, 0.95f))

    /** 그림 하나의 크기와 내용. `path` 는 자료에서 그 그림이 적힌 자리. */
    private fun pic(path: List<String>): Pair<Pair<Int, Int>, (Canvas, Paint) -> Unit> = when {
        "옷장" in path -> closet("닫힘" !in path, "서랍" in path)
        "비" in path -> rain(path)
        "물건" in path && "구실" !in path -> thing(path[path.indexOf("물건") + 1])
        else -> body(path.getOrNull(path.indexOf("차림") + 1)?.takeIf { "차림" in path })
    }

    private fun body(outfit: String?) = (90 to 120) to { c: Canvas, p: Paint ->
        c.drawOval(6f, 6f, 84f, 118f, p.ink(outfit?.let { hue(it) } ?: Color.WHITE))
        c.drawOval(6f, 6f, 84f, 118f, p.ink(LINE, 5f))
        for (x in floatArrayOf(46f, 70f)) c.drawCircle(x, 48f, 5f, p.ink(LINE))      // 오른쪽을 본다
    }

    private fun thing(name: String) = (96 to 96) to { c: Canvas, p: Paint ->
        val shirt = Path().apply {
            moveTo(31f, 6f); lineTo(65f, 6f); lineTo(91f, 34f); lineTo(76f, 49f); lineTo(71f, 44f); lineTo(71f, 92f)
            lineTo(25f, 92f); lineTo(25f, 44f); lineTo(20f, 49f); lineTo(5f, 34f); close()
        }
        val cloth = PlayRulesTest.play("놀이").outfits.values.any { it.item == name }
        for (q in listOf(p.ink(hue(name)), Paint(p).ink(LINE, 6f))) if (cloth) c.drawPath(shirt, q) else c.drawOval(4f, 4f, 92f, 92f, q)
    }

    private fun closet(open: Boolean, pulled: Boolean) = (if (open) 741 to 510 else 360 to 414) to { c: Canvas, p: Paint ->
        val w = if (open) 741f else 360f
        val h = if (open) 510f else 414f
        c.drawRoundRect(6f, 6f, w - 6, h - 6, 20f, 20f, p.ink(0xffc98f5a.toInt()))
        if (open) c.drawRect(50f, 40f, 628f, 396f, p.ink(0xff7a4f2e.toInt()))
        c.drawRoundRect(6f, 6f, w - 6, h - 6, 20f, 20f, p.ink(LINE, 10f))
        if (!open) c.drawLine(w / 2, 6f, w / 2, h - 6, p)
        else c.drawRect(57f, 408f, 621f, 490f, p.ink(if (pulled) 0xff5a3920.toInt() else 0xffe0ad78.toInt()))
    }

    private fun rain(path: List<String>): Pair<Pair<Int, Int>, (Canvas, Paint) -> Unit> {
        val color = if ("어두운 바" in path) 0xffa9d4f5.toInt() else 0xff4b8fc9.toInt()
        return when {
            "웅덩이" in path -> (41 to 14) to { c, p -> c.drawOval(0f, 1f, 41f, 13f, p.ink(0xff8cc4ee.toInt())) }
            "물방울" in path -> (186 to 9) to { c, p -> for (x in 4 until 186 step 14) c.drawLine(x.toFloat(), 8f, x + 3f, 4f, p.ink(color, 2f)) }
            else -> (274 to 154) to { c, p -> for (k in 0 until 45) (k * 53 % 77).let { y ->
                for (r in -1..1) c.drawLine(k * 6f + 3, y + r * 77f, k * 6f + 3, y + r * 77f + 24, p.ink(color, 2f)) } }
        }
    }

    private fun pack(): ByteArray {
        val ch = JSONObject(PlayRulesTest.character("놀이").toString()).put("이름", NAME).put("폴더", "c0")
        ch.getJSONObject("놀이").getJSONObject("옷장").apply {
            put("키", 45).put("열림 키", 150)
            put("자리", JSONObject().apply {
                val spots = listOf(155 to 282, 339 to 282, 523 to 282, 140 to 396, 273 to 396, 405 to 396, 538 to 396)
                listOf("곰 옷", "우비", "갓", "왕관", "날개", "찐빵 옷", "겹빵 옷").forEachIndexed { i, n ->
                    put(n, JSONArray(listOf(spots[i].first, spots[i].second, if (i < 3) 165 else 92))) }
            })
            getJSONObject("서랍").put("누르는 곳", JSONArray(listOf(57, 408, 564, 82)))
                .put("칸", JSONArray(List(6) { JSONArray(listOf(124 + 86 * it, 484, 54)) }))
        }
        val files = LinkedHashMap<String, ByteArray>()
        val sizes = HashMap<String, Pair<Int, Int>>()
        fun walk(v: Any?, path: List<String>) {
            if (v is JSONArray) for (i in 0 until v.length()) walk(v.get(i), path)
            if (v !is JSONObject) return
            (v.opt("그림") as? String)?.let { name ->
                val size = sizes.getOrPut(name) { pic(path).let { (s, draw) -> files[name] = png(s.first, s.second, draw); s } }
                v.put("폭", size.first).put("높이", size.second)
            }
            for (k in v.keys().asSequence().toList()) if (k != "조합") walk(v.get(k), path + k)
        }
        walk(ch, emptyList())
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { z ->
            fun put(name: String, b: ByteArray) { z.putNextEntry(ZipEntry(name)); z.write(b); z.closeEntry() }
            put("폰팩.json", JSONObject().put("형식", 1).put("캐릭터", JSONArray(listOf(ch))).toString().toByteArray())
            for ((n, b) in files) put(n, b)
        }
        return bytes.toByteArray()
    }

    private fun import() {
        BuddyPack.importStream(ctx, ByteArrayInputStream(made ?: pack().also { made = it }))
        BuddyPack.setActive(ctx, NAME)
        BuddyPack.root(ctx).walk().filter { it.extension == "webp" && it.length() < 20_000 }.forEach { Buddy.Sheets.get(it, 999) }   // 일꾼을 안 기다리게
    }

    // ---------------------------------------------------------------- 화면 한 대
    private fun wait33() = ShadowSystemClock.advanceBy(Duration.ofMillis(33))

    /** 캐릭터 화면을 폰 크기로 띄우고 손가락 하나로 논다. 자리는 무대의 칸으로 준다. `h` 가 낮으면 스크롤이 생긴다. */
    private inner class Screen(h: Int = ctx.resources.displayMetrics.heightPixels, private val slow: Boolean = false) {
        val control = Robolectric.buildActivity(BuddyActivity::class.java).setup()
        val a: BuddyActivity = control.get()
        val root: View = a.window.decorView
        val view: BuddyStageView = a.findViewById(R.id.stage)
        val scroll: ScrollView = a.findViewById(R.id.scroll)
        val roles = ArrayList<String>()
        val acts = ArrayList<String>()
        var taps = 0
        private var downAt = 0L

        init {
            val w = ctx.resources.displayMetrics.widthPixels
            root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY))
            root.layout(0, 0, w, h)
            view.onTap = { taps++ }
            view.draw(Canvas(Bitmap.createBitmap(8, 8, Bitmap.Config.ARGB_8888)))
            frame()
        }

        val stage: PlayStage get() = view.play.stage!!
        val look get() = stage.look()
        val outfit get() = look.state.outfit

        fun frame(n: Int = 1) = repeat(n) {
            wait33()
            if (slow) Thread.sleep(4)
            view.stepForPreview(1)
            val l = look
            if (l.shown && roles.lastOrNull() != l.role) roles += l.role
            if (l.act.isNotEmpty() && acts.lastOrNull() != l.act) acts += l.act
        }

        fun sec(s: Double) = frame((s * 1000 / 33).toInt() + 1)

        fun until(why: String, sec: Double = 20.0, ok: () -> Boolean) {
            var n = (sec * 1000 / 33).toInt()
            while (!ok()) {
                if (n-- <= 0) fail("$why · 한 일 $acts · 걸음 $roles · ${look.state} (${look.x}, ${look.y}) ${look.things}")
                frame()
            }
        }

        fun rest() = until("놓아준다", 60.0) { !look.hold && look.act.isEmpty() }

        private fun send(action: Int, x: Float, y: Float) {
            val at = IntArray(2).also { view.getLocationInWindow(it) }
            val now = SystemClock.uptimeMillis()
            if (action == MotionEvent.ACTION_DOWN) downAt = now
            val e = MotionEvent.obtain(downAt, now, action, at[0] + view.cx() + x * view.u, at[1] + view.cy() + y * view.u, 0)
            root.dispatchTouchEvent(e)
            e.recycle()
        }

        fun down(x: Float, y: Float) = send(MotionEvent.ACTION_DOWN, x, y)
        fun move(x: Float, y: Float) = send(MotionEvent.ACTION_MOVE, x, y)
        fun up(x: Float, y: Float) { send(MotionEvent.ACTION_UP, x, y); frame() }

        fun tap(x: Float, y: Float) { down(x, y); frame(2); up(x, y) }
        fun tap(b: Yard.Box) = tap(b.cx, b.cy)
        fun tapBody() = tap(look.x, look.y - 9f)

        /** 천천히 끌고 가서 멈춘다. 떼지는 않는다. */
        fun drag(x0: Float, y0: Float, x: Float, y: Float, frames: Int = 15) {
            down(x0, y0)
            for (i in 1..frames) { frame(); move(x0 + (x - x0) * i / frames, y0 + (y - y0) * i / frames) }
            frame(6)
            move(x, y)
        }

        fun box(name: String) = look.things.getValue(name)
        fun carry(name: String, x: Float, y: Float) = box(name).let { drag(it.cx, it.cy, x, y) }
        fun carryBody(x: Float, y: Float) = drag(look.x, look.y - 6f, x, y)
        fun place(name: String, x: Float = -16f) { stage.place(name, x); sec(0.7) }
        fun wear(outfit: String) { PlayStore(ctx, BuddyPack.active(ctx)!!).setOutfit(outfit, 500.0); frame(3) }

        val edge get() = view.width / 2f / view.u

        fun closetOut() { carryBody(edge, 2f); up(edge, 2f); until("옷장이 다 올라온다", 5.0) { look.closet.on && look.closet.p >= 1f && look.act.isEmpty() } }
        fun openCloset() { closetOut(); sec(1.5); tap(look.shut); until("열린다", 3.0) { look.opened != null }; sec(1.0) }

        fun shot(): Bitmap {
            val box = a.findViewById<View>(R.id.stage_box)
            return Bitmap.createBitmap(box.width, box.height, Bitmap.Config.ARGB_8888).also { box.draw(Canvas(it)) }
        }

        fun full(): Bitmap = Bitmap.createBitmap(root.width, root.height, Bitmap.Config.ARGB_8888).also { root.draw(Canvas(it)) }
    }

    private fun screen(h: Int? = null): Screen { import(); return if (h == null) Screen() else Screen(h) }

    // ---------------------------------------------------------------- 6절 손가락 표: 물건
    @Test
    fun `물건을 톡 하면 걸어와 먹고 새로고침은 안 건다`() {
        val s = screen()
        s.place("사과")
        s.tap(s.box("사과"))
        s.until("먹는다") { "먹음" in s.roles }
        assertEquals(PlayWords.GIVE, s.acts.last())
        assertEquals("물건 톡은 새로고침이 아니다", 0, s.taps)
        s.rest()
        s.tapBody()
        assertEquals("캐릭터 톡은 새로고침이다", 1, s.taps)
    }

    /** 낮은 창(스크롤이 생김)에서 물건을 위아래로 끈다. 빈 곳을 끌면 스크롤이 된다. */
    @Test
    fun `물건을 끄는 동안 스크롤이 손가락을 안 가져간다`() {
        val s = screen(1500)
        assertTrue("이 창은 스크롤이 된다", s.scroll.canScrollVertically(1))
        s.place("책")
        s.carry("책", -14f, -24f)
        assertEquals("책", s.look.hands)
        assertTrue("손끝 바로 위에 뜬다", abs(s.box("책").b - (-24f - 1f)) < 0.1f && abs(s.box("책").cx + 14f) < 0.1f)
        assertEquals(0, s.scroll.scrollY)
        s.up(-14f, -24f)
        s.until("떨어져 놓인다", 6.0) { PlayWords.PUT in s.acts }
        // 옷장의 옷과 캐릭터도 마찬가지
        s.rest()
        s.carryBody(0f, -20f)
        assertEquals(0, s.scroll.scrollY)
        s.up(0f, -20f)
        s.sec(3.0)
        s.drag(20f, 3f, 20f, -30f)
        assertTrue("빈 곳을 끌면 화면이 밀린다", s.scroll.scrollY > 0)
        s.up(20f, -30f)
    }

    @Test
    fun `캐릭터에 놓으면 주기 다른 물건에 놓으면 물건끼리`() {
        val s = screen()
        s.place("사과")
        s.carry("사과", s.look.x, -2f)
        s.up(s.look.x, -2f)
        s.until("준다") { PlayWords.GIVE in s.acts }
        s.rest()
        s.place("새싹", -24f)
        s.place("비구름", -10f)
        s.carry("비구름", s.box("새싹").cx, s.box("새싹").t)
        s.up(s.box("새싹").cx, s.box("새싹").t)
        s.until("물건끼리") { PlayWords.MIX in s.acts }
    }

    @Test
    fun `머리 위에 들고 있으면 조른다`() {
        val s = screen()
        s.place("책")
        s.carry("책", s.look.x, -10f)
        for (i in 0 until 60) { s.move(s.look.x, s.look.y - 14f); s.frame() }
        assertTrue("${s.acts}", PlayWords.OVERHEAD in s.acts)
        s.up(s.look.x, s.look.y - 14f)
    }

    @Test
    fun `빠르게 놓으면 던져져 놀이터 안에 선다`() {
        val s = screen()
        s.place("사과", 0f)
        val b = s.box("사과")
        s.drag(b.cx, b.cy, 20f, -20f)
        for (i in 1..4) { wait33(); s.move(20f - 12 * i, -20f - i) }
        s.up(-28f, -24f)
        s.until("던져졌다", 4.0) { PlayWords.THROWN in s.acts }
        s.until("먹거나 선다", 10.0) { s.look.things["사과"].let { it == null || abs(it.b - PlayStage.FLOOR) < 0.1f } }
        s.look.things["사과"]?.let { assertTrue(it.l >= -s.edge && it.r <= s.edge) }
    }

    @Test
    fun `탈 것을 잡고 흔들면 비가 오고 젖은 캐릭터를 끌며 흔들면 마른다`() {
        val s = screen()
        s.place("구름")
        s.carry("구름", -14f, -14f)
        for (i in 0 until 40) { wait33(); s.move(-14f + (if (i % 4 < 2) 8f else -8f), -14f); s.view.stepForPreview(1); if (s.look.state.rain) break }
        s.up(-14f, -14f)
        s.until("비가 온다", 10.0) { s.look.raining }
        s.until("젖는다", 10.0) { s.look.state.wet > 0 }
        s.until("그친다", 40.0) { !s.look.state.rain && !s.look.hold }
        if (s.look.state.wet <= 0) return                                  // 그사이 다 말랐다
        s.carryBody(0f, -10f)
        for (i in 0 until 60) { wait33(); s.move(if (i % 6 < 3) 12f else -12f, -10f); s.view.stepForPreview(1) }
        assertTrue("마른다", s.look.state.wet <= 0)
        s.up(0f, -10f)
    }

    @Test
    fun `손가락을 둘 대도 처음 손가락만 본다`() {
        val s = screen()
        s.place("책")
        s.carry("책", -14f, -20f)
        val at = IntArray(2).also { s.view.getLocationInWindow(it) }
        fun send(action: Int, vararg xy: Pair<Float, Float>) {
            val n = xy.size
            val props = Array(n) { i -> MotionEvent.PointerProperties().apply { id = i } }
            val pts = Array(n) { i -> MotionEvent.PointerCoords().apply { x = at[0] + s.view.cx() + xy[i].first * s.view.u; y = at[1] + s.view.cy() + xy[i].second * s.view.u } }
            val now = SystemClock.uptimeMillis()
            val e = MotionEvent.obtain(now - 500, now, action, n, props, pts, 0, 0, 1f, 1f, 0, 0, 0, 0)
            s.root.dispatchTouchEvent(e)
            e.recycle()
        }
        val second = 1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT
        send(MotionEvent.ACTION_POINTER_DOWN or second, -14f to -20f, 25f to -5f)
        s.frame()
        assertEquals("책", s.look.hands)
        send(MotionEvent.ACTION_POINTER_UP, -14f to -20f, 25f to -5f)       // 처음 손가락을 뗐다
        s.frame()
        assertEquals("놓였다", "", s.look.hands)
        val x = s.box("책").cx
        send(MotionEvent.ACTION_MOVE, 25f to -5f)
        s.frame()
        assertTrue("남은 손가락으로 안 튄다", abs(s.box("책").cx - x) < 6f)
        send(MotionEvent.ACTION_UP, 25f to -5f)
        s.sec(1.0)
        assertEquals("안 건다", 0, s.taps)
    }

    // ---------------------------------------------------------------- 6절 손가락 표: 캐릭터
    @Test
    fun `캐릭터를 물건 위에 놓으면 올라타고 높이서 놓거나 던지면 떠서 내려온다`() {
        val s = screen()
        s.place("구름")
        val b = s.box("구름")
        s.carryBody(b.cx, b.t)
        s.up(b.cx, b.t)
        s.until("올라탄다") { PlayWords.MOUNT in s.acts }
        s.wear("날개")
        s.carryBody(0f, -20f)
        s.up(0f, -20f)
        s.until("떨어뜨림") { PlayWords.DROP in s.acts }
        s.carryBody(-10f, -14f)
        for (i in 1..4) { wait33(); s.move(-10f + 5 * i, -14f - i) }
        s.up(12f, -18f)
        s.until("날림", 6.0) { PlayWords.FLING in s.acts }
    }

    @Test
    fun `파먹는 차림은 톡마다 한 입이고 꾹 누르면 벗는데 새로고침은 안 건다`() {
        val s = screen()
        s.wear("겹빵")
        s.tapBody()
        s.until("한 입") { s.look.state.stage == "1" }
        assertEquals("먹는 톡도 새로고침이다", 1, s.taps)
        s.rest()
        s.down(s.look.x, s.look.y - 6f)
        s.sec(1.4)
        s.up(s.look.x, s.look.y - 6f)
        s.until("벗는다", 6.0) { s.outfit.isEmpty() }
        assertEquals("꾹 눌러 벗긴 것은 톡이 아니다", 1, s.taps)
    }

    @Test
    fun `옷장을 꺼내 열고 입고 벗고 서랍을 열고 닫는다`() {
        val s = screen()
        s.openCloset()
        val o = s.look.opened!!
        val names = s.stage.play.outfits.keys.toList()
        s.tap(o.slots[names.indexOf("우비")])
        s.until("입는다", 8.0) { s.outfit == "우비" }
        s.until("끝", 8.0) { s.look.act.isEmpty() }
        s.drag(o.slots[names.indexOf("갓")].cx, o.slots[names.indexOf("갓")].cy, s.look.x, 0f)
        s.up(s.look.x, 0f)
        s.until("끌어다 줘도 입는다", 8.0) { s.outfit == "갓" }
        s.until("끝", 8.0) { s.look.act.isEmpty() }
        s.tap(o.slots[names.indexOf("갓")])
        s.until("입은 옷 자리는 벗기", 8.0) { s.outfit.isEmpty() }
        s.until("끝", 8.0) { s.look.act.isEmpty() }
        s.tap(o.drawer!!)
        assertEquals(6, s.look.goods.size)
        s.tap(s.look.goods[3].second)
        assertEquals("서랍 속 물건이 나온다", 5, s.look.goods.size)
        s.tap(o.closeMark())
        s.until("× 로 닫는다", 3.0) { s.look.opened == null }
        assertEquals(0, s.taps)
    }

    @Test
    fun `왼쪽 끝에 놓으면 물건이 나온다`() {
        val s = screen()
        val had = s.look.things.size
        s.carryBody(-s.edge, 2f)
        s.up(-s.edge, 2f)
        assertEquals(had + 1, s.look.things.size)
    }

    @Test
    fun `놀이 중에 칩을 눌러도 그 놀이를 보여 준다`() {
        val s = screen()
        s.place("그루터기")
        s.tap(s.box("그루터기"))
        s.until("앉는다") { s.look.role == "앉음" }
        fun chip(p: String) = s.a.findViewById<LinearLayout>(R.id.plays).findViewWithTag<TextView>(p).performClick()
        chip("던지기")
        assertFalse("무대가 놓아준다", s.look.hold)
        s.frame(3)
        assertTrue("날아간다", s.view.mascot.phoneDebug().flying)
        s.sec(8.0)
        s.place("책", -20f)
        chip("쓸기")
        s.frame(3)
        assertTrue(BuddyPack.played(ctx).isEmpty() || "쓸기" !in BuddyPack.played(ctx))
    }

    // ---------------------------------------------------------------- 숨기 · 캐릭터 바꾸기
    @Test
    fun `화면을 나갔다 오면 마당은 비고 차림은 남는다`() {
        val s = screen()
        s.wear("우비")
        s.place("책")
        s.carry("책", -14f, -20f)
        s.control.pause()
        assertTrue(s.look.things.isEmpty() && s.look.hands.isEmpty())
        s.control.resume()
        s.frame(2)
        s.move(0f, -30f)
        s.up(0f, -30f)
        assertEquals("우비", s.outfit)
        s.until("새 물건이 1초 반 뒤에 나온다", 8.0) { s.look.things.isNotEmpty() }
    }

    @Test
    fun `클로디와 놀이 없는 캐릭터에는 무대가 없다`() {
        val a = Robolectric.buildActivity(BuddyActivity::class.java).setup().get()
        val v = a.findViewById<BuddyStageView>(R.id.stage)
        v.stepForPreview(3)
        assertNull(v.play.stage)
        import()
        BuddyPack.sync(ctx, v.mascot)
        v.stepForPreview(1)
        assertTrue(v.play.stage != null)
        BuddyPack.remove(ctx, NAME)
        BuddyPack.sync(ctx, v.mascot)
        v.stepForPreview(1)
        assertNull("빼면 무대도 떨어진다", v.play.stage)
        assertNull(v.mascot.onPlayTap)
    }

    // ---------------------------------------------------------------- 옷장이 놀이터 안에
    private fun fits() {
        val s = screen()
        s.openCloset()
        val o = s.look.opened!!
        val f = PlayStage.fieldOf(s.view.cx(), s.view.cy(), s.view.u, s.view.width.toFloat(), s.view.height.toFloat()).box
        fun inside(why: String, b: Yard.Box) =
            assertTrue("$why ${b.l},${b.t},${b.r},${b.b} ⊄ ${f.l},${f.t},${f.r},${f.b}", b.l >= f.l - 0.01f && b.t >= f.t - 0.01f && b.r <= f.r + 0.01f && b.b <= f.b + 0.01f)
        inside("열린 장", o.box)
        s.tap(o.drawer!!)
        inside("서랍", o.pulledBox)
        o.slots.forEach { inside("옷", it) }
        s.look.goods.forEach { inside("물건 ${it.first}", it.second) }
        assertTrue("장이 놀이터에 비해 너무 작지 않다", o.box.h > f.h * 0.5f)
        s.sec(4.0)
        val (x, y) = s.look.x to s.look.y
        assertTrue("캐릭터도 안", x - 5f >= f.l - 0.01f)
        assertTrue("옷장이 캐릭터를 안 가린다: $x ${o.box}", o.box.b <= y - 12f || o.box.l >= x + 4f)
    }

    @Test
    fun `열린 옷장이 360dp 놀이터 안에 든다`() = fits()

    @Test
    @Config(qualifiers = MIDDLE)
    fun `열린 옷장이 412dp 놀이터 안에 든다`() = fits()

    @Test
    @Config(qualifiers = "w500dp-h900dp-xhdpi")
    fun `열린 옷장이 500dp 놀이터 안에 든다`() = fits()

    @Test
    @Config(qualifiers = "w540dp-h900dp-xhdpi")
    fun `열린 옷장이 540dp 놀이터 안에 든다`() = fits()

    @Test
    @Config(qualifiers = WIDE)
    fun `열린 옷장이 넓은 화면 놀이터 안에 든다`() = fits()

    // ---------------------------------------------------------------- 첫 화면: 차림만
    private fun home(w: Int = (ctx.resources.displayMetrics.widthPixels - 40 * ctx.resources.displayMetrics.density).toInt()) = ClaudiView(ctx).apply {
        val h = (96 * resources.displayMetrics.density).toInt()
        measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY))
        layout(0, 0, w, h)
        resume()
        BuddyPack.sync(ctx, mascot)
    }

    private fun ClaudiView.go(sec: Double) = repeat((sec * 1000 / 33).toInt()) { wait33(); stepForPreview(1) }

    @Test
    fun `첫 화면은 차림만이고 물건과 옷장이 안 나온다`() {
        import()
        val v = home()
        v.go(1.0)
        val stage = v.play.stage!!
        repeat(4) { v.go(15.0); assertTrue(stage.look().things.isEmpty() && !stage.look().closet.seen) }
        PlayStore(ctx, NAME).setOutfit("겹빵", 500.0)
        BuddyPack.sync(ctx, v.mascot)
        v.go(1.0)
        assertEquals("겹빵", stage.look().state.outfit)
        var taps = 0
        v.onTap = { taps++ }
        val at = v.mascot.playSpot()
        fun send(action: Int, down: Long) = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, at[0] + stage.look().x * at[2], at[1], 0)
            .let { e -> v.dispatchTouchEvent(e).also { e.recycle() } }
        var t = SystemClock.uptimeMillis()
        assertTrue(send(MotionEvent.ACTION_DOWN, t)); v.go(0.1); send(MotionEvent.ACTION_UP, t)
        v.go(4.0)
        assertEquals("누르면 파먹는다", "1", stage.look().state.stage)
        assertEquals(1, taps)
        t = SystemClock.uptimeMillis()
        send(MotionEvent.ACTION_DOWN, t); v.go(1.5); send(MotionEvent.ACTION_UP, t)
        v.go(4.0)
        assertEquals("꾹 누르면 벗는다", "", stage.look().state.outfit)
        assertEquals(1, taps)
    }

    // ---------------------------------------------------------------- 미리보기
    /** 장면마다 놀이터를 찍어 두 줄로 늘어놓는다. */
    private fun sheet(name: String, slow: Boolean) {
        val shots = ArrayList<Pair<String, Bitmap>>()
        fun shot(label: String, act: Screen.() -> Unit) {
            ctx.getSharedPreferences("play", 0).edit().clear().commit()
            val s = Screen(slow = slow)
            s.act()
            shots += label to s.shot()
            if (label == FULL) save(s.full(), "${name}_전체")
            s.control.pause()
        }
        val play = BuddyPack.current(ctx)!!.play!!
        fun item(prop: String) = play.items.values.first { prop in it.props && play.outfits.values.none { o -> o.item == it.name } }.name
        val food = item(PlayWords.FOOD)
        val held = item("쥐는 것")
        val ride = item("탈 것")
        shot("물건 놓임") { place(food); place(held, -26f); sec(1.0) }
        shot("물건 들기") { place(held); carry(held, -16f, -22f); sec(0.5) }
        shot("먹기") { place(food); tap(box(food)); until("먹는다") { look.role == "먹음" }; frame(6) }
        shot("옷장 닫힘") { place(food); closetOut(); sec(1.5) }
        shot(FULL) { openCloset() }
        shot("서랍 열림") { openCloset(); tap(look.opened!!.drawer!!); sec(0.3) }
        for (o in play.outfits.keys) shot("차림 $o") { wear(o); sec(1.0) }
        shot("비") {
            place(ride)
            carry(ride, -14f, -14f)
            for (i in 0 until 60) { wait33(); move(-14f + (if (i % 4 < 2) 8f else -8f), -14f); view.stepForPreview(1); if (look.state.rain) break }
            up(-14f, -14f)
            until("비가 온다", 10.0) { look.raining }
            sec(3.0)
        }
        val pal = Palette(ctx)
        val gap = 24
        val (w, h) = shots[0].second.let { it.width to it.height }
        val cols = if (w > 1200) 2 else 3
        val all = Bitmap.createBitmap(cols * (w + gap) + gap, (shots.size + cols - 1) / cols * (h + 70) + gap, Bitmap.Config.ARGB_8888)
        val c = Canvas(all)
        c.drawColor(pal.bg)
        val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = pal.title; textSize = 40f }
        shots.forEachIndexed { i, (label, b) ->
            val x = gap + i % cols * (w + gap)
            val y = i / cols * (h + 70)
            c.drawText(label, x.toFloat(), y + 50f, pen)
            c.drawBitmap(b, x.toFloat(), y + 66f, null)
        }
        save(all, name)
    }

    private fun save(b: Bitmap, name: String) = File(out, "$name.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

    /** 첫 화면의 캐릭터 자리: 차림마다 한 줄. */
    private fun homes(name: String, slow: Boolean) {
        val play = BuddyPack.current(ctx)!!.play!!
        val rows = (listOf("") + play.outfits.keys).map { o ->
            PlayStore(ctx, BuddyPack.active(ctx)!!).setOutfit(o, 500.0)
            val v = home()
            v.go(1.0)
            if (slow) Thread.sleep(100)
            Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888).also { v.draw(Canvas(it)) }
        }
        val all = Bitmap.createBitmap(rows[0].width, rows.size * (rows[0].height + 6), Bitmap.Config.ARGB_8888)
        val c = Canvas(all)
        rows.forEachIndexed { i, b ->
            val y = i * (b.height + 6f)
            c.drawRect(0f, y, b.width.toFloat(), y + b.height, Paint().ink(Palette(ctx).bg))
            c.drawBitmap(b, 0f, y, null)
        }
        save(all, name)
    }

    private fun preview(tail: String) {
        import()
        sheet("놀이화면_$tail", false)
        homes("놀이화면_첫화면_$tail", false)
    }

    @Test
    fun `놀이 화면 밝게`() = preview("밝게")

    @Test
    @Config(qualifiers = "+night")
    fun `놀이 화면 어둡게`() = preview("어둡게")

    private fun real(tail: String) {
        val path = System.getenv("COOLDOWN_PHONE_PACK") ?: return
        val names = BuddyPack.importStream(ctx, File(path).inputStream())
        BuddyPack.setActive(ctx, names.firstOrNull { BuddyPack.setActive(ctx, it); BuddyPack.current(ctx)?.play != null } ?: return)
        sheet("놀이화면_실제_$tail", true)
        homes("놀이화면_실제_첫화면_$tail", true)
    }

    @Test
    fun `진짜 팩 밝게`() = real("360_밝게")

    @Test
    @Config(qualifiers = "+night")
    fun `진짜 팩 어둡게`() = real("360_어둡게")

    @Test
    @Config(qualifiers = MIDDLE)
    fun `진짜 팩 412dp`() = real("412_밝게")

    @Test
    @Config(qualifiers = WIDE)
    fun `진짜 팩 넓은 화면`() = real("넓은_밝게")

    companion object {
        const val PHONE = "w360dp-h780dp-xxhdpi"
        const val MIDDLE = "w412dp-h915dp-420dpi"
        const val WIDE = "w800dp-h1280dp-xhdpi"
        private const val NAME = "시험떡"
        private const val FULL = "옷장 열림"
        private const val LINE = 0xff5b4636.toInt()
        private var made: ByteArray? = null
    }
}
