package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperReactions
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * 배경화면(홈·잠금화면)이 두 번 톡·인사·먹기·진동을 클로디에게 잇는가 (캐B, `docs/모바일 캐릭터 설계.md` 3절).
 * 엔진 안 판단은 `WallpaperReactions` 에 있어 서비스 없이 시험한다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class WallpaperReactionsTest {

    private val ctx get() = RuntimeEnvironment.getApplication()

    private var now = 1_000_000L
    private var locked = false
    private var playing = false
    private var plugged = false
    private val buzzed = ArrayList<Haptic.Kind>()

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

    /** 홈의 공룡알 문은 마구 두드리기다. 잠금화면은 진동이 없다. */
    @Test
    fun `홈에서 마구 두드리면 기절하고 알이 나오고 진동 잠금화면은 진동 없음`() {
        val home = Mascot().also { it.onHatch = {} }
        make(home).shown()
        val seen = steps(home, 400) { if (it % 3 == 0 && !home.debug().fainted && !home.hasEgg) { home.press(); home.release() } }
        assertTrue("$seen", "기절" in seen && home.hasEgg)
        assertTrue("기절은 두 번 진동: $buzzed", Haptic.Kind.DOUBLE in buzzed)

        buzzed.clear()
        locked = true
        val lock = Mascot().also { it.onHatch = {} }
        make(lock).shown()
        lock.press(); lock.release()               // 잠금화면 톡이 와도
        steps(lock, 5)
        assertTrue("잠금화면은 진동 없음: $buzzed", buzzed.isEmpty())
    }

    @Test
    fun `공룡 판이 떠 있으면 인사도 먹기도 안 넘긴다`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown()
        r.hidden()
        playing = true
        plugged = true
        now += WallpaperReactions.GREET_AWAY_MS + 1
        r.shown()
        val seen = steps(m, 5)
        assertTrue("$seen", "인사" !in seen && "먹기" !in seen)
    }

    @Test
    fun `두 번 톡은 깡충 느린 두 톡은 아님`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown()
        steps(m, 30)
        m.press(); r.tapped(); m.release()
        now += 150
        m.press(); r.tapped(); m.release()
        assertTrue("두 번 톡 진동: $buzzed", Haptic.Kind.CLICK in buzzed)

        buzzed.clear()
        val m2 = Mascot().also { it.onHatch = {} }
        val r2 = make(m2)
        r2.shown()
        m2.press(); r2.tapped(); m2.release()
        now += 800
        m2.press(); r2.tapped(); m2.release()
        assertFalse("느린 두 톡은 깡충이 아니다: $buzzed", Haptic.Kind.CLICK in buzzed)
    }

    @Test
    fun `5분 넘게 숨었다 보이면 인사 잠깐이면 안 함`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown()
        steps(m, 30)
        r.hidden()
        now += 60_000
        m.rest(); r.shown()
        assertFalse("1분은 인사 안 함", "인사" in steps(m, 10))
        r.hidden()
        now += WallpaperReactions.GREET_AWAY_MS + 1
        m.rest(); r.shown()
        val back = steps(m, 10)
        assertTrue("$back", "인사" in back)
    }

    @Test
    fun `충전기 꽂은 순간 먹기 한 번`() {
        val m = Mascot().also { it.onHatch = {} }
        val r = make(m)
        r.shown()
        steps(m, 10)
        plugged = true
        now += WallpaperReactions.CHECK_MS - 1
        r.tick()
        assertFalse("확인 간격 전에는 안 봄", "먹기" in steps(m, 1))
        now += 1
        r.tick()
        assertEquals("먹기", steps(m, 1).single())
        val later = steps(m, 400) { now += 100; r.tick() }
        assertEquals("계속 먹지 않는다: $later", 1, later.count { it == "먹기" })
    }

    @Test
    fun `입력이 없으면 예전과 똑같이 그린다`() {
        val a = Mascot().also { it.onHatch = {} }
        val b = Mascot().also { it.onHatch = {} }
        val r = make(b)
        r.shown()
        val ca = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        val cb = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        repeat(200) {
            now += 33
            r.tick()
            a.step(540f, 1500f, 12f, 1080f, 2340f)
            b.step(540f, 1500f, 12f, 1080f, 2340f)
        }
        a.draw(Canvas(ca), 540f, 1500f, 12f, Color.rgb(217, 119, 87), Color.WHITE)
        b.draw(Canvas(cb), 540f, 1500f, 12f, Color.rgb(217, 119, 87), Color.WHITE)
        assertTrue(ca.sameAs(cb))
        r.hidden()                                 // 숨는 것도 그림을 바꾸지 않는다
        b.step(540f, 1500f, 12f, 1080f, 2340f)
        a.step(540f, 1500f, 12f, 1080f, 2340f)
        assertEquals(a.motion(), b.motion())
    }
}
