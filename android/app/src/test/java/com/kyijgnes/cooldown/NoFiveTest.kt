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
 * 5시간 한도가 없는 계정(확인이 끝난 Ultra). PC 가 5시간 %·초기화 시각을 둘 다 null 로 올린다.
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
    fun `서버 응답을 읽고 저장했다 읽어도 남고 값이 오면 돌아온다`() {
        assertFalse(Store.snapshot(ctx).noFive)
        val none = Snapshot.parse(
            """{"five_hour_pct":null,"five_hour_reset":null,"seven_day_pct":12.0,
                "seven_day_reset":"2026-12-24T00:00:00+00:00","updated_at":"2026-12-20T03:00:00Z",
                "stale":false,"age_min":1}"""
        )!!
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

    @Test
    @Config(sdk = [34], qualifiers = "ko-rKR-w360dp-h780dp-xxhdpi")
    fun `앱 첫 화면 그림을 남긴다`() {
        try {
            androidx.work.WorkManager.initialize(ctx, androidx.work.Configuration.Builder()
                .setExecutor(java.util.concurrent.Executors.newSingleThreadExecutor()).build())
        } catch (_: IllegalStateException) { /* 이미 떠 있다 */ }
        val t = System.currentTimeMillis()
        Store.setPair(ctx, "http://127.0.0.1:9", "0123456789abcdef0123456789abcdef")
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
            c.destroy()
        }
        RuntimeEnvironment.setQualifiers("+notnight")
        assertNull(Store.snapshot(ctx).five.pct)
    }
}
