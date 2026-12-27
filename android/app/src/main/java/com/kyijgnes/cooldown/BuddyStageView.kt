package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.os.SystemClock
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import com.kyijgnes.cooldown.play.PlayArt
import com.kyijgnes.cooldown.play.PlayStage
import com.kyijgnes.cooldown.play.PlayWords
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.sense.PhoneSense
import com.kyijgnes.cooldown.sense.PlugEdge
import com.kyijgnes.cooldown.sense.ShakeTurns
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.MascotSprite
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import kotlin.math.abs
import kotlin.math.hypot

/**
 * 캐릭터 화면의 **놀이터** (2026-12-02, `docs/모바일 캐릭터 설계.md` 3절 「앱 캐릭터 화면」 칸).
 *
 * 모든 입력이 다 되는 유일한 곳이다: 톡 · 두 번 톡 · 박자 톡 · 길게 누르기 · 쓸기 · 끌기 · 끌며 흔들기 ·
 * 던지기. 손가락 판정은 [StageTouch] 가 맡아 `Mascot` 에 넣는다. 첫 화면 클로디(`ClaudiView`)도 같은 [StageTouch] 를 던지기 없이 쓴다.
 *
 * - 캐릭터 크기는 배경화면의 1.3배쯤(확정 결정, 팩 그대로): 칸 = 화면 폭 / 95 × 1.3.
 * - 물건·옷장·차림·비(12-28)는 놀이 무대가 맡고 여기는 [PlaySpot] 으로 잇기만 한다. 놀이가 없는 캐릭터와 클로디는 전과 같다.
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

    val touch = StageTouch(mascot, object : StageTouch.Place {
        override fun cx() = this@BuddyStageView.cx()
        override fun cy() = this@BuddyStageView.cy()
        override fun u() = u
    }, fling = true)

    val play = PlaySpot(mascot, touch, pal, PlayStage.Hands.ALL)

    init {
        mascot.onHaptic = { Haptic.play(this, it) }
        mascot.onPlay = { play -> if (BuddyPack.markPlayed(context, play)) onNewPlay?.invoke(play) }
        isClickable = true
    }

    /** 보일 때 — 걸음을 다시 밟는다. 오랜만이면 인사, 막 꽂았으면 먹기. */
    fun resume() {
        running = true
        if (!mascot.dino) {
            mascot.rest()
            val now = System.currentTimeMillis()
            if (hiddenAt == 0L || now - hiddenAt >= GREET_AFTER_MS) mascot.greet()
            if (plug.update(PhoneSense.charging(context))) mascot.feed()
        }
        lastStep = System.nanoTime()
        invalidate()
    }

    /** 숨을 때 — 걸음을 멈춘다. 손가락에 매달려 있던 것은 내려놓는다. */
    fun pause() {
        running = false
        removeCallbacks(tick)
        play.hide()
        hiddenAt = System.currentTimeMillis()
    }

    /** 캐릭터 한가운데 — 가로 가운데, 발이 바닥 줄에 닿게. */
    fun cx() = width / 2f
    fun cy() = height - (MascotSprite.ROWS / 2f + FLOOR_CELLS) * u

    override fun onDraw(c: Canvas) {
        BuddyPack.sync(context, mascot)
        play.frame(context, cx(), cy(), u, width.toFloat(), height.toFloat(), running, side = u)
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
        play.stage?.drawBack(c)
        mascot.draw(c, cx(), cy(), u, pal.coral, pal.bg, pal.amber, pal.label, pal.green, pal.red, pal.title)
        play.stage?.drawFront(c)
        PetRefresh.drawBeside(c, PetRefresh.mark(PetRefresh.Place.APP), mascot, cx(), cy(), u, pal)
    }

    override fun onTouchEvent(ev: MotionEvent): Boolean {
        val took = play.touch(ev)
        if (took && ev.actionMasked == MotionEvent.ACTION_DOWN) {
            parent?.requestDisallowInterceptTouchEvent(true)   // 끄는 동안 스크롤이 채 가지 않게
        }
        if (play.tapped) {
            onTap?.invoke()
            performClick()
        }
        return took
    }

    /** 놀이 칩: 그 놀이를 한 번 보여 준다. 무대가 쥐고 있던 캐릭터는 집을 때처럼 먼저 놓아준다. */
    fun demo(name: String) {
        if (name == "쓸기" || name == "끌기" || name == "던지기") mascot.onPlayGrab?.invoke()
        mascot.demo(name)
    }

    override fun performClick(): Boolean = super.performClick()

    /** 테스트 — 폰 없이 몇 걸음 굴린다. */
    fun stepForPreview(frames: Int) {
        repeat(frames) {
            play.frame(context, cx(), cy(), u, width.toFloat(), height.toFloat(), running, side = u)
            mascot.step(cx(), cy(), u, width.toFloat(), height.toFloat())
        }
    }

    companion object {
        const val SCALE = 1.3f
        const val FLOOR_CELLS = 2f
        private const val FLOOR_UNDER = 0.8f
        private const val FRAME_MS = 33L
        private const val FRAME_NS = 33_333_333L
        private const val GREET_AFTER_MS = 5 * 60_000L

        /** 캐릭터 화면이 마지막으로 숨은 때 (화면을 새로 열어도 남게 프로세스에 둔다). 0 = 처음. */
        @Volatile var hiddenAt = 0L
    }
}

