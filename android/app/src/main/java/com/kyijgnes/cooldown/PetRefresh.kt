package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.os.Handler
import android.os.Looper
import com.kyijgnes.cooldown.wallpaper.Mascot
import java.util.concurrent.atomic.AtomicBoolean

/**
 * 캐릭터를 누르면 값을 새로 받는다 (배경화면·홈 위젯·앱 화면). 놀이 반응은 부르는 쪽이 먼저 낸다.
 *
 * - 연달아 눌러도 한 번: 도는 동안과 사람이 시킨 새로고침이 끝난 지 [GAP_MS] 안에는 다시 부르지 않는다.
 * - 연결 전이거나 인터넷이 끊겼으면 부르지 않고, 못 받아도 오류를 남기지 않는다(놀던 사람에게 오류를 띄우지 않게).
 * - 표시는 누른 곳에만 뜬다: 도는 동안 도는 고리, 받으면 [DONE_MS] 동안 체크. 못 받으면 고리만 사라진다.
 */
object PetRefresh {
    enum class Place { WALLPAPER, WIDGET, APP }
    enum class Mark { RUN, DONE }

    const val GAP_MS = 60_000L
    const val DONE_MS = 1_500L

    private val busy = AtomicBoolean(false)
    @Volatile private var place: Place? = null
    @Volatile private var doneAt = 0L

    /** 시험이 갈아 끼우는 자리. */
    internal var fetch: (Context) -> Boolean = { Refresher.refresh(it, press = true, quiet = true) }
    internal var online: (Context) -> Boolean = { ClaudeWidget.online(it) }
    internal var spawn: (Runnable) -> Unit = { Thread(it).start() }

    /** 지금 눌러서 새로 받을 수 있나. */
    fun due(ctx: Context): Boolean {
        if (busy.get() || Refresher.pressing || !Store.linked(ctx)) return false
        val since = System.currentTimeMillis() - Store.pressedAt(ctx)
        return since !in 0 until GAP_MS && online(ctx)
    }

    /** 자리를 잡는다. 참이면 반드시 [run] 을 부른다. */
    fun begin(ctx: Context, at: Place): Boolean {
        if (!due(ctx) || !busy.compareAndSet(false, true)) return false
        doneAt = 0L
        place = at
        return true
    }

    /** 받아 온다. **블로킹**이라 백그라운드 스레드에서 부른다. */
    fun run(ctx: Context): Boolean {
        var ok = false
        try {
            ok = fetch(ctx.applicationContext)
        } finally {
            if (ok) doneAt = System.currentTimeMillis()
            busy.set(false)
        }
        return ok
    }

    /** 화면이 살아 있는 곳(배경화면·앱)에서 누름. 시작했으면 참, 끝나면 [after] 를 메인 스레드에서 부른다. */
    fun tap(ctx: Context, at: Place, after: () -> Unit = {}): Boolean {
        val app = ctx.applicationContext
        if (!begin(app, at)) return false
        spawn(Runnable {
            try {
                run(app)
            } finally {
                Handler(Looper.getMainLooper()).post { after() }
            }
        })
        return true
    }

    /** 이곳의 캐릭터 옆에 지금 띄울 표시. */
    fun mark(at: Place, now: Long = System.currentTimeMillis()): Mark? = when {
        place != at -> null
        busy.get() -> Mark.RUN
        now - doneAt in 0 until DONE_MS -> Mark.DONE
        else -> null
    }

    // ---------------------------------------------------------------- 그림

    /** 캐릭터 머리 옆에 표시를 그린다. 왼쪽이 화면 밖이면 오른쪽에 둔다. `u` 는 캐릭터 한 칸(px). */
    fun drawBeside(
        c: Canvas, mark: Mark?, mascot: Mascot, cx: Float, cy: Float, u: Float, p: Palette,
        now: Long = System.currentTimeMillis(),
    ) {
        if (mark == null || mascot.dino) return
        val at = mascot.bodyAt()
        val x = cx + at[0] * u
        val left = x - SIDE * u
        draw(c, mark, if (left - 3f * u < 0f) x + SIDE * u else left, cy + (at[1] - HEAD) * u, 1.9f * u, p, now)
    }

    /** 표시 하나. 사진 배경에서도 보이게 바탕 원을 깐다. */
    fun draw(c: Canvas, mark: Mark, x: Float, y: Float, r: Float, p: Palette, now: Long = 0L) {
        val ink = Paint(Paint.ANTI_ALIAS_FLAG)
        ink.color = p.bg
        c.drawCircle(x, y, r * 1.5f, ink)
        ink.style = Paint.Style.STROKE
        ink.strokeCap = Paint.Cap.ROUND
        ink.strokeWidth = r * 0.36f
        if (mark == Mark.RUN) {
            val box = RectF(x - r, y - r, x + r, y + r)
            ink.color = p.track
            c.drawOval(box, ink)
            ink.color = p.title
            c.drawArc(box, (now % TURN_MS) * 360f / TURN_MS, 100f, false, ink)
        } else {
            ink.color = p.green
            c.drawLines(floatArrayOf(
                x - r * 0.8f, y + r * 0.05f, x - r * 0.2f, y + r * 0.65f,
                x - r * 0.2f, y + r * 0.65f, x + r * 0.85f, y - r * 0.6f,
            ), ink)
        }
    }

    /** 시험이 앞 시험의 자취를 지운다. */
    internal fun reset() {
        busy.set(false)
        place = null
        doneAt = 0L
        fetch = { Refresher.refresh(it, press = true, quiet = true) }
        online = { ClaudeWidget.online(it) }
        spawn = { Thread(it).start() }
    }

    private const val TURN_MS = 900L
    private const val SIDE = 10.5f   // 몸 한가운데서 옆으로 (칸)
    private const val HEAD = 5.5f    // 몸 한가운데서 위로 (칸). 알은 발치라 안 겹친다
}
