package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.sense.PhoneSense
import com.kyijgnes.cooldown.sense.PlugEdge
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.MascotSprite
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import kotlin.math.abs
import kotlin.math.hypot

/**
 * 캐릭터 화면의 **놀이터** (2026-12-02, `docs/모바일 캐릭터 설계.md` 3절 「앱 캐릭터 화면」 칸).
 *
 * 모든 입력이 다 되는 유일한 곳이다: 톡 · 두 번 톡 · 박자 톡 · 길게 누르기 · 쓸기 · 끌기 · 던지기 ·
 * 기울이기 · 거꾸로 · 흔들기. 손가락 판정은 [StageTouch] 가, 몸(가속도계)은 [PhoneSense] 가 맡고
 * 둘 다 같은 `Mascot` 에 넣는다. 첫 화면 클로디(`ClaudiView`)도 같은 [StageTouch] 를 던지기 없이 쓴다.
 *
 * - 캐릭터 크기는 배경화면의 1.3배쯤(확정 결정, 팩 그대로): 칸 = 화면 폭 / 95 × 1.3.
 * - 센서는 **보일 때만**: 화면이 `resume()`/`pause()` 를 부른다. 「폰 움직임에 반응」이 꺼져 있으면 안 건다.
 * - 진동은 `Haptic.play`(스위치와 폰 「터치 진동」을 그쪽이 본다). 해 본 놀이는 `BuddyPack.markPlayed`.
 */
class BuddyStageView(ctx: Context, attrs: AttributeSet? = null) : View(ctx, attrs) {

    val mascot = Mascot()
    private val pal = Palette(ctx)
    /** 도트 한 칸(px) — 배경화면(`WallpaperArt.mascotCell`)의 1.3배. */
    val u = WallpaperArt.mascotCell(ctx.resources.displayMetrics.widthPixels.toFloat()) * SCALE
    private val floor = Paint().apply {
        color = pal.line
        strokeWidth = 2f * ctx.resources.displayMetrics.density
    }
    private var running = false
    private var lastStep = 0L
    private val tick = Runnable { invalidate() }
    private val plug = PlugEdge()

    /** 처음 해 본 놀이 — 화면이 놀이 칸 칩을 채운다. */
    var onNewPlay: ((String) -> Unit)? = null

    /** 캐릭터를 톡 눌렀다(끌기·쓸기·알 깨기는 아님). 화면이 새로고침을 건다. */
    var onTap: (() -> Unit)? = null

    val sense = PhoneSense(ctx, object : PhoneSense.Listener {
        override fun onTilt(gx: Float, gy: Float, gz: Float) = mascot.tilt(gx, gy, gz)
        override fun onShake(strength: Float) = mascot.shake(strength)
    })

    val touch = StageTouch(mascot, object : StageTouch.Place {
        override fun cx() = this@BuddyStageView.cx()
        override fun cy() = this@BuddyStageView.cy()
        override fun u() = u
    }, fling = true)

    init {
        mascot.onHaptic = { Haptic.play(this, it) }
        mascot.onPlay = { play -> if (BuddyPack.markPlayed(context, play)) onNewPlay?.invoke(play) }
        isClickable = true
    }

    /** 보일 때 — 걸음을 다시 밟고, 스위치가 켜져 있으면 센서를 건다. 오랜만이면 인사, 막 꽂았으면 먹기. */
    fun resume() {
        running = true
        if (!mascot.dino) {
            mascot.rest()
            val now = System.currentTimeMillis()
            if (hiddenAt == 0L || now - hiddenAt >= GREET_AFTER_MS) mascot.greet()
            if (plug.update(PhoneSense.charging(context))) mascot.feed()
        }
        sensing(PhoneSense.enabled(context))
        lastStep = System.nanoTime()
        invalidate()
    }

    /** 숨을 때 — 센서를 풀고 걸음을 멈춘다. 손가락에 매달려 있던 것은 내려놓는다. */
    fun pause() {
        running = false
        removeCallbacks(tick)
        sense.stop()
        touch.cancel()
        hiddenAt = System.currentTimeMillis()
    }

    /** 「폰 움직임에 반응」 스위치가 곧바로 먹게 — 보이는 동안만 건다. */
    fun sensing(on: Boolean) {
        if (on && running) sense.start() else sense.stop()
        if (!on) mascot.tilt(0f, UPRIGHT_G, 0f)   // 기운 채로 멈추지 않게 바로 세운다
    }

    /** 캐릭터 한가운데 — 가로 가운데, 발이 바닥 줄에 닿게. */
    fun cx() = width / 2f
    fun cy() = height - (MascotSprite.ROWS / 2f + FLOOR_CELLS) * u