/**
 * 앱 화면의 캐릭터 뷰(놀이터·첫 화면)를 놀이 무대(`PlayStage`)에 잇는 자리. 부르는 차례는 `PlayStage` 머리말 그대로다.
 *
 * 손가락은 무대에 먼저 주고 안 받으면 [StageTouch] 로 간다. 누를 때 받은 쪽이 뗄 때까지 갖는다.
 * 손가락은 처음 닿은 하나만 본다: 그 손가락을 떼면 남은 손가락은 안 본다(물건이 다른 손가락으로 튀지 않게).
 */
class PlaySpot(private val mascot: Mascot, private val finger: StageTouch, private val pal: Palette, private val hands: PlayStage.Hands) {

    /** 지금 캐릭터의 무대. 놀이가 없으면 null. */
    var stage: PlayStage? = null
        private set

    /** 방금 준 손가락 일이 캐릭터 톡으로 끝났나 (새로고침을 걸 때). */
    var tapped = false
        private set

    private var mine = false                  // 이번 손가락은 무대가 받았다
    private var over = false                  // 처음 닿은 손가락을 뗐다
    private var dressed = false               // 누를 때 차림을 입고 있었다

    /** 그리기 전에 프레임마다. `BuddyPack.sync` 뒤, `mascot.step` 앞이다. 마당은 양옆을 `side`(px)만큼 비운다(바닥 줄과 같은 폭). */
    fun frame(ctx: Context, cx: Float, cy: Float, u: Float, w: Float, h: Float, running: Boolean, side: Float = 0f) {
        val was = stage
        val s = PlayStage.sync(was, ctx, mascot, hands)
        if (s !== was) {
            stage = s
            mine = false
            s?.art?.ink = PlayArt.Ink(pal.bg, pal.track, pal.label, pal.title, pal.red)
        }
        if (s == null || !running) return
        s.field(PlayStage.fieldOf(cx - side, cy, u, w - 2 * side, h))
        s.shown()
        s.tick(SystemClock.uptimeMillis())
    }

    /** 화면이 숨는다: 손에 든 것을 내려놓고 마당을 거둔다. */
    fun hide() {
        finger.cancel()
        stage?.hidden()
        mine = false
    }

    fun touch(ev: MotionEvent): Boolean {
        tapped = false
        var action = ev.actionMasked
        if (action == MotionEvent.ACTION_DOWN) over = false
        else if (over) return true
        if (action == MotionEvent.ACTION_POINTER_UP && ev.actionIndex == 0) {
            action = MotionEvent.ACTION_UP
            over = true
        }
        if (action == MotionEvent.ACTION_DOWN) {
            mine = stage?.touch(action, ev.x, ev.y, ev.eventTime) == true
            dressed = !mascot.buddy?.outfit.isNullOrEmpty()
            return mine || finger.onEvent(action, ev.x, ev.y, ev.eventTime)
        }
        if (mine) {
            stage?.touch(action, ev.x, ev.y, ev.eventTime)
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) mine = false
            return true
        }
        val took = finger.onEvent(action, ev.x, ev.y, ev.eventTime)
        // 꾹 눌러 벗긴 누르기는 거기서 끝이라 톡이 아니다
        tapped = took && action == MotionEvent.ACTION_UP && finger.lastWasTap && !(dressed && ev.eventTime - ev.downTime >= HOLD_MS)
        return took
    }

    private companion object {
        const val HOLD_MS = (PlayWords.Tune.STRIP_HOLD * 1000).toLong()
    }
}

/**
 * 손가락 판정 (설계 3-3) — 안드로이드 없이 시험되게 `MotionEvent` 대신 (동작, x, y, 시각 ms) 를 받는다.
 *
 * - **톡**: 누르는 순간 `press()`(박자 콤보 손맛 그대로). 떼면 `release()` — 꾹 누르고 있으면 눌렸다가 튕긴다.
 * - **두 번 톡**: 앞 톡을 뗀 뒤 [DOUBLE_MS] 안에 가까이서 또 누르면 두 번째 `press()` 뒤 `doubleTap()`.
 * - **끌기**: 들어 올리듯 세로로 키의 1/4 넘게 움직이거나, 옆으로 몸 반쪽 넘게 나가면 `dragStart()`.
 *   몸 위에서 옆으로만 문지르는 것은 끌기로 안 본다(쓸기와 안 헷갈리게).
 * - **끌며 흔들기**: 끄는 동안 세게 방향을 바꾼 횟수([ShakeTurns])를 `shake()` 로. 쌓이면 어질 → 헤롱 → 기절(→ 알).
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
    private val shake = ShakeTurns()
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
            shakeAt(x, y, ms)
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
                shake.reset()
                shakeAt(x, y, ms)
            }
        }
    }

    private fun shakeAt(x: Float, y: Float, ms: Long) = mascot.shake(shake.feed(x / at.u(), y / at.u(), ms))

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
