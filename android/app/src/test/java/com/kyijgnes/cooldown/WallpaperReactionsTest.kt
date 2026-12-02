package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.hardware.Sensor
import android.hardware.SensorManager
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.sense.PhoneSense
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperReactions
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSensor

/**
 * 배경화면(홈·잠금화면)이 폰 몸짓을 클로디에게 잇는가 (캐B, `docs/모바일 캐릭터 설계.md` 3절).
 * 엔진 안 판단은 `WallpaperReactions` 에 있어 서비스 없이 시험한다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class WallpaperReactionsTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val sm get() = ctx.getSystemService(Context.SENSOR_SERVICE) as SensorManager

    private var now = 1_000_000L
    private var locked = false
    private var playing = false
    private var plugged = false
    private val buzzed = ArrayList<Haptic.Kind>()

    @Before
    fun sensor() {
        shadowOf(sm).addSensor(ShadowSensor.newInstance(Sensor.TYPE_ACCELEROMETER))
    }

    private fun make(m: Mascot = Mascot().also { it.onHatch = {} }) = WallpaperReactions(
        ctx, m, { locked }, { playing }, { now }, { plugged }, { buzzed.add(it) },
    )

    private fun steps(m: Mascot, n: Int, each: (Int) -> Unit = {}): List<String> {
        val seen = ArrayList<String>()
        repeat(n) { i ->
            each(i)
            m.step(540f, 1500f, 12f, 1080f, 2340f)
            val s = m.motion()
            if (seen.lastOrNull() != s) seen.add(s)
        }
        return seen
    }

    private val look = Look.Values()

    @Test
    fun `센서는 보일 때만 걸고 숨김 파괴 때 푼다`() {
        val r = make()
        assertFalse(shadowOf(sm).hasListener(r.sense))
        r.shown(look)
        assertTrue("보이면 건다", shadowOf(sm).hasListener(r.sense))
        r.hidden()
        assertFalse("숨으면 푼다", shadowOf(sm).hasListener(r.sense))
        r.shown(look)
        assertTrue(shadowOf(sm).hasListener(r.sense))
        r.stop()                                  // onSurfaceDestroyed · onDestroy
        assertFalse("죽을 때 푼다", shadowOf(sm).hasListener(r.sense))
    }

    @Test
    fun `캐릭터를 껐거나 폰 움직임 스위치를 끄면 안 건다`() {
        val r = make()
        r.shown(look.copy(mascot = false))
        assertFalse(shadowOf(sm).hasListener(r.sense))
        r.hidden()
        PhoneSense.setEnabled(ctx, false)
        r.shown(look)
        assertFalse(shadowOf(sm).hasListener(r.sense))
        // 보이는 동안 스위치를 켜면 다음 확인 때 건다
        PhoneSense.setEnabled(ctx, true)
        now += WallpaperReactions.CHECK_MS
        r.tick(look)
        assertTrue(shadowOf(sm).hasListener(r.sense))
        PhoneSense.setEnabled(ctx, false)
        now += WallpaperReactions.CHECK_MS
        r.tick(look)
        assertFalse("끄면 다음 확인 때 푼다", shadowOf(sm).hasListener(r.sense))
    }

    @Test
    fun `기울기가 클로디에게 가서 미끄러지고 판 속에서는 안 간다`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown(look)
        val seen = steps(m, 40) { r.onTilt(-6f, 7.5f, 0f) }   // 39°
        assertTrue("$seen", m.phoneDebug().sliding || "허우적" in seen || "꽈당" in seen)

        val m2 = Mascot().also { it.onHatch = {} }
        val r2 = make(m2)
        playing = true
        steps(m2, 40) { r2.onTilt(-6f, 7.5f, 0f); r2.onShake(2f) }
        assertFalse(m2.phoneDebug().sliding)
        assertEquals(0f, m2.phoneDebug().dizzy, 0.001f)
    }

    @Test
    fun `홈에서는 흔들면 기절하고 진동 잠금화면은 헤롱까지 진동 없음`() {
        val home = Mascot().also { it.onHatch = {} }
        val r = make(home)
        r.shown(look)
        val seen = steps(home, 200) { if (it % 3 == 0 && !home.debug().fainted && !home.hasEgg) r.onShake(1.5f) }
        assertTrue("$seen", "기절" in seen)
        assertTrue("기절은 두 번 진동: $buzzed", Haptic.Kind.DOUBLE in buzzed)

        buzzed.clear()
        locked = true
        val lock = Mascot().also { it.onHatch = {} }
        val r2 = make(lock)
        r2.shown(look)
        val seen2 = steps(lock, 200) { if (it % 3 == 0) r2.onShake(2.5f) }
        assertTrue("$seen2", "헤롱" in seen2)
        assertFalse("$seen2", "기절" in seen2)
        assertFalse(lock.hasEgg)
        lock.press(); lock.release()               // 잠금화면 톡이 와도
        steps(lock, 5)
        assertTrue("잠금화면은 진동 없음: $buzzed", buzzed.isEmpty())
    }

    @Test
    fun `두 번 톡은 깡충 느린 두 톡은 아님`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown(look)
        steps(m, 30)
        m.press(); r.tapped(); m.release()
        now += 150
        m.press(); r.tapped(); m.release()
        assertTrue("두 번 톡 진동: $buzzed", Haptic.Kind.CLICK in buzzed)

        buzzed.clear()
        val m2 = Mascot().also { it.onHatch = {} }
        val r2 = make(m2)
        r2.shown(look)
        m2.press(); r2.tapped(); m2.release()
        now += 800
        m2.press(); r2.tapped(); m2.release()
        assertFalse("느린 두 톡은 깡충이 아니다: $buzzed", Haptic.Kind.CLICK in buzzed)
    }

    @Test
    fun `5분 넘게 숨었다 보이면 인사 잠깐이면 안 함`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown(look)
        steps(m, 30)
        r.hidden()
        now += 60_000
        m.rest(); r.shown(look)
        assertFalse("1분은 인사 안 함", "인사" in steps(m, 10))
        r.hidden()
        now += WallpaperReactions.GREET_AWAY_MS + 1
        m.rest(); r.shown(look)
        val back = steps(m, 10)
        assertTrue("$back", "인사" in back)
    }

    @Test
    fun `충전기 꽂은 순간 먹기 한 번`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown(look)
        steps(m, 10)
        plugged = true
        now += WallpaperReactions.CHECK_MS - 1
        r.tick(look)
        assertFalse("확인 간격 전에는 안 봄", "먹기" in steps(m, 1))
        now += 1
        r.tick(look)
        assertEquals("먹기", steps(m, 1).single())
        val later = steps(m, 400) { now += 100; r.tick(look) }
        assertEquals("계속 먹지 않는다: $later", 1, later.count { it == "먹기" })
    }

    @Test
    fun `입력이 없으면 예전과 똑같이 그린다`() {
        val a = Mascot().also { it.onHatch = {} }
        val b = Mascot().also { it.onHatch = {} }
        val r = make(b)
        r.shown(look)
        val ca = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        val cb = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        repeat(200) {
            now += 33
            r.tick(look)
            a.step(540f, 1500f, 12f, 1080f, 2340f)
            b.step(540f, 1500f, 12f, 1080f, 2340f)
        }
        a.draw(Canvas(ca), 540f, 1500f, 12f, Color.rgb(217, 119, 87), Color.WHITE)
        b.draw(Canvas(cb), 540f, 1500f, 12f, Color.rgb(217, 119, 87), Color.WHITE)
        assertTrue(ca.sameAs(cb))
        r.hidden()                                 // 숨을 때 잊는 기울기도 그림을 바꾸지 않는다
        b.step(540f, 1500f, 12f, 1080f, 2340f)
        a.step(540f, 1500f, 12f, 1080f, 2340f)
        assertEquals(a.motion(), b.motion())
    }
}