    override fun onDraw(c: Canvas) {
        BuddyPack.sync(context, mascot)
        if (running) {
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
        val fy = cy() + (MascotSprite.ROWS / 2f + FLOOR_UNDER) * u   // 발 바로 밑
        c.drawLine(u, fy, width - u, fy, floor)
        mascot.draw(c, cx(), cy(), u, pal.coral, pal.bg, pal.amber, pal.label, pal.green, pal.red, pal.title)
        PetRefresh.drawBeside(c, PetRefresh.mark(PetRefresh.Place.APP), mascot, cx(), cy(), u, pal)
    }

    override fun onTouchEvent(ev: MotionEvent): Boolean {
        val took = touch.onEvent(ev.actionMasked, ev.x, ev.y, ev.eventTime)
        if (took && ev.actionMasked == MotionEvent.ACTION_DOWN) {
            parent?.requestDisallowInterceptTouchEvent(true)   // 끄는 동안 스크롤이 채 가지 않게
        }
        if (took && ev.actionMasked == MotionEvent.ACTION_UP && touch.lastWasTap) {
            onTap?.invoke()
            performClick()
        }
        return took
    }

    override fun performClick(): Boolean = super.performClick()

    /** 테스트 — 폰 없이 몇 걸음 굴린다. */
    fun stepForPreview(frames: Int) {
        repeat(frames) { mascot.step(cx(), cy(), u, width.toFloat(), height.toFloat()) }
    }

    companion object {
        const val SCALE = 1.3f
        const val FLOOR_CELLS = 2f
        private const val FLOOR_UNDER = 0.8f
        private const val UPRIGHT_G = 9.8f
        private const val FRAME_MS = 33L
        private const val FRAME_NS = 33_333_333L
        private const val GREET_AFTER_MS = 5 * 60_000L

        /** 캐릭터 화면이 마지막으로 숨은 때 (화면을 새로 열어도 남게 프로세스에 둔다). 0 = 처음. */
        @Volatile var hiddenAt = 0L
    }
}

/**
 * 손가락 판정 (설계 3-3) — 안드로이드 없이 시험되게 `MotionEvent` 대신 (동작, x, y, 시각 ms) 를 받는다.
 *
 * - **톡**: 누르는 순간 `press()`(박자 콤보 손맛 그대로). 떼면 `release()` — 꾹 누르고 있으면 눌렸다가 튕긴다.
 * - **두 번 톡**: 앞 톡을 뗀 뒤 [DOUBLE_MS] 안에 가까이서 또 누르면 두 번째 `press()` 뒤 `doubleTap()`.
 * - **끌기**: 들어 올리듯 세로로 키의 1/4 넘게 움직이거나, 옆으로 몸 반쪽 넘게 나가면 `dragStart()`.
 *   몸 위에서 옆으로만 문지르는 것은 끌기로 안 본다(쓸기와 안 헷갈리게).
 * - **쓸기**: 끌기 전, 몸 위에서 [RUB_MS] 안에 좌우를 세 번 바꾸면 `rub()`. 세로로 키의 1/4 넘게 움직였으면 안 친다.
 * - **던지기**: 놓는 순간의 손 빠르기(마지막 [VEL_MS] 동안)를 `dragEnd` 로. `fling` 이 거짓이면(첫 화면) 0 으로 놓는다.
 */
class StageTouch(private val mascot: Mascot, private val at: Place, private val fling: Boolean) {

    /** 캐릭터를 그리는 자리 — 뷰가 매번 알려 준다(크기가 바뀔 수 있다). */
    interface Place {
        fun cx(): Float
        fun cy(): Float
        fun u(): Float
    }

    private var holding = false
    private var dragging = false
    private var downX = 0f
    private var downY = 0f
    private var wandered = false              // 누른 뒤 키의 1/4 넘게 움직였거나 쓸었다 (톡이 아님)
    private var lastTapUp = -1L
    private var lastTapX = 0f
    private var lastTapY = 0f
    // 쓸기
    private var rubDir = 0
    private var rubAnchor = 0f
    private val turns = ArrayList<Long>()
    private var minY = 0f
    private var maxY = 0f
    // 던지기 빠르기
    private val trail = ArrayDeque<FloatArray>()   // [x, y, ms]

    /** 방금 뗀 것이 톡(끌기·쓸기가 아님)이었나. */
    var lastWasTap = false
        private set

    val isDragging get() = dragging

    /** 캐릭터 키(px) — 캐릭터면 `BUDDY_H`, 클로디면 도트 줄 수. */
    private fun tall(): Float = (if (mascot.buddy != null) BUDDY_H else MascotSprite.ROWS.toFloat()) * at.u()

