package com.kyijgnes.cooldown

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationManager
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import com.kyijgnes.cooldown.notify.NotifyController
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import com.kyijgnes.cooldown.work.ResetAlarm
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

/**
 * 5시간 한도가 없는 계정(확인이 끝난 Ultra). 5시간 %·초기화 시각이 둘 다 null 이다.
 * 값 규칙을 확인하고, 화면마다 그림을 `app/build/미리보기/한도없음_*.png` 로 남긴다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class NoFiveTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }
    private val now = 1_753_800_000_000L
    private val hour = 3_600_000L
    private val day = 24 * hour

    private fun weekOnly(pct: Float = 62f, reset: Long? = now + 3 * day + 4 * hour, stale: Boolean = false) =
        Snapshot(Limit("5시간", null, null), Limit("주간", pct, reset), now - 60_000L, stale)

    private fun both(five: Float = 37f, week: Float = 62f, at: Long = now) = Snapshot(
        Limit("5시간", five, at + 2 * hour), Limit("주간", week, at + 3 * day), at - 60_000L, false,
    )

    private fun save(bmp: Bitmap, name: String) {
        File(out, "한도없음_$name.png").outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Before
    fun clean() {
        ctx.getSharedPreferences("cooldown", 0).edit().clear().commit()
    }

    // ---------------------------------------------------------------- 판정

    @Test
    fun `5시간 둘 다 없고 주간만 있을 때만 한도 없음이다`() {
        assertTrue(weekOnly().noFive)
        assertTrue("주간을 아직 안 썼어도", weekOnly(0f, null).noFive)
        assertFalse(both().noFive)
        assertFalse("아직 안 쓴 5시간 창", both().copy(five = Limit("5시간", 0f, null)).noFive)
        assertFalse("%만 못 읽은 것", both().copy(five = Limit("5시간", null, now + hour)).noFive)
        assertFalse("값을 한 번도 못 받음", Snapshot.EMPTY.noFive)
        assertFalse("초기화가 지난 5시간 창", both().settled(now + 3 * hour).noFive)
        assertTrue("초기화 보정 뒤에도", weekOnly().settled(now + 30 * day).noFive)
        assertEquals(listOf("5시간", "주간"), Snapshot.EMPTY.limits.map { it.label })
    }

    @Test
    fun `저장했다 읽어도 남고 값이 오면 돌아온다`() {
        assertFalse(Store.snapshot(ctx).noFive)
        val none = weekOnly(12f)
        assertTrue(none.noFive)
        Store.save(ctx, none)
        assertTrue(Store.snapshot(ctx).noFive)
        assertEquals(none, Store.snapshot(ctx))
        Store.saveError(ctx, "응답 없음")
        assertTrue("오류가 나도 마지막 값 그대로", Store.snapshot(ctx).noFive)
        Store.save(ctx, both())
        assertFalse(Store.snapshot(ctx).noFive)
        Store.save(ctx, none)
        assertTrue(Store.snapshot(ctx).noFive)
    }

    @Test
    fun `주인공과 급한 쪽과 적정선이 주간이 된다`() {
        val s = weekOnly(5f)
        assertEquals(listOf(s.week), s.limits)
        assertEquals(s.week, s.main)
        assertEquals(s.week, s.worst())
        assertEquals(s.week.dueFraction(now, Limit.WEEK_SPAN_MS), s.due(s.main, now))
        val b = both(37f, 12f)
        assertEquals(b.five, b.main)
        assertEquals(b.five, b.worst())
        assertEquals(b.five.dueFraction(now, Limit.FIVE_SPAN_MS), b.due(b.five, now))
        assertEquals(b.week.dueFraction(now, Limit.WEEK_SPAN_MS), b.due(b.week, now))
    }

    // ---------------------------------------------------------------- 캐릭터 기분

    @Test
    fun `기분과 풀림 축하는 주간을 본다`() {
        assertEquals("여유", BuddyPack.moodOf(weekOnly(30f), now))
        assertEquals("보통", BuddyPack.moodOf(weekOnly(60f), now))
        assertEquals("허둥", BuddyPack.moodOf(weekOnly(85f), now))
        assertEquals("잠", BuddyPack.moodOf(weekOnly(100f), now))
        assertEquals("풀림:${now - 60_000L}", BuddyPack.moodOf(weekOnly(90f, now - 60_000L), now))
        assertEquals("여유", BuddyPack.moodOf(weekOnly(90f, now - hour), now))
    }

    @Test
    fun `한도가 사라지거나 돌아오는 것은 풀린 게 아니다`() {
        // 100% 로 막혀 있다가 5시간 한도가 없어졌다 → 축하 없이 주간 기분으로
        assertEquals("잠", BuddyPack.moodOf(both(100f, 20f), now))
        assertEquals("여유", BuddyPack.moodOf(weekOnly(20f), now))
        assertEquals("여유", BuddyPack.moodOf(both(0f, 20f), now))
        assertEquals("여유", BuddyPack.moodOf(Snapshot.EMPTY, now))
    }

    // ---------------------------------------------------------------- 알림 · 알람

    private fun notice(snap: Snapshot): Notification {
        Store.save(ctx, snap)
        NotifyController.update(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        return shadowOf(nm).allNotifications.single()
    }

    private fun Notification.text(k: String) = extras.getCharSequence(k).toString()

    @Test
    fun `알림은 주간이 다 맡고 5시간이 오면 돌아온다`() {
        val t = System.currentTimeMillis()
        val week = Limit("주간", 85f, t + 3 * day)
        val n = notice(Snapshot(Limit("5시간", null, null), week, t, false))
        assertEquals("주간 85%", n.text(Notification.EXTRA_TITLE))
        assertEquals(week.whenText(t), n.text(Notification.EXTRA_TEXT))
        assertEquals(85, n.extras.getInt(Notification.EXTRA_PROGRESS))
        assertEquals(Palette(ctx).tone(85f), n.color)
        assertEquals(week.resetAt, n.`when`)
        assertTrue(n.extras.getBoolean(Notification.EXTRA_SHOW_CHRONOMETER))

        val b = notice(both(37f, 62f, t))
        assertEquals("5시간 37%   주간 62%", b.text(Notification.EXTRA_TITLE))
        assertTrue(b.text(Notification.EXTRA_TEXT).startsWith("주간 "))
        assertEquals(37, b.extras.getInt(Notification.EXTRA_PROGRESS))
        assertEquals(Palette(ctx).tone(37f), b.color)
        assertEquals(t + 2 * hour, b.`when`)
    }

    @Test
    fun `값을 못 받은 알림은 전과 같다`() {
        NotifyController.update(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val n = shadowOf(nm).allNotifications.single()
        assertEquals("5시간 --   주간 --", n.text(Notification.EXTRA_TITLE))
        assertEquals("사용량 연결 필요", n.text(Notification.EXTRA_TEXT))
    }

    @Test
    fun `알람은 5시간이 사라지면 주간 초기화로 옮겨 간다`() {
        val am = shadowOf(ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager)
        val t = System.currentTimeMillis()
        Store.save(ctx, both(37f, 62f, t))
        ResetAlarm.schedule(ctx)
        assertEquals(t + 2 * hour + 10_000, am.scheduledAlarms.single().triggerAtMs)
        Store.save(ctx, Snapshot(Limit("5시간", null, null), Limit("주간", 62f, t + 3 * day), t, false))
        ResetAlarm.schedule(ctx)
        assertEquals("옛 5시간 알람이 안 남는다", t + 3 * day + 10_000, am.scheduledAlarms.single().triggerAtMs)
    }

    // ---------------------------------------------------------------- 그림

    private val themes = listOf("밝게" to "+notnight", "어둡게" to "+night")

    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `위젯과 배경화면 그림을 크기마다 남긴다`() {
        val far = now + 148 * day + 23 * hour           // '12/25 …' 처럼 가장 긴 날짜
        val longLeft = now + 6 * day + 23 * hour        // '6일 23시간 후'
        for ((theme, q) in themes) {
            RuntimeEnvironment.setQualifiers(q)
            // 넓은 위젯: 4×1 · 좁은 칸 · 아주 작은 칸 · 앱 화면 비율
            for ((w, h) in listOf(768 to 230, 558 to 167, 360 to 108, 200 to 72, 1080 to 345)) {
                save(GaugeRenderer.wide(ctx, w, h, weekOnly(), now, card = false), "넓은위젯_${w}x${h}_$theme")
                save(GaugeRenderer.wide(ctx, w, h, weekOnly(100f, far, true), now, card = false), "넓은위젯_가득_${w}x${h}_$theme")
            }
            save(GaugeRenderer.wide(ctx, 768, 230, weekOnly(0f, null), now, card = false), "넓은위젯_사용전_$theme")
            for (s in listOf(72, 210, 300)) {
                save(GaugeRenderer.small(ctx, s, weekOnly(), now, card = false), "작은위젯_${s}_$theme")
            }
            for (meter in listOf(Look.BARS, Look.RINGS, Look.NUMBERS)) {
                for ((name, snap) in listOf("보통" to weekOnly(), "가득" to weekOnly(100f, longLeft), "사용전" to weekOnly(0f, null))) {
                    val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
                    WallpaperArt.render(ctx, Canvas(bmp), snap, now, Look.DEFAULT.copy(meter = meter).withPlate(true), Mascot())
                    save(bmp, "배경화면_${meter}_${name}_$theme")
                }
            }
        }
        save(GaugeRenderer.statusIcon(weekOnly().main.pct), "상태바")
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /** 넓은 홈 위젯을 실제 틀에 넣어 남긴다. 한도 둘·하나 × 4×1·4×2 × 밝게·어둡게. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `홈 위젯을 칸 크기마다 한도 둘과 하나로 남긴다`() {
        val far = now + 148 * day + 23 * hour
        val snaps = listOf("둘" to both(), "하나" to weekOnly(), "하나_가득" to weekOnly(100f, far, true))
        for ((theme, q) in themes) {
            RuntimeEnvironment.setQualifiers(q)
            for ((cell, hDp) in listOf("4x1" to 80, "4x2" to 180)) for ((name, snap) in snaps) {
                val w = 320 * 3
                val h = hDp * 3
                val slot = 64 * 3
                val k = Math.sqrt(maxOf(1.0, w.toDouble() * h / 230_000))   // BaseWidget.draw 가 줄이는 만큼
                val gw = ((w - slot) / k).toInt()
                val gh = (h / k).toInt()
                val root = android.view.LayoutInflater.from(ctx).inflate(R.layout.widget_wide, null)
                root.findViewById<android.widget.ImageView>(R.id.canvas)
                    .setImageBitmap(com.kyijgnes.cooldown.widget.WideWidget().render(ctx, gw, gh, snap, now))
                root.findViewById<android.widget.ImageView>(R.id.claudi).setImageBitmap(
                    com.kyijgnes.cooldown.widget.WidgetClaudi.bitmap(
                        ctx, (slot / k).toInt(), minOf(gh, (gw * 0.30f).toInt()),
                        com.kyijgnes.cooldown.widget.WidgetClaudi.State("poke", 0),
                    ),
                )
                val exact = android.view.View.MeasureSpec.EXACTLY
                root.measure(
                    android.view.View.MeasureSpec.makeMeasureSpec(w, exact),
                    android.view.View.MeasureSpec.makeMeasureSpec(h, exact),
                )
                root.layout(0, 0, w, h)
                val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
                Canvas(bmp).drawColor(if (theme == "밝게") 0xFF9DB8CF.toInt() else 0xFF2B4059.toInt())
                root.draw(Canvas(bmp))
                save(bmp, "홈위젯_${cell}_${name}_$theme")
            }
        }
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `넓은 판의 주간 줄은 한도 둘일 때와 점 하나하나 같다`() {
        // 높이 200 이면 판 여백 20 · 한 줄 80 → 둘일 때 주간 줄은 100~180, 하나일 때 60~140
        val far = now + 148 * day + 23 * hour
        for ((_, q) in themes) {
            RuntimeEnvironment.setQualifiers(q)
            for (week in listOf(Limit("주간", 62f, now + 3 * day), Limit("주간", 100f, far), Limit("주간", 0f, null))) {
                val two = both().copy(week = week)
                val one = weekOnly().copy(week = week)
                val a = GaugeRenderer.wide(ctx, 700, 200, two, now, card = false)
                val b = GaugeRenderer.wide(ctx, 700, 200, one, now, card = false)
                val cut = GaugeRenderer.wide(ctx, 700, 200, one, now, card = false, trim = true)
                assertEquals("홈 위젯은 그림 크기가 같아야 배율이 같다", a.width to a.height, b.width to b.height)
                assertEquals("앱 화면은 한 줄 높이만", 700 to 120, cut.width to cut.height)
                assertEquals("두 줄이면 안 자른다", 200, GaugeRenderer.wide(ctx, 700, 200, two, now, trim = true).height)
                fun ink(bmp: Bitmap, top: Int) = IntArray(660 * 80).also { bmp.getPixels(it, 0, 660, 20, top, 660, 80) }
                val want = ink(a, 100)
                assertTrue("그린 것이 있다", want.toSet().size > 20)
                for ((name, got) in listOf("홈 위젯" to ink(b, 60), "앱 화면" to ink(cut, 20))) {
                    var off = 0
                    for (i in want.indices) if (listOf(0, 8, 16, 24).any {
                            Math.abs((want[i] shr it and 255) - (got[i] shr it and 255)) > 3
                        }) off++
                    assertEquals("$name ${week.pct}", 0, off)
                }
                // 판은 40~160 에만 있고 위아래는 비어 배경화면이 보인다
                assertEquals(0, b.getPixel(350, 30))
                assertEquals(0, b.getPixel(350, 170))
                assertTrue(b.getPixel(350, 45) != 0 && b.getPixel(350, 155) != 0)
            }
        }
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    private fun wall(snap: Snapshot, look: Look.Values): Bitmap =
        Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888).also {
            WallpaperArt.render(ctx, Canvas(it), snap, now, look, Mascot())
        }

    private val styles = listOf(Look.BARS, Look.RINGS, Look.NUMBERS)

    /** 둘일 때 주간 칸이 (0,0) 에서 얼마나 떨어져 있나 (둘일 때 판의 왼쪽 위 기준, 판 너비의 비율). */
    private fun weekSlot(meter: String) = when (meter) {
        Look.RINGS -> 0.5f to 0f
        Look.NUMBERS -> 0f to 0.30f
        else -> 0f to 0.29f
    }

    @Test
    fun `한도가 하나여도 주간 글자와 게이지는 둘일 때와 같은 크기다`() {
        // 판 너비가 1000 이라 줄 간격이 정수 px 로 떨어진다 → 주간 칸을 점 하나하나 비교한다
        val w = 1220
        val h = 2400
        for (meter in styles) {
            val look = Look.DEFAULT.copy(meter = meter, mascot = false, meterSize = 1000f / (w * 0.82f)).withPlate(false)
            fun pic(s: Snapshot) = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).also {
                WallpaperArt.render(ctx, Canvas(it), s, now, look, null)
            }
            val two = both()
            val one = weekOnly().copy(week = two.week)
            val a = WallpaperArt.meterRect(w.toFloat(), h.toFloat(), look, two)
            val b = WallpaperArt.meterRect(w.toFloat(), h.toFloat(), look, one)
            val (sx, sy) = weekSlot(meter)
            val pa = pic(two)
            val pb = pic(one)
            // 막대는 첫 줄 위에 제목이 있으니 주간 이름부터 본다
            val skip = if (meter == Look.BARS) 80 else 0
            val dx = Math.round(a.left + sx * 1000f - b.left)
            val dy = Math.round(a.top + sy * 1000f - b.top)
            if (meter != Look.RINGS) assertEquals("$meter 주간이 화면에서 안 움직인다", 0 to 0, dx to dy)
            var off = 0
            var ink = 0
            val sea = pb.getPixel(2, h - 2)
            for (y in b.top.toInt() + skip until b.bottom.toInt() step 2) for (x in b.left.toInt() until b.right.toInt() step 2) {
                val q = pb.getPixel(x, y)
                val o = pa.getPixel(x + dx, y + dy)
                fun far(m: Int, n: Int) = listOf(0, 8, 16).any { Math.abs((m shr it and 255) - (n shr it and 255)) > 40 }
                if (far(q, o)) off++
                if (far(q, sea)) ink++
            }
            assertTrue("$meter 에 그린 것이 있다 ($ink)", ink > 1000)
            assertTrue("$meter 주간이 둘일 때와 다르다 ($off/$ink)", off < ink * 0.02)
        }
    }

    @Test
    fun `줄어든 판은 막대와 숫자는 아래 변을 지키고 화면 안에 있고 빈 줄이 없다`() {
        val w = 1080f
        val h = 2340f
        for (meter in styles) for (size in listOf(Look.METER_MIN, 1f, Look.METER_MAX)) {
            val look = Look.DEFAULT.copy(meter = meter, meterSize = size)
            val two = WallpaperArt.meterRect(w, h, look, both())
            val one = WallpaperArt.meterRect(w, h, look, weekOnly())
            assertEquals(two.bottom, one.bottom, 0.01f)   // 링은 높이가 같아 위 변도 같다
            assertEquals(two.centerX(), one.centerX(), 0.01f)
            val u = two.width()
            when (meter) {
                Look.RINGS -> { assertEquals(u / 2f, one.width(), 0.01f); assertEquals(two.height(), one.height(), 0.01f) }
                Look.NUMBERS -> { assertEquals(u, one.width(), 0.01f); assertEquals(u * 0.214f, one.height(), 0.01f) }
                else -> { assertEquals(u, one.width(), 0.01f); assertEquals(u * 0.296f, one.height(), 0.01f) }
            }
            for ((x, y) in listOf(0f to 0f, 1f to 0f, 0f to 1f, 1f to 1f)) {
                val r = WallpaperArt.meterRect(w, h, look.withMeterPos(x, y), weekOnly())
                val pad = w * 0.03f
                assertEquals("$meter $size 가로 끝에 붙는다", if (x == 0f) pad else w - pad, if (x == 0f) r.left else r.right, 0.01f)
                // 저장값이 0~1 이라 가장 낮은 판(숫자 하나)은 위 여백이 몇 px 더 남는다
                if (y == 1f) assertEquals("$meter $size 아래 끝에 붙는다", h - pad, r.bottom, 0.01f)
                else assertTrue("$meter $size 위 끝에 붙는다 (${r.top})", r.top >= pad - 0.01f && r.top <= pad + w * 0.012f)
            }
        }
    }

    @Test
    fun `누르기와 끌기와 공룡 판 자리가 줄어든 판을 본다`() {
        val w = 1080f
        val h = 2340f
        val s = weekOnly()
        for (meter in styles) {
            val look = Look.DEFAULT.copy(meter = meter)
            val two = WallpaperArt.meterRect(w, h, look, both())
            val r = WallpaperArt.meterRect(w, h, look, s)
            fun hit(x: Float, y: Float, snap: Snapshot = s) = WallpaperArt.hitsMeter(w, h, look, snap, x, y)
            assertTrue(hit(r.centerX(), r.centerY()))
            assertTrue(hit(r.left, r.top) && hit(r.right, r.bottom))
            // 줄면서 비운 자리는 이제 배경이다
            val (gx, gy) = if (meter == Look.RINGS) two.right - 5f to two.centerY() else two.centerX() to two.top + 5f
            assertTrue(hit(gx, gy, both()))
            assertFalse("$meter 빈 자리", hit(gx, gy))

            // 안 움직인 끌기는 저장값을 안 바꾸고, 끈 만큼만 간다
            val still = WallpaperArt.dragMeter(w, h, look, s, 0f, 0f)
            assertEquals(look.meterX, still.meterX, 1e-5f)
            assertEquals(look.meterY, still.meterY, 1e-5f)
            val moved = WallpaperArt.meterRect(w, h, WallpaperArt.dragMeter(w, h, look, s, 7f, -90f), s)
            assertEquals(r.left + 7f, moved.left, 0.01f)
            assertEquals(r.top - 90f, moved.top, 0.01f)
            // 바닥까지 끌었다 되돌려도 먹통 구간이 없다
            val low = WallpaperArt.dragMeter(w, h, look, s, 0f, 5000f)
            val floor = WallpaperArt.meterRect(w, h, low, s).bottom
            val back = WallpaperArt.meterRect(w, h, WallpaperArt.dragMeter(w, h, low, s, 0f, -50f), s)
            assertEquals(floor - 50f, back.bottom, 0.01f)

            assertEquals(r.centerY() - 150f, WallpaperArt.boardTop(w, h, look, s, 300f), 0.01f)
        }
    }

    // ---------------------------------------------------------------- 판 옆에 앉은 캐릭터

    private val w = 1080f
    private val h = 2340f
    private val cell = WallpaperArt.mascotCell(w)
    private fun drawn(look: Look.Values, snap: Snapshot = weekOnly()) = WallpaperArt.mascotCy(w, h, look, snap)
    private fun dropOf(look: Look.Values) =
        WallpaperArt.meterRect(w, h, look, weekOnly()).top - WallpaperArt.meterRect(w, h, look, both()).top

    @Test
    fun `판에 앉은 캐릭터는 판과 같이 내려가고 떨어진 캐릭터와 한도 둘은 그대로다`() {
        for (meter in styles) for (size in listOf(Look.METER_MIN, 1f, Look.METER_MAX)) {
            val look = Look.DEFAULT.copy(meter = meter, meterSize = size, meterX = 0.7f)
            val base = look.mascotY * h
            assertEquals(base, drawn(look, both()), 0f)
            assertEquals("$meter $size", base + dropOf(look), drawn(look), 0.01f)
            // 상어 옆·화면 아래에 따로 둔 것
            for (y in listOf(0.1f, 0.4f, 0.8f, 0.95f)) {
                assertEquals(y * h, drawn(look.withMascotPos(0.8f, y)), 0.01f)
            }
        }
        // 좁은 판에서 옆으로 멀리 둔 것
        val aside = Look.DEFAULT.copy(meterSize = Look.METER_MIN, meterX = 0f).withMascotPos(0.95f, 0.65f)
        assertEquals(0.65f * h, drawn(aside), 0f)
    }

    @Test
    fun `내려온 캐릭터는 주간 글자를 안 가린다`() {
        // 한 줄이었던 자리 어디에 두었든, 남은 시간 글자의 윗변보다 위에 발이 온다
        for (meter in listOf(Look.BARS, Look.NUMBERS)) for (size in listOf(Look.METER_MIN, 1f, Look.METER_MAX)) {
            val base = Look.DEFAULT.copy(meter = meter, meterSize = size)
            val two = WallpaperArt.meterRect(w, h, base, both())
            val one = WallpaperArt.meterRect(w, h, base, weekOnly())
            val u = one.width()
            val text = one.top + u * (if (meter == Look.NUMBERS) 0.204f - 0.044f else 0.2374f - 0.044f)
            val half = com.kyijgnes.cooldown.wallpaper.MascotSprite.ROWS / 2f * cell
            var y = two.top
            while (y < text - half) {
                val foot = drawn(base.withMascotPos(0.8f, y / h)) + half
                assertTrue("$meter $size $y → $foot > $text", foot <= text + 0.01f)
                y += 3f
            }
        }
    }

    @Test
    fun `캐릭터는 끌어 놓은 손가락 자리에 그대로 있고 경계에서 안 튄다`() {
        for (meter in styles) for (size in listOf(Look.METER_MIN, 1f, Look.METER_MAX)) for (snap in listOf(weekOnly(), both())) {
            val look = Look.DEFAULT.copy(meter = meter, meterSize = size, meterX = 0f)
            for (x in listOf(0f, 200f, 560f, 700f, 760f, 864f, 1080f)) {
                var last = -1f
                for (y in 0..2340 step 3) {
                    val to = WallpaperArt.dragMascot(w, h, look, snap, x, y.toFloat())
                    assertEquals("$meter $size $x", y.toFloat(), drawn(to, snap), 0.02f)
                    assertEquals(x, to.mascotX * w, 0.01f)
                    if (snap.limits.size == 2) assertEquals(look.withMascotPos(x / w, y / h), to)
                    assertTrue("저장값도 거꾸로 안 간다", to.mascotY >= last)
                    last = to.mascotY
                }
            }
            // 저장값이 조금 다르면 그려지는 자리도 조금만 다르다 (위아래·옆)
            var before = drawn(look.withMascotPos(0.6f, 0f), snap)
            for (y in 1..2340) {
                val at = drawn(look.withMascotPos(0.6f, y / h), snap)
                assertTrue("$meter $size $y 에서 튄다 ($before → $at)", at - before in -0.01f..5f)
                before = at
            }
            before = drawn(look.withMascotPos(0f, 0.65f), snap)
            for (x in 1..1080) {
                val at = drawn(look.withMascotPos(x / w, 0.65f), snap)
                assertTrue("옆으로 $x 에서 튄다", Math.abs(at - before) < 5f)
                before = at
            }
        }
    }

    @Test
    fun `판만 끌면 캐릭터는 화면에서 안 움직인다`() {
        for (meter in styles) {
            var look = Look.DEFAULT.copy(meter = meter)
            val y = drawn(look)
            val saved = look.mascotY
            assertEquals(saved, WallpaperArt.dragMeter(w, h, look, weekOnly(), 0f, 20f).mascotY, 1e-6f)
            for (dy in List(60) { -20f } + List(100) { 20f }) {
                look = WallpaperArt.dragMeter(w, h, look, weekOnly(), 0f, dy)
                assertEquals(meter, y, drawn(look), 0.1f)
            }
        }
        val two = WallpaperArt.dragMeter(w, h, Look.DEFAULT, both(), 5f, 300f)
        assertEquals(Look.DEFAULT.mascotY, two.mascotY, 0f)
    }

    @Test
    fun `캐릭터와 알을 누르는 자리와 알이 깨지는 자리가 그려진 자리와 맞는다`() {
        for (meter in listOf(Look.BARS, Look.NUMBERS)) {
            val look = Look.DEFAULT.copy(meter = meter)
            val s = weekOnly()
            val cx = look.mascotX * w
            val cy = drawn(look)
            val m = Mascot()
            assertTrue(WallpaperArt.hitsMascot(w, h, look, s, m, cx, cy))
            assertFalse("내려가기 전 자리", WallpaperArt.hitsMascot(w, h, look, s, m, cx, look.mascotY * h))
            assertTrue(WallpaperArt.hitsMascot(w, h, look, both(), m, cx, look.mascotY * h))

            val e = Mascot()
            e.onHatch = {}
            e.poseForPreview("egg")
            val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
            WallpaperArt.render(ctx, Canvas(bmp), s, now, look, e)
            val foot = com.kyijgnes.cooldown.wallpaper.MascotSprite.ROWS / 2f * cell
            fun egg(y: Float) = listOf(-11f, 11f).any { WallpaperArt.hitsEgg(w, h, look, s, e, cx + it * cell, y) }
            assertTrue("알", egg(cy + foot))
            assertFalse("알이 있던 자리", egg(look.mascotY * h + foot))

            val d = Mascot()
            d.onHatch = {}
            d.poseForPreview("hatch")
            repeat(40) { WallpaperArt.render(ctx, Canvas(bmp), s, now, look, d) }
            assertTrue(d.dino)
            assertEquals("알에서 깬 공룡", cy, d.hatchPoint()[1], 12f * cell)
        }
    }

    /** 한도가 둘일 때와 하나일 때를 같은 설정으로. 모아보기 한 장 = 크기 최소·최대(줄) × 기본 자리·네 귀퉁이(칸). */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `배경화면을 자리와 크기와 판 유무로 모아 남긴다`() {
        val longest = Limit("주간", 100f, now + 6 * day + 23 * hour)
        val snaps = listOf("둘" to both(100f).copy(week = longest), "하나" to weekOnly().copy(week = longest))
        val spots = listOf(null, 0f to 0f, 1f to 0f, 0f to 1f, 1f to 1f)
        for (meter in listOf(Look.BARS, Look.RINGS, Look.NUMBERS)) for ((name, snap) in snaps) {
            for (plate in listOf(true, false)) {
                val base = Look.DEFAULT.copy(meter = meter).withPlate(plate)
                val back = if (plate) "판있음" else "판없음"
                save(wall(snap, base), "배경화면비교_${meter}_${name}_$back")
                val sheet = Bitmap.createBitmap(5 * 360, 2 * 780, Bitmap.Config.ARGB_8888)
                listOf(Look.METER_MIN, Look.METER_MAX).forEachIndexed { row, size ->
                    spots.forEachIndexed { col, at ->
                        val sized = base.copy(meterSize = size)
                        val one = wall(snap, if (at == null) sized else sized.withMeterPos(at.first, at.second))
                        Canvas(sheet).drawBitmap(
                            one, null, android.graphics.Rect(col * 360 + 2, row * 780 + 2, col * 360 + 358, row * 780 + 778),
                            android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG),
                        )
                    }
                }
                save(sheet, "배경화면모음_${meter}_${name}_$back")
            }
        }
    }

    @Test
    @Config(sdk = [34], qualifiers = "ko-rKR-w360dp-h780dp-xxhdpi")
    fun `앱 첫 화면 그림을 남긴다`() {
        try {
            androidx.work.WorkManager.initialize(ctx, androidx.work.Configuration.Builder()
                .setExecutor { }.build())   // 예약된 갱신은 버린다
        } catch (_: IllegalStateException) { /* 이미 떠 있다 */ }
        val t = System.currentTimeMillis()
        Store.setWidgetId(ctx, 5)
        Store.save(ctx, Snapshot(Limit("5시간", null, null), Limit("주간", 62f, t + 3 * day + 4 * hour), t, false))
        for ((theme, q) in themes) {
            RuntimeEnvironment.setQualifiers(q)
            val c = Robolectric.buildActivity(MainActivity::class.java).create()
            val a = c.get()
            fun show() = MainActivity::class.java.getDeclaredMethod("showValues").apply { isAccessible = true }.invoke(a)
            val v = a.window.decorView
            fun lay() {
                v.measure(
                    android.view.View.MeasureSpec.makeMeasureSpec(1080, android.view.View.MeasureSpec.EXACTLY),
                    android.view.View.MeasureSpec.makeMeasureSpec(2340, android.view.View.MeasureSpec.EXACTLY),
                )
                v.layout(0, 0, 1080, 2340)
            }
            show(); lay(); show(); shadowOf(android.os.Looper.getMainLooper()).idle(); lay()
            val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
            v.draw(Canvas(bmp))
            save(bmp, "앱첫화면_$theme")

            // 게이지가 낮아져도 공룡 점프 판은 안 잘린다
            val gauge = v.findViewById<android.view.View>(R.id.gauge)
            val stage = v.findViewById<android.widget.FrameLayout>(R.id.stage)
            assertEquals("앱 화면 게이지는 한 줄 높이", gauge.width * 0.32f * 0.6f, gauge.height.toFloat(), 3f)
            val board = com.kyijgnes.cooldown.dino.DinoView(ctx, 0, 1L)
            stage.addView(board, android.widget.FrameLayout.LayoutParams(-1, -1))
            lay()
            assertTrue("판이 다 보인다 (${board.top()})", board.top() >= -1f)
            v.draw(Canvas(bmp))
            save(bmp, "앱첫화면_공룡점프_$theme")
            c.destroy()
        }
        RuntimeEnvironment.setQualifiers("+notnight")
        assertNull(Store.snapshot(ctx).five.pct)
    }
}
