package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.Canvas
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import com.kyijgnes.cooldown.play.PlayStage
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.sense.PhoneSense
import com.kyijgnes.cooldown.sense.PlugEdge
import com.kyijgnes.cooldown.wallpaper.Mascot

/**
 * 앱 첫 화면 제목 옆에 사는 클로디 — 배경화면·꾸미기와 같은 `Mascot` 이다(노는 규칙이 같다).
 *
 * 공룡 점프로 들어가는 길은 배경화면과 같다 — **마구 두드려 기절시키면 알이 굴러 나오고,
 *   톡톡 깨면** 아래 게이지 자리가 판이 된다(`mascot.onHatch` 를 화면이 걸어 둔다).
 *   (처음엔 '아주 오래 꾹' 이었다가 2026-09-26 에 알로 바꿨다. 홈 화면에서 앱을 안 열고 하려고)
 * - 30fps 로 굴린다(`Mascot` 의 프레임 수가 30fps 기준이다). 화면이 안 보이면 멈춘다(`pause`).
 * - 칸 크기는 3dp — 뷰 아래쪽에 앉히고 위는 뛰어오를 자리로 비워 둔다.
 * - 손가락 놀이(2026-12-02, `docs/모바일 캐릭터 설계.md` 3절 「앱 첫 화면」 칸): 톡 · 두 번 톡 · 쓸기 · **자리 안에서** 끌기
 *   (던지기는 자리가 좁아 안 함, 놓으면 그 자리에서 떨어진다) · 끌며 흔들기. 손가락 판정은 캐릭터 화면과 같은 `StageTouch`.
 * - 놀이는 **차림만**(12-28): 입은 차림으로 서고, 파먹기와 꾹 눌러 벗기가 된다. 물건과 옷장은 자리가 없어 안 나온다(`Hands.WEAR`).
 */
class ClaudiView(ctx: Context, attrs: AttributeSet? = null) : View(ctx, attrs) {

    val mascot = Mascot()
    private val pal = Palette(ctx)
    private val u = 3f * ctx.resources.displayMetrics.density
    private var running = false
    private var lastStep = 0L
    private val tick = Runnable { invalidate() }
    private val plug = PlugEdge()
    private var hiddenAt = 0L

    /** 캐릭터를 톡 눌렀다(끌기·쓸기·알 깨기는 아님). 화면이 새로고침을 건다. */
    var onTap: (() -> Unit)? = null

    val touch = StageTouch(mascot, object : StageTouch.Place {
        override fun cx() = this@ClaudiView.cx()
        override fun cy() = this@ClaudiView.cy()
        override fun u() = u
    }, fling = false)

    val play = PlaySpot(mascot, touch, pal, PlayStage.Hands.WEAR)

    init {
        mascot.onHaptic = { Haptic.play(this, it) }
        mascot.onPlay = { BuddyPack.markPlayed(context, it) }
    }

    fun resume() {
        running = true
        if (!mascot.dino) {               // 공룡 점프 중이면 그대로 (판을 접을 때 돌아온다)
            mascot.rest()
            val now = System.currentTimeMillis()
            if (hiddenAt != 0L && now - hiddenAt >= GREET_AFTER_MS) mascot.greet()   // 오랜만에 보임 — 인사
            if (plug.update(PhoneSense.charging(context))) mascot.feed()            // 막 꽂았다 — 먹기
        }
        lastStep = System.nanoTime()
        invalidate()
    }

    fun pause() {
        running = false
        removeCallbacks(tick)
        play.hide()
        hiddenAt = System.currentTimeMillis()
    }

    private fun cx() = width - 8f * u
    private fun cy() = height - 5f * u

    override fun onDraw(c: Canvas) {
        BuddyPack.sync(context, mascot)   // 고른 캐릭터가 클로디 자리에 (옵션에서 바꾸면 곧바로)
        play.frame(context, cx(), cy(), u, width.toFloat(), height.toFloat(), running)
        if (running) {
            // 30fps 로 걸음을 밟는다 — 늦었으면 두 걸음까지 따라잡는다
            val now = System.nanoTime()
            var n = 0
            while (now - lastStep >= FRAME_NS && n < 2) {
                mascot.step(cx(), cy(), u, width.toFloat(), height.toFloat())
                lastStep += FRAME_NS
                n++
            }
            if (now - lastStep >= FRAME_NS) lastStep = now
            postDelayed(tick, FRAME_MS)
        }
        play.stage?.drawBack(c)
        mascot.draw(c, cx(), cy(), u, pal.coral, pal.bg, pal.amber, pal.label, pal.green, pal.red, pal.title)
        play.stage?.drawFront(c)
        PetRefresh.drawBeside(c, PetRefresh.mark(PetRefresh.Place.APP), mascot, cx(), cy(), u, pal)
    }

    override fun onTouchEvent(ev: MotionEvent): Boolean {
        val took = play.touch(ev)
        if (took && ev.actionMasked == MotionEvent.ACTION_DOWN) {
            parent?.requestDisallowInterceptTouchEvent(true)   // 누르고 있는 동안 스크롤이 채 가지 않게
        }
        if (play.tapped) {
            onTap?.invoke()
            performClick()
        }
        return took
    }

    override fun performClick(): Boolean = super.performClick()

    /** 테스트 — 폰 없이 몇 걸음 굴려 그림을 뽑는다. */
    fun stepForPreview(frames: Int) {
        repeat(frames) {
            play.frame(context, cx(), cy(), u, width.toFloat(), height.toFloat(), running)
            mascot.step(cx(), cy(), u, width.toFloat(), height.toFloat())
        }
    }

    private companion object {
        const val FRAME_MS = 33L
        const val FRAME_NS = 33_333_333L
        const val GREET_AFTER_MS = 5 * 60_000L
    }
}
