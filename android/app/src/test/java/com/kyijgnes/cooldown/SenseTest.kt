package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.sense.PhoneSense
import com.kyijgnes.cooldown.sense.PlugEdge
import com.kyijgnes.cooldown.sense.ShakeTurns
import com.kyijgnes.cooldown.wallpaper.Mascot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import kotlin.math.PI
import kotlin.math.sin

/**
 * 충전·끌며 흔들기 재기(`sense/PhoneSense`)·진동 스위치와 **클로디(도트)도 같은 입력에 반응하는가**(12-02 확정 결정).
 * 캐릭터 쪽 반응은 `BuddyTest`. 미리보기 그림은 `build/미리보기/클로디_*.png`.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class SenseTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }

    // ---------------------------------------------------------------- 계산 (안드로이드 없이 도는 부분)

    /** 60Hz 로 좌우로 흔든 손끝 (칸, 가운데에서 `amp`, 초에 `hz` 번 오감) — 센 방향 바뀜 수. */
    private fun turns(amp: Float, hz: Float, seconds: Float): Int {
        val s = ShakeTurns()
        return (0 until (seconds * 60).toInt()).sumOf { i ->
            s.feed(amp * sin(2 * PI * hz * i / 60).toFloat(), 0f, i * 1000L / 60)
        }
    }

    @Test
    fun `끌며 흔들기는 크고 빠르게 방향을 바꿔야 센다`() {
        assertTrue("세게 3초: ${turns(15f, 3.5f, 3f)}", turns(15f, 3.5f, 3f) in 18..22)
        assertEquals("잔떨림", 0, turns(3f, 5f, 3f))
        assertEquals("크게 천천히", 0, turns(20f, 0.5f, 4f))
        val s = ShakeTurns()
        assertEquals("한쪽으로 쭉 끌기", 0, (0 until 60).sumOf { s.feed(it * 5f, 0f, it * 16L) })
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
    fun `진동은 기본 끔이고 충전 상태를 읽을 수 있다`() {
        assertFalse(Haptic.enabled(ctx))
        assertFalse("스위치가 꺼져 있으면 안 낸다", Haptic.vibrate(ctx, Haptic.Kind.TICK))
        Haptic.setEnabled(ctx, true)
        assertTrue(Haptic.enabled(ctx))
        assertFalse(PhoneSense.charging(ctx))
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

    private fun shakeHeld(m: Mascot, n: Int): List<String> {
        steps(m, 2)
        assertTrue(m.dragStart())
        return steps(m, n) { if (m.phoneDebug().dragging) { m.dragTo(540f, 1300f); if (it % 4 == 0) m.shake(1) } }
    }

    @Test
    fun `클로디도 끌며 흔들면 어질 헤롱 기절 뒤 공룡알`() {
        val m = claudi()
        val seen = shakeHeld(m, 260)
        assertEquals("$seen", listOf("끌림", "어질", "헤롱", "기절"), seen.take(4))
        assertTrue(m.hasEgg)
        assertEquals("손에서 떨어져 바닥에", 0f, m.phoneDebug().y, 0.001f)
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
        shot("어질", { it.dragStart(); it.shake(12) }, 6) { m, _ -> m.dragTo(700f, 1250f) }
        shot("헤롱", { it.dragStart(); it.shake(24) }, 6) { m, _ -> m.dragTo(700f, 1250f) }
        shot("끌림", { it.dragStart() }, 6) { m, _ -> m.dragTo(700f, 1250f) }
        shot("꽈당", { it.dragStart(); it.dragTo(700f, 1000f); it.dragEnd(5000f, 0f) }, 60)
        shot("간지럼", { it.rub() }, 8)
        shot("먹기", { it.feed() }, 8)
    }
}