    /** 받은 것이면 참 (빈 곳 누르기는 안 받아 스크롤 등이 가져간다). */
    fun onEvent(action: Int, x: Float, y: Float, ms: Long): Boolean = when (action) {
        MotionEvent.ACTION_DOWN -> down(x, y, ms)
        MotionEvent.ACTION_MOVE -> { if (holding) move(x, y, ms); holding }
        MotionEvent.ACTION_UP -> { val h = holding; if (h) up(x, y, ms); h }
        MotionEvent.ACTION_CANCEL -> { val h = holding; cancel(); h }
        else -> holding
    }

    fun down(x: Float, y: Float, ms: Long): Boolean {
        val u = at.u()
        if (mascot.hitsEgg(at.cx(), at.cy(), u, x, y)) {   // 알부터 — 캐릭터 곁이라 겹칠 수 있다
            mascot.crackEgg()
            lastWasTap = false
            return false
        }
        if (!mascot.hits(at.cx(), at.cy(), u, x, y)) return false
        holding = true
        dragging = false
        lastWasTap = false
        downX = x; downY = y
        wandered = false
        minY = y; maxY = y
        rubDir = 0; rubAnchor = x
        turns.clear()
        trail.clear()
        trail.addLast(floatArrayOf(x, y, ms.toFloat()))
        val again = lastTapUp >= 0 && ms - lastTapUp <= DOUBLE_MS && hypot(x - lastTapX, y - lastTapY) <= tall() / 2f
        mascot.press()
        if (again) {
            mascot.doubleTap()
            lastTapUp = -1L                    // 세 번째 톡은 다시 한 번 톡부터
        }
        return true
    }

    fun move(x: Float, y: Float, ms: Long) {
        trail.addLast(floatArrayOf(x, y, ms.toFloat()))
        while (trail.size > 2 && ms - trail.first()[2] > VEL_MS) trail.removeFirst()
        if (dragging) {
            mascot.dragTo(x, y)
            return
        }
        minY = minOf(minY, y); maxY = maxOf(maxY, y)
        val quarter = tall() / 4f
        if (hypot(x - downX, y - downY) > quarter) wandered = true
        val lifted = maxY - minY > quarter
        if (!lifted) watchRub(x, ms)
        val sideways = abs(x - downX) > tall() / 2f
        if (lifted || sideways) {
            if (mascot.dragStart()) {
                dragging = true
                mascot.dragTo(x, y)
            }
        }
    }

    /** 좌우 방향 바뀜을 센다 — 칸 하나 넘게 되돌아와야 바뀐 것으로 친다(손떨림 걸러 내기). */
    private fun watchRub(x: Float, ms: Long) {
        val step = at.u()
        val dir = when {
            x - rubAnchor > step -> 1
            rubAnchor - x > step -> -1
            else -> 0
        }
        if (dir == 0) return
        if (rubDir != 0 && dir != rubDir) turns.add(ms)
        rubAnchor = x
        rubDir = dir
        while (turns.isNotEmpty() && ms - turns[0] > RUB_MS) turns.removeAt(0)
        if (turns.size >= RUB_TURNS) {
            mascot.rub()
            wandered = true
            turns.clear()
        }
    }

    fun up(x: Float, y: Float, ms: Long) {
        holding = false
        if (dragging) {
            dragging = false
            val first = trail.firstOrNull()
            val dt = first?.let { (ms - it[2]) / 1000f } ?: 0f
            val (vx, vy) = if (fling && first != null && dt > 0.005f) {
                (x - first[0]) / dt to (y - first[1]) / dt
            } else 0f to 0f
            mascot.dragEnd(vx, vy)
            lastTapUp = -1L
            return
        }
        mascot.release()
        lastWasTap = !wandered && hypot(x - downX, y - downY) <= tall() / 4f
        if (lastWasTap) { lastTapUp = ms; lastTapX = x; lastTapY = y } else lastTapUp = -1L
    }

    /** 손가락을 빼앗겼다(스크롤·화면 숨김) — 매달린 것은 그 자리에 내려놓고, 눌린 것은 편다. */
    fun cancel() {
        if (dragging) mascot.dragEnd(0f, 0f) else if (holding) mascot.cancel()
        holding = false
        dragging = false
    }

    companion object {
        const val DOUBLE_MS = 350L
        const val RUB_MS = 800L
        const val RUB_TURNS = 3
        const val VEL_MS = 100L
        /** `Mascot.BUDDY_H` 와 같은 값 (그쪽은 비공개). */
        const val BUDDY_H = 13f
    }
}
