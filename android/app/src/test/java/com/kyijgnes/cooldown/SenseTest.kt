package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.hardware.Sensor
import android.hardware.SensorManager
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.sense.PhoneSense
import com.kyijgnes.cooldown.sense.PlugEdge
import com.kyijgnes.cooldown.sense.ShakeDetector
import com.kyijgnes.cooldown.sense.Tilt
import com.kyijgnes.cooldown.wallpaper.Mascot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSensor
import java.io.File
import kotlin.math.PI
import kotlin.math.sin

/**
 * 폰 몸짓 읽기(`sense/PhoneSense`·`Haptic`)와 **클로디(도트)도 같은 입력에 반응하는가**(12-02 확정 결정).
 * 캐릭터 쪽 반응은 `BuddyTest`. 미리보기 그림은 `build/미리보기/클로디_*.png`.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class SenseTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }

    // ---------------------------------------------------------------- 계산 (안드로이드 없이 도는 부분)

    @Test
    fun `기울기 단계 - 손떨림 기우뚱 미끄러짐 거꾸로 눕힘`() {
        assertEquals(Tilt.Level.NONE, Tilt.of(0f, 9.8f, 0f).level)
        assertEquals(Tilt.Level.NONE, Tilt.of(-1f, 9.8f, 0f).level)            // 6°
        val lean = Tilt.of(-2.5f, 9.4f, 0f)                                      // 15°
        assertEquals(Tilt.Level.LEAN, lean.level)
        assertEquals("오른쪽이 낮다", 1, lean.side)
        assertEquals(-1, Tilt.of(2.5f, 9.4f, 0f).side)
        assertEquals(Tilt.Level.SLIDE, Tilt.of(-6f, 7.5f, 0f).level)            // 39°
        assertEquals(Tilt.Level.SLIDE, Tilt.of(9.8f, 0f, 0f).level)             // 옆으로 눕혀 듦 (90°)
        assertEquals(Tilt.Level.UPSIDE, Tilt.of(0f, -9.8f, 0f).level)
        assertEquals("책상 위", Tilt.Level.FLAT, Tilt.of(0f, 0f, 9.8f).level)
        assertEquals("살짝 기운 책상", Tilt.Level.FLAT, Tilt.of(-3f, 1f, 9.3f).level)
        assertEquals("값 없음", Tilt.Level.FLAT, Tilt.of(0f, 0f, 0f).level)
        // 세워 든 채 화면을 뒤로 젖혀도(눕히기 전까지) 좌우 각도로만 본다
        assertEquals(Tilt.Level.LEAN, Tilt.of(-1.6f, 6.5f, 7f).level)
    }

    /** 50Hz 로 흔드는 가속도 (세워 든 폰을 좌우로 `hz` 번/초, 세기 `amp` m/s²) 를 넣고 흔들기 횟수를 센다. */
    private fun shakes(amp: Float, hz: Float, seconds: Float, det: ShakeDetector = ShakeDetector()): List<Float> {
        val got = ArrayList<Float>()
        val n = (seconds * 50).toInt()
        for (i in 0 until n) {
            val t = i / 50f
            val ax = amp * sin(2 * PI * hz * t).toFloat()
            val hit = det.feed(ax, 9.8f, 0.3f, (t * 1000).toLong())
            if (hit > 0f) got.add(hit)
        }
        return got
    }

    @Test
    fun `흔들기는 세게 방향을 바꿔야 센다`() {
        val hard = shakes(25f, 3.5f, 2f)
        assertTrue("세게 흔들면 여러 번: $hard", hard.size >= 5)
        assertTrue("세기는 1~2.5: $hard", hard.all { it in 1f..2.5f })
        assertTrue("걷기만큼 흔들림은 안 센다", shakes(4f, 2f, 3f).isEmpty())
        assertTrue("느리게 크게 흔드는 건 안 센다(0.6초 안에 세 번이 안 됨)", shakes(25f, 0.6f, 4f).isEmpty())
        // 한 번 툭 치기
        val det = ShakeDetector()
        var got = 0f
        for (i in 0 until 100) {
            val ax = if (i == 50) 30f else 0f
            got += det.feed(ax, 9.8f, 0f, i * 20L)
        }
        assertEquals("툭 한 번은 흔들기가 아니다", 0f, got, 0f)
    }

    @Test
    fun `흔드는 동안 기울기는 미끄러질 만큼 출렁이지 않는다`() {
        val det = ShakeDetector()
        for (i in 0 until 150) {
            val t = i / 50f
            det.feed(25f * sin(2 * PI * 3.5 * t).toFloat(), 9.8f, 0.3f, (t * 1000).toLong())
            if (i > 25) {
                val g = det.slow
                assertTrue("$i: ${g.toList()}", Tilt.of(g[0], g[1], g[2]).level != Tilt.Level.SLIDE)
            }
        }
    }

    @Test
    fun `충전기는 꽂은 순간만 먹기`() {
        val e = PlugEdge()
        assertFalse(e.update(false))
        assertTrue(e.update(true))
        assertFalse("계속 먹지 않는다", e.update(true))
        assertFalse(e.update(false))
        assertTrue(e.update(true))
        assertTrue("꽂힌 채 처음 보일 때도 한 번", PlugEdge().update(true))
    }

    // ---------------------------------------------------------------- 안드로이드 쪽

    @Test
    fun `가속도계는 start 에서 걸고 stop 에서 푼다`() {
        val sm = ctx.getSystemService(Context.SENSOR_SERVICE) as SensorManager
        shadowOf(sm).addSensor(ShadowSensor.newInstance(Sensor.TYPE_ACCELEROMETER))
        val tilts = ArrayList<FloatArray>()
        var shook = 0
        val s = PhoneSense(ctx, object : PhoneSense.Listener {
            override fun onTilt(gx: Float, gy: Float, gz: Float) { tilts.add(floatArrayOf(gx, gy, gz)) }
            override fun onShake(strength: Float) { shook++ }
        })
        assertFalse(shadowOf(sm).hasListener(s))
        assertTrue(s.start())
        assertTrue(shadowOf(sm).hasListener(s))
        assertTrue("두 번 걸어도 하나", s.start())
        s.stop()
        assertFalse(shadowOf(sm).hasListener(s))
        s.stop()                                     // 여러 번 불러도 된다
        for (i in 0 until 100) s.feed(25f * sin(2 * PI * 3.5 * i / 50f).toFloat(), 9.8f, 0f, i * 20L)
        assertEquals(100, tilts.size)
        assertTrue(shook > 0)
    }

    @Test
    fun `센서가 없는 폰에서는 조용히 넘어간다`() {
        val s = PhoneSense(ctx, object : PhoneSense.Listener {
            override fun onTilt(gx: Float, gy: Float, gz: Float) = Unit
            override fun onShake(strength: Float) = Unit
        })
        assertFalse(s.start())
        s.stop()
    }

    @Test
    fun `스위치 - 폰 움직임은 기본 켬 진동은 기본 끔`() {
        assertTrue(PhoneSense.enabled(ctx))
        assertFalse(Haptic.enabled(ctx))
        assertFalse("스위치가 꺼져 있으면 안 낸다", Haptic.vibrate(ctx, Haptic.Kind.TICK))
        PhoneSense.setEnabled(ctx, false)
        Haptic.setEnabled(ctx, true)
        assertFalse(PhoneSense.enabled(ctx))
        assertTrue(Haptic.enabled(ctx))
        assertFalse("충전 상태를 읽을 수 있다", PhoneSense.charging(ctx))
    }

    // ---------------------------------------------------------------- 클로디(도트)도 같은 반응

    private fun claudi(): Mascot = Mascot().also { it.onHatch = {} }

    private fun steps(m: Mascot, n: Int, c: Canvas? = null, each: (Int) -> Unit = {}): List<String> {
        val seen = ArrayList<String>()
        repeat(n) { i ->
            each(i)
            m.step(540f, 1500f, 12f, 1080f, 2340f)
            if (c != null) m.draw(c, 540f, 1500f, 12f, Color.rgb(217, 119, 87), Color.WHITE)
            val now = m.motion()
            if (seen.lastOrNull() != now) seen.add(now)
        }
        return seen
    }

    @Test
    fun `클로디도 흔들면 어질 헤롱 기절 뒤 공룡알`() {
        val m = claudi()
        val seen = steps(m, 200) { if (it % 3 == 0 && !m.debug().fainted && !m.hasEgg) m.shake(1.5f) }
        assertEquals("$seen", listOf("어질", "헤롱", "기절"), seen.filter { it in setOf("어질", "헤롱", "기절") }.take(3))
        assertTrue(m.hasEgg)
    }

    @Test
    fun `클로디도 낮잠 중 흔들면 깬다`() {
        val m = claudi()
        m.poseForPreview("nap")
        steps(m, 3)
        m.shake(2f)
        assertEquals("깸", steps(m, 3).first())
        assertEquals(0f, m.phoneDebug().dizzy, 0.001f)
    }

    @Test
    fun `클로디도 기울이면 기우뚱 미끄러져 꽈당 바로 하면 걸어 돌아옴`() {
        val m = claudi()
        steps(m, 20) { m.tilt(-2.5f, 9.4f, 0f) }
        assertTrue(m.phoneDebug().lean < -0.2f)
        val slid = steps(m, 200) { m.tilt(-6f, 7.5f, 0f) }
        assertTrue("$slid", "허우적" in slid && "꽈당" in slid)
        val back = steps(m, 400) { m.tilt(0f, 9.8f, 0f) }
        assertTrue("$back", "걷기" in back)
        assertEquals(0f, m.phoneDebug().x, 0.001f)
        steps(m, 60) { m.tilt(-3f, 0.5f, 9.3f) }
        assertEquals("눕힌 폰은 무반응", 0f, m.phoneDebug().lean, 0.001f)
    }

    @Test
    fun `클로디도 끌고 던지고 쓸고 두 번 톡 먹기 인사`() {
        val m = claudi()
        steps(m, 2)
        assertTrue(m.dragStart())
        assertEquals(listOf("끌림"), steps(m, 5) { m.dragTo(700f, 1300f) })
        m.dragEnd(4000f, -2500f)
        val hard = steps(m, 300)
        assertTrue("$hard", hard.indexOf("날아감") in 0 until hard.indexOf("꽈당"))
        steps(m, 400)
        m.rub()
        assertEquals("간지럼", steps(m, 2).first())
        steps(m, 100)
        m.press(); m.release(); m.doubleTap()
        assertEquals("깡충", steps(m, 2).first())
        steps(m, 100)
        m.feed()
        assertEquals("클로디도 먹는다", "먹기", steps(m, 2).first())
        steps(m, 100)
        m.rest(); m.greet()
        assertEquals("인사", steps(m, 2).first())
    }

    @Test
    fun `클로디 미리보기 그림을 남긴다`() {
        val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        fun shot(name: String, setup: (Mascot) -> Unit, frames: Int, each: (Mascot, Int) -> Unit = { _, _ -> }) {
            val m = claudi()
            steps(m, 3)
            setup(m)
            val c = Canvas(bmp)
            repeat(frames) { i ->
                each(m, i)
                bmp.eraseColor(Color.rgb(250, 249, 245))
                m.step(540f, 1500f, 12f, 1080f, 2340f)
                m.draw(c, 540f, 1500f, 12f, Color.rgb(217, 119, 87), Color.WHITE, Color.rgb(230, 170, 60))
            }
            File(out, "클로디_$name.png").outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
        shot("기우뚱", {}, 25) { m, _ -> m.tilt(-2.8f, 9.3f, 0f) }
        shot("미끄러짐", {}, 20) { m, _ -> m.tilt(-6f, 7.5f, 0f) }
        shot("어질", { it.shake(1.5f) }, 6)
        shot("헤롱", { it.shake(2f); it.shake(2f); it.shake(1.5f) }, 6)
        shot("끌림", { it.dragStart() }, 6) { m, _ -> m.dragTo(700f, 1250f) }
        shot("꽈당", { it.dragStart(); it.dragTo(700f, 1000f); it.dragEnd(5000f, 0f) }, 60)
        shot("간지럼", { it.rub() }, 8)
        shot("먹기", { it.feed() }, 8)
    }
}
