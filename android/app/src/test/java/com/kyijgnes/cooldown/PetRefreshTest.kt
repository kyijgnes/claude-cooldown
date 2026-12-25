package com.kyijgnes.cooldown

import android.appwidget.AppWidgetManager
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Looper
import android.view.LayoutInflater
import android.view.MotionEvent
import android.view.View
import android.widget.Button
import android.widget.ImageView
import androidx.work.WorkManager
import com.kyijgnes.cooldown.PetRefresh.Mark
import com.kyijgnes.cooldown.PetRefresh.Place
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import com.kyijgnes.cooldown.wallpaper.WallpaperReactions
import com.kyijgnes.cooldown.widget.WideWidget
import com.kyijgnes.cooldown.widget.WidgetClaudi
import com.kyijgnes.cooldown.work.PetWorker
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** 캐릭터를 누르면 새로고침 (`PetRefresh`): 곳마다 한 번 누르면 한 번, 다섯 번 톡에도 한 번. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "ko-rKR-w360dp-h780dp-xxhdpi")
class PetRefreshTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }
    private var calls = 0
    private var ok = true
    private val waiting = ArrayList<Runnable>()

    @Before
    fun ready() {
        try {   // 예약된 일은 저절로 돌지 않는다. 시험이 `PetWorker.work` 를 직접 부른다
            WorkManager.initialize(ctx, androidx.work.Configuration.Builder().setExecutor { }.build())
        } catch (_: IllegalStateException) { /* 이미 떠 있다 */ }
        ctx.getSharedPreferences("cooldown", 0).edit().clear().putInt("claude_widget", 5)
            .putBoolean("notify", false).putBoolean("asked_notify", true).commit()
        ctx.getSharedPreferences("widget_claudi", 0).edit().clear().commit()
        val t = System.currentTimeMillis()
        Store.save(ctx, Snapshot(Limit("5시간", 37f, t + 7_200_000L), Limit("주간", 62f, t + 250_000_000L), t - 600_000L, false))
        PetRefresh.reset()
        PetRefresh.online = { true }
        PetRefresh.spawn = { waiting.add(it) }
        PetRefresh.fetch = { calls++; Store.setPressedAt(it, System.currentTimeMillis()); ok }
    }

    @After
    fun clean() = PetRefresh.reset()

    private fun finish() {
        waiting.toList().also { waiting.clear() }.forEach { it.run() }
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun touch(v: View, x: Float, y: Float, tx: Float = x, ty: Float = y) {
        val t = 1_000L
        for ((a, px, py) in listOf(
            Triple(MotionEvent.ACTION_DOWN, x, y), Triple(MotionEvent.ACTION_MOVE, tx, ty), Triple(MotionEvent.ACTION_UP, tx, ty),
        )) MotionEvent.obtain(t, t + 50, a, px, py, 0).let { v.dispatchTouchEvent(it); it.recycle() }
    }

    // ---------------------------------------------------------------- 배경화면

    @Test
    fun `배경화면은 한 번 누르면 한 번 다섯 번 톡에도 한 번`() {
        var now = 1_000L
        val m = Mascot()
        val plays = ArrayList<String>()
        m.onPlay = { plays.add(it) }
        val r = WallpaperReactions(ctx, m, { false }, { false }, { now }, { false }, { })
        fun tap() { m.press(); r.tapped(); m.release(); now += 200 }
        tap()
        assertEquals("놀이가 먼저, 새로고침은 뒤에서", 0, calls)
        assertTrue("톡" in plays)
        assertEquals(Mark.RUN, PetRefresh.mark(Place.WALLPAPER))
        repeat(4) { tap() }
        assertTrue("두 번 톡도 그대로", "두 번 톡" in plays)
        finish()
        assertEquals(1, calls)
        repeat(5) { tap() }                 // 방금 받은 직후
        finish()
        assertEquals(1, calls)
        r.onShake(30f)
        finish()
        assertEquals("흔들기는 안 부른다", 1, calls)
        Store.setPressedAt(ctx, System.currentTimeMillis() - PetRefresh.GAP_MS)
        tap()
        finish()
        assertEquals("간격이 지나면 다시", 2, calls)
    }

    // ---------------------------------------------------------------- 앱 화면

    @Test
    fun `첫 화면 캐릭터는 톡에만 한 번 부르고 단추도 같이 바뀐다`() {
        val c = Robolectric.buildActivity(MainActivity::class.java).create()
        val a = c.get()
        val v = a.findViewById<ClaudiView>(R.id.claudi)
        val button = a.findViewById<Button>(R.id.refresh)
        v.layout(0, 0, 960, 288)
        val u = 3f * ctx.resources.displayMetrics.density
        val x = 960 - 8 * u
        val y = 288 - 5 * u
        v.stepForPreview(2)
        touch(v, x, y, x - 12 * u, y - 6 * u)       // 끌기
        assertEquals(0, waiting.size)
        v.mascot.rest()
        v.stepForPreview(60)
        touch(v, x, y)
        assertEquals(1, waiting.size)
        assertEquals("불러오는 중", button.text.toString())
        repeat(4) { touch(v, x, y) }
        finish()
        assertEquals(1, calls)
        assertEquals("새로고침", button.text.toString())
        assertEquals(Mark.DONE, PetRefresh.mark(Place.APP))
        assertNull("표시는 누른 곳에만", PetRefresh.mark(Place.WIDGET))
        c.destroy()
    }

    @Test
    fun `알을 두드리면 안 부른다`() {
        val v = ClaudiView(ctx)
        v.layout(0, 0, 960, 288)
        var taps = 0
        v.onTap = { taps++ }
        v.mascot.poseForPreview("egg")
        val u = 3f * ctx.resources.displayMetrics.density
        var egg: Pair<Float, Float>? = null
        for (i in 0..960 step 10) if (v.mascot.hitsEgg(960 - 8 * u, 288 - 5 * u, u, i.toFloat(), 288 - 5 * u)) egg = i.toFloat() to 288 - 5 * u
        touch(v, egg!!.first, egg.second)
        assertEquals(0, taps)
    }

    @Test
    fun `캐릭터 화면도 다섯 번 톡에 한 번`() {
        val c = Robolectric.buildActivity(BuddyActivity::class.java).create()
        val v = c.get().findViewById<BuddyStageView>(R.id.stage)
        v.layout(0, 0, 960, 900)
        v.stepForPreview(2)
        repeat(5) { touch(v, v.cx(), v.cy()) }
        finish()
        assertEquals(1, calls)
        c.destroy()
    }

    // ---------------------------------------------------------------- 홈 위젯

    private fun wide(): Int = shadowOf(AppWidgetManager.getInstance(ctx)).createWidget(WideWidget::class.java, R.layout.widget_wide)

    private fun tapWidget(id: Int) = WideWidget().onReceive(ctx, Intent(ctx, WideWidget::class.java)
        .setAction(WidgetClaudi.ACTION_TAP).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id))

    private fun queued() = WorkManager.getInstance(ctx).getWorkInfosForUniqueWork(PetWorker.NAME).get().map { it.id }

    private fun cancelQueued() { WorkManager.getInstance(ctx).cancelUniqueWork(PetWorker.NAME).result.get() }

    @Test
    fun `홈 위젯은 다섯 번 톡에 한 번이고 알은 안 부른다`() {
        val id = wide()
        tapWidget(id)
        val first = queued()
        assertEquals(1, first.size)
        assertEquals("poke", WidgetClaudi.read(ctx, id).stage)
        repeat(4) { tapWidget(id) }
        assertEquals("다섯 번이어도 처음 것 그대로", first, queued())
        assertEquals("알 놀이도 그대로", "egg", WidgetClaudi.read(ctx, id).stage)

        val spin = { shadowOf(AppWidgetManager.getInstance(ctx)).getViewFor(id).findViewById<View>(R.id.spin).visibility }
        val seen = ArrayList<Int>()
        PetRefresh.fetch = { seen.add(spin()); calls++; Store.setPressedAt(it, System.currentTimeMillis()); true }
        assertEquals(View.GONE, spin())
        PetWorker.work(ctx)
        PetWorker.work(ctx)                          // 늦게 온 것이 있어도 또 받지 않는다
        assertEquals(1, calls)
        assertEquals("도는 동안만 고리", listOf(View.VISIBLE), seen)
        assertEquals(View.GONE, spin())

        cancelQueued()
        val before = queued()
        Store.setPressedAt(ctx, 0L)
        tapWidget(id)                                // 알을 두드림
        assertEquals(1, WidgetClaudi.read(ctx, id).cracks)
        assertEquals(before, queued())
    }

    // ---------------------------------------------------------------- 안 되는 때

    @Test
    fun `연결 전이거나 인터넷이 없으면 놀기만 한다`() {
        PetRefresh.online = { false }
        assertFalse(PetRefresh.tap(ctx, Place.APP))
        PetRefresh.online = { true }
        Store.setWidgetId(ctx, 0)
        assertFalse(PetRefresh.tap(ctx, Place.APP))
        finish()
        assertEquals(0, calls)
        assertEquals("", Store.error(ctx))
        assertNull(PetRefresh.mark(Place.APP))
    }

    @Test
    fun `못 받으면 오류도 체크도 없이 고리만 사라진다`() {
        val real = { c: android.content.Context -> Refresher.refresh(c, press = true, quiet = true) }
        PetRefresh.fetch = real                      // 품은 위젯이 없는 폰이라 진짜로 실패한다
        assertTrue(PetRefresh.tap(ctx, Place.APP))
        finish()
        assertEquals("", Store.error(ctx))
        assertNull(PetRefresh.mark(Place.APP))
        assertFalse("실패해도 곧바로 또 부르지 않는다", PetRefresh.due(ctx))
        Refresher.refresh(ctx, press = true)
        assertTrue("단추로 누른 것은 전처럼 오류를 적는다", Store.error(ctx).isNotEmpty())
    }

    // ---------------------------------------------------------------- 그림

    private fun save(b: Bitmap, name: String) = File(out, "$name.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

    @Test
    fun `표시 그림을 남긴다`() {
        val t = System.currentTimeMillis()
        for ((theme, q) in listOf("밝게" to "notnight", "어둡게" to "night")) {
            RuntimeEnvironment.setQualifiers("+$q")
            val p = Palette(ctx)
            for ((n, mark) in listOf("없음" to null, "도는중" to Mark.RUN, "받음" to Mark.DONE)) {
                val wall = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
                WallpaperArt.render(ctx, Canvas(wall), Store.snapshot(ctx), t, Look.DEFAULT, Mascot(), locked = false, mark = mark)
                save(wall, "캐릭터새로고침_배경화면_${n}_$theme")

                val app = Bitmap.createBitmap(960, 288, Bitmap.Config.ARGB_8888)
                val c = Canvas(app)
                c.drawColor(p.bg)
                val v = ClaudiView(ctx)
                v.layout(0, 0, 960, 288)
                v.draw(c)
                PetRefresh.drawBeside(c, mark, v.mascot, 960 - 72f, 288 - 45f, 9f, p, t)
                save(app, "캐릭터새로고침_앱_${n}_$theme")

                val d = ctx.resources.displayMetrics.density
                val root = LayoutInflater.from(ctx).inflate(R.layout.widget_wide, null)
                val slot = (64 * d).toInt()
                val gw = (256 * d).toInt()
                val gh = (gw * 0.30f).toInt()
                val pic = WidgetClaudi.bitmap(ctx, slot, gh, WidgetClaudi.State("poke", 0))
                if (mark == Mark.DONE) PetRefresh.draw(Canvas(pic), mark, 9f * d, gh / 2f - 16f * d, 4.5f * d, p)
                root.findViewById<ImageView>(R.id.canvas).setImageBitmap(GaugeRenderer.wide(ctx, gw, gh, Store.snapshot(ctx), t, card = false))
                root.findViewById<ImageView>(R.id.claudi).setImageBitmap(pic)
                root.findViewById<View>(R.id.spin).visibility = if (mark == Mark.RUN) View.VISIBLE else View.GONE
                root.measure(View.MeasureSpec.makeMeasureSpec(gw + slot, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec((80 * d).toInt(), View.MeasureSpec.EXACTLY))
                root.layout(0, 0, gw + slot, (80 * d).toInt())
                val w = Bitmap.createBitmap(gw + slot, (80 * d).toInt(), Bitmap.Config.ARGB_8888)
                Canvas(w).drawColor(if (theme == "밝게") 0xFFB8D4E8.toInt() else 0xFF3A5F85.toInt())
                root.draw(Canvas(w))
                save(w, "캐릭터새로고침_위젯_${n}_$theme")
            }
        }
    }
}
