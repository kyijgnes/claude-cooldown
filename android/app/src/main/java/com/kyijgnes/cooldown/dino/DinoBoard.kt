package com.kyijgnes.cooldown.dino

import android.content.Context
import android.content.res.Configuration
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import com.kyijgnes.cooldown.Palette
import com.kyijgnes.cooldown.R
import com.kyijgnes.cooldown.dino.DinoSpec as S

/**
 * 공룡 점프 판 한 장 — **뷰가 아니다.** 규칙(`DinoGame`)·시간·그리기·손가락을 한데 들고, 그릴 자리는
 * 부르는 쪽이 정한다. 그래서 **배경화면**(`CooldownWallpaperService`, 홈 화면에서 바로)과
 * **앱 첫 화면**(`DinoView`)이 같은 판을 쓴다. PC `cooldown_dino_view.py` 와 같은 그림이다.
 *
 * - 판(600×150)을 받은 너비에 맞춰 늘려 `paint(c, top, width)` 자리에 그린다. 판 밖은 안 칠한다.
 * - **어디를 눌러도 뛴다**(누르고 있으면 높이, 일찍 떼면 낮게). 왼쪽 위 ✕ 는 닫기.
 *   새가 두 높이뿐이라(`touch = true`) 숙이지 않아도 다 넘는다 — 크롬 휴대폰 버전과 같다.
 * - 닫는 길: ✕ · 기다림/부딪힘/멈춤으로 20초(`IDLE_EXIT`) · 부르는 쪽이 직접(뒤로 가기·화면 잠김).
 * - 한 걸음은 1/60초로 고정하고 흐른 시간만큼 밟는다(`advance`).
 * - **들어오는 장면**(`startIntro`): 알에서 깬 작은 공룡이 그 자리에서 **폴짝 판으로 뛰어들고**, 판은
 *   땅 줄에서 위아래로 벌어지며 공룡 자리에서 오른쪽으로 번진다(크롬 첫 장면처럼). 0.6초. 그동안은 누르기를 안 받는다.
 * - 색은 폰 테마(`Palette`), 밤(700점마다 12초)에는 판만 반대 테마로 뒤집는다. 바뀔 때는 1.5초에 걸쳐
 *   두 벌을 칸마다 섞어 서서히(`DinoGame.nightMix`).
 * - 보호막·날개 아이템은 v0.71 에서 뺐다(PC 와 같이).
 * - **단계(12-18)**: 점수에 따라 하늘·풍경·땅·장애물 그림이 바뀐다(`DinoSpec.STAGES`). 풍경은 달린 거리와
 *   프레임만으로 그리고(`scenery`·`soil`, PC `cooldown_dino_view.py` 와 같은 식), 단계가 넘어가는 1.5초와
 *   낮↔밤 1.5초 동안만 장을 겹쳐(`saveLayerAlpha`) 섞는다. 새 땅은 오른쪽에서 들어온다(`DinoGame.stageEdge`).
 */
class DinoBoard(ctx: Context, best: Int, seed: Long? = null) {

    val game = DinoGame(seed = seed, best = best, touch = true)

    /** 최고 기록을 넘긴 판이 끝날 때 한 번 (부르는 쪽이 저장한다). */
    var onBest: ((Int) -> Unit)? = null

    /** 닫을 때 한 번 (✕ · 오래 그대로 둠). 판을 실제로 치우는 것은 부르는 쪽이 한다. */
    var onExit: (() -> Unit)? = null

    private val day = Colors(Palette(ctx))
    private val night = Colors(Palette(flipped(ctx)))
    /** 단계 색의 자리 — 0 어두운 테마 · 1 밝은 테마. 지금 테마가 `n0`, 밤에 뒤집힌 테마가 `1 - n0`. */
    private val n0 = if (isNight(ctx)) 0 else 1
    private val coral = ctx.getColor(R.color.coral)
    private val fill = Paint()            // 도트 칸 — 안티에일리어싱 없이 (칸 경계가 번지지 않게)
    private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply { textAlign = Paint.Align.RIGHT }
    private val mid = Paint(Paint.ANTI_ALIAS_FLAG).apply { textAlign = Paint.Align.CENTER }
    private val numBold = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
    private val num = Typeface.create(Typeface.MONOSPACE, Typeface.NORMAL)
    private var mixT = -1f                // 마지막으로 섞은 밤 정도 — 같으면 다시 안 섞는다
    private var mixed = day

    private var last = 0L
    private var acc = 0.0
    private var idle = 0.0                // 기다림·부딪힘·멈춤으로 흐른 초
    private var running = false
    var exited = false
        private set
    var paused = false
        private set
    private var savedOver = false

    // 마지막으로 그린 자리 — 손가락 좌표를 판 좌표로 옮길 때 쓴다
    private var drawnTop = 0f
    private var drawnScale = 1f

    // 들어오는 장면 — 알에서 깬 공룡이 서 있던 자리(그리는 좌표 px): 가운데 x, 발 y, 도트 한 칸
    private var intro = 0
    private val introFrom = FloatArray(3)

    /** 들어오는 장면이 끝났을 때 한 번 (배경화면이 그때 미터기를 치운다). */
    var onIntroDone: (() -> Unit)? = null

    /** 알에서 깬 공룡이 `(x, feet)` 에 `cell` 크기로 서 있다 — 거기서 폴짝 판으로 뛰어들며 판이 열린다. */
    fun startIntro(x: Float, feet: Float, cell: Float) {
        introFrom[0] = x
        introFrom[1] = feet
        introFrom[2] = cell
        intro = INTRO_FRAMES
    }

    val inIntro: Boolean get() = intro > 0

    // -------------------------------------------------- 돌리기
    fun resume() {
        running = true
        last = System.nanoTime()
        acc = 0.0
    }

    fun pause() {
        running = false
        if (game.state == "run") {
            paused = true
            game.releaseJump()
            game.releaseDuck()
        }
    }

    val active: Boolean get() = running && !exited

    /** 흐른 시간만큼 걸음을 밟는다. 한 번에 `MAX_CATCH_UP` 넘게는 안 밟는다(순간이동 방지). */
    fun advance(nowNs: Long = System.nanoTime()) {
        if (!running || exited) { last = nowNs; acc = 0.0; return }
        val dt = (nowNs - last) / 1e9
        last = nowNs
        if (paused || game.state != "run") {  // 아무도 안 놀고 있다 — 오래 그대로면 접는다
            idle += dt
            if (idle * S.FPS >= S.IDLE_EXIT) { exit(); return }
        }
        if (paused) { acc = 0.0; return }
        acc += dt
        var n = 0
        while (acc >= STEP && n < MAX_CATCH_UP) {
            if (intro > 0) {                   // 들어오는 장면 — 판은 아직 안 돈다
                intro--
                idle = 0.0
                if (intro == 0) onIntroDone?.invoke()
            } else {
                game.step()
            }
            acc -= STEP
            n++
        }
        if (n == MAX_CATCH_UP) acc = 0.0
        if (game.state == "over" && !savedOver) {
            savedOver = true
            if (game.newBest) onBest?.invoke(game.best)
        }
    }

    fun exit() {
        if (exited) return
        exited = true
        running = false
        onExit?.invoke()
    }

    // -------------------------------------------------- 손가락 (그린 자리 기준 좌표)
    /** 누름. ✕ 를 짚었으면 닫고, 멈춘 판이면 이어 하고(뛰지는 않는다), 아니면 뛴다. */
    fun down(x: Float, y: Float) {
        idle = 0.0
        if (intro > 0) return                  // 뛰어드는 중 — 다 들어오면 누른다
        val bx = x / drawnScale
        val by = (y - drawnTop) / drawnScale
        if (bx in 0f..S.CLOSE_HIT.toFloat() && by in 0f..S.CLOSE_HIT.toFloat()) { exit(); return }
        if (paused) {
            paused = false
            last = System.nanoTime()
            return
        }
        if (game.state == "over" && game.overT >= S.OVER_WAIT) savedOver = false
        game.pressJump()
    }

    fun up() {
        game.releaseJump()
        game.releaseDuck()
    }

    /** 아래로 밀었을 때(앱 안에서만 — 홈 화면에서는 알림창 끌어내리기와 겹친다). */
    fun duck(on: Boolean) {
        if (on) { game.releaseJump(); game.pressDuck() } else game.releaseDuck()
    }

    // -------------------------------------------------- 그리기
    /** 판 높이 (그릴 너비 기준, px). */
    fun heightFor(width: Float) = S.H * width / game.w

    /** `top` 에서부터 `width` 폭으로 판을 그린다. 판 바탕만 칠하고 그 밖은 건드리지 않는다. */
    fun paint(c: Canvas, top: Float, width: Float) {
        if (intro > 0) {
            paintIntro(c, top, width)
            return
        }
        paintBoard(c, top, width, true)
    }

    /**
     * 들어오는 장면 한 장. `k` 0→1 (빨리 시작해 천천히 멎는다).
     * 판: 땅 줄 높이를 한가운데로 위아래로 벌어지고, 왼쪽(공룡 자리)에서 오른쪽 끝까지 번진다.
     * 공룡: 알 자리 → 판의 공룡 자리로 포물선을 그리며 뛰고, 크기도 판 크기로 바뀐다. 착지하면 판이 다 열린다.
     */
    private fun paintIntro(c: Canvas, top: Float, width: Float) {
        val s = width / game.w
        val raw = 1f - intro / INTRO_FRAMES.toFloat()
        val k = 1f - (1f - raw) * (1f - raw)   // 점점 느리게
        val bh = S.H * s
        val ground = top + S.GROUND * s
        val openH = bh * k
        val openR = (S.DINO_X + 60f) * s + (width - (S.DINO_X + 60f) * s) * k
        c.save()
        c.clipRect(0f, ground - openH * S.GROUND / S.H, openR, ground + openH * (S.H - S.GROUND) / S.H)
        paintBoard(c, top, width, false)
        c.restore()
        // 폴짝 — 알 자리에서 판의 공룡 자리로
        val rows = S.POSES.getValue("stand")
        val cols = rows.maxOf { it.length }
        val cell = introFrom[2] + (S.U * s - introFrom[2]) * raw
        val fromLeft = introFrom[0] - cols * introFrom[2] / 2f
        val left = fromLeft + (S.DINO_X * s - fromLeft) * raw
        val hop = kotlin.math.max(90f * s, kotlin.math.abs(ground - introFrom[1]) * 0.35f)
        val feet = introFrom[1] + (ground - introFrom[1]) * raw - hop * kotlin.math.sin(Math.PI * raw).toFloat()
        val y0 = feet - rows.size * cell
        fill.color = coral
        for ((r, line) in rows.withIndex()) {
            var col = 0
            while (col < line.length) {
                if (line[col] != '#') { col++; continue }
                var n = 1
                while (col + n < line.length && line[col + n] == '#') n++
                c.drawRect(Math.round(left + col * cell).toFloat(), Math.round(y0 + r * cell).toFloat(),
                    Math.round(left + (col + n) * cell).toFloat(), Math.round(y0 + (r + 1) * cell).toFloat(), fill)
                col += n
            }
        }
        fill.color = colors().bg
        val eyes = S.DINO_EYE.getValue("open")
        var i = 0
        while (i < eyes.size) {
            c.drawRect(Math.round(left + eyes[i] * cell).toFloat(), Math.round(y0 + eyes[i + 1] * cell).toFloat(),
                Math.round(left + (eyes[i] + 1) * cell).toFloat(), Math.round(y0 + (eyes[i + 1] + 1) * cell).toFloat(), fill)
            i += 2
        }
    }

    private fun paintBoard(c: Canvas, top: Float, width: Float, withDino: Boolean) {
        val g = game
        val p = colors()
        val s = width / g.w
        drawnTop = top
        drawnScale = s
        fill.color = p.bg
        c.drawRect(0f, top, width, top + S.H * s, fill)
        c.save()
        c.translate(0f, top)
        c.scale(s, s)

        c.save()
        c.clipRect(0f, 0f, g.w, S.H)
        backdrop(c)
        c.restore()
        var sky = ink(S.STAGES[g.stage].sky)
        if (g.stageMix < 1f) sky = blend(ink(S.STAGES[g.stageFrom].sky), sky, g.stageMix)
        // 장애물 — 단계 그림 (판정은 선인장·새 칸 그대로). 칸 글자마다 제 색, `o` 는 하늘색.
        for (ob in g.obstacles) {
            val look = ob.look()
            val rows = ob.lookArt()
            for (i in 0 until ob.count) {
                val x = ob.x + i * ob.oneW
                for ((k, ch) in INKS.withIndex()) {
                    if (k * 2 + 1 >= look.colors.size) break
                    art(c, rows, x, ob.y, mix2(look.colors[k * 2], look.colors[k * 2 + 1]), i % 2 == 1, ch)
                }
                art(c, rows, x, ob.y, sky, i % 2 == 1, 'o')
            }
        }
        // 공룡
        val pose = g.pose
        if (withDino) {
            art(c, S.POSES.getValue(pose), S.DINO_X, g.dinoY, coral)
            val eyes = (if (pose.startsWith("duck")) S.DUCK_EYE else S.DINO_EYE).getValue(g.eye)
            cells(c, eyes, S.DINO_X, g.dinoY, sky)
        }
        art(c, S.CLOSE, S.CLOSE_AT[0].toFloat(), S.CLOSE_AT[1].toFloat(), p.faint)   // 닫기 ✕

        // 점수 — 오른쪽 위 (HI 최고 · 지금)
        text.textSize = 13f
        if (g.scoreVisible) {
            text.color = p.sub
            text.typeface = numBold
            c.drawText("%05d".format(g.shownScore), g.w - 12f, 26f, text)
        }
        if (g.best > 0 || g.state == "over") {
            text.color = p.label
            text.typeface = num
            c.drawText("HI %05d".format(g.best), g.w - 72f, 26f, text)
        }
        mid.textSize = 12f
        when {
            paused -> {
                mid.color = p.title
                mid.typeface = Typeface.DEFAULT_BOLD
                c.drawText(PAUSED, g.w / 2f, 60f, mid)
            }
            g.state == "ready" -> {
                mid.color = p.label
                mid.typeface = Typeface.DEFAULT
                c.drawText(HINT, g.w / 2f, 60f, mid)
            }
            g.state == "over" -> {
                mid.color = p.title
                mid.typeface = numBold
                mid.textSize = 14f
                c.drawText("G A M E   O V E R", g.w / 2f, 56f, mid)
                val rw = Art.width(S.RESTART)
                art(c, S.RESTART, g.w / 2f - rw / 2f, 68f, p.title)
            }
        }
        c.restore()
    }

    // -------------------------------------------------- 단계 풍경 (PC `_backdrop`·`_scenery`·`_soil` 과 같은 식)
    /** 단계 색 한 쌍 (어두운, 밝은) → 지금 색 (밤으로 넘어가는 중이면 섞어서). */
    private fun ink(pair: IntArray) = mix2(pair[0], pair[1])

    private fun mix2(dark: Int, light: Int): Int {
        val a = if (n0 == 0) dark else light
        val b = if (n0 == 0) light else dark
        val t = game.nightMix
        return if (t <= 0f) a else if (t >= 1f) b else blend(a, b, t)
    }

    /** 하늘·풍경·땅 — 단계가 바뀌는 중이면 두 단계를, 밤으로 넘어가는 중이면 두 테마를 겹쳐 섞는다. */
    private fun backdrop(c: Canvas) {
        val g = game
        val t = g.nightMix
        val cm = g.stageMix
        fun one(st: S.Stage) {
            if (t < 1f) scenery(c, st, n0)
            if (t > 0f) {
                if (t < 1f) c.saveLayerAlpha(0f, 0f, g.w, S.H, Math.round(t * 255))
                scenery(c, st, 1 - n0)
                if (t < 1f) c.restore()
            }
        }
        if (cm < 1f) {
            one(S.STAGES[g.stageFrom])
            c.saveLayerAlpha(0f, 0f, g.w, S.H, Math.round(cm * 255))
            one(S.STAGES[g.stage])
            c.restore()
        } else {
            one(S.STAGES[g.stage])
        }
        // 땅: 새 땅은 오른쪽에서 달려 들어온다 (`stageEdge` 오른쪽이 새 단계)
        val edge = if (g.stage != g.stageFrom) Math.round(g.stageEdge).toFloat() else 0f
        if (edge > 0f) soil(c, S.STAGES[g.stageFrom], -10f, edge)
        soil(c, S.STAGES[g.stage], if (edge > 0f) edge else -10f, g.w + 10f)
    }

    private fun rect(c: Canvas, x0: Float, y0: Float, x1: Float, y1: Float, color: Int) {
        if (x1 <= x0 || y1 <= y0) return
        fill.color = color
        c.drawRect(x0, y0, x1, y1, fill)
    }

    private fun cell(c: Canvas, cx: Int, cy: Int, color: Int, n: Int = 1) =
        rect(c, cx * S.U, cy * S.U, (cx + n) * S.U, (cy + 1) * S.U, color)

    /** 도트 원 (칸 단위). `cut` 이면 (4, -3) 비낀 원을 빼서 초승달로. */
    private fun disc(c: Canvas, cx: Int, cy: Int, r: Int, color: Int, cut: Boolean = false) {
        for (y in -r..r) for (x in -r..r) {
            if (x * x + y * y > r * r + r * 0.6f) continue
            if (cut && (x - 4) * (x - 4) + (y + 3) * (y + 3) <= r * r) continue
            cell(c, cx + x, cy + y, color)
        }
    }

    /** `Palette` 글자색·면 색을 단계 색 자리(0 어두운 · 1 밝은)로. */
    private fun ui(n: Int) = if (n == n0) day else night

    /** 한 단계의 하늘 · 먼 풍경 · 구름 · 가까운 풍경 (n 0 어두운 · 1 밝은 테마). */
    private fun scenery(c: Canvas, st: S.Stage, n: Int) {
        val g = game
        val w = g.w
        val wi = w.toInt()
        val u = S.U
        val dist = g.dist
        val t = g.t
        val key = st.key
        val sky = st.sky[n]; val far = st.far[n]; val mid = st.mid[n]; val glow = st.glow[n]
        val title = ui(n).title
        val cols = wi / u.toInt() + 2
        rect(c, -10f, 0f, w + 10f, S.H, sky)
        val sx = Math.round(w * 0.60f / u)                 // 해·달·행성 자리 (안 움직인다)
        val sunny = key == "desert" || key == "forest" || key == "snow"
        if ((n == 0 && sunny) || key == "space") {          // 별
            val count = if (key == "space") 40 else 16
            for (i in 0 until count) {
                val x = (S.STARS[i * 3] * wi / 1000 / 2 * 2).toFloat()
                val y = S.STARS[i * 3 + 1].toFloat()
                if ((t / 20 + S.STARS[i * 3 + 2]) % 5 != 0) {
                    rect(c, x, y, x + 2f, y + 2f, blend(sky, title, if (i % 3 != 0) 0.5f else 0.25f))
                }
            }
        }
        if (sunny) {
            if (n == 1) disc(c, sx, 24, 8, glow) else disc(c, sx, 23, 7, blend(sky, MOON, 0.42f), cut = true)
        }
        if (key == "sea") {                                 // 비치는 빛줄기와 물결치는 수면
            val ray = blend(sky, glow, if (n == 0) 0.20f else 0.55f)
            for (i in 0 until 4) {
                val x0 = (30 + i * 72) % (cols + 40)
                for (y in 2 until 50) cell(c, x0 - y / 2, y, ray, 5 + i % 2 * 4)
            }
            val wave = blend(sky, title, 0.22f)
            for (col in 0 until cols) {
                cell(c, col, 1 + Math.round(kotlin.math.sin((col + t * 0.15) * 0.35) + 0.4).toInt(), wave)
            }
        }
        if (key == "space") {                               // 고리 달린 행성과 작은 달
            val ring = blend(glow, title, 0.45f)
            fun ringY(dx: Int, side: Double) =
                27 + Math.round(-dx * 0.28 + side * 2.2 * kotlin.math.sqrt(1 - (dx / 15.5) * (dx / 15.5))).toInt()
            for (dx in -15..15) cell(c, sx + dx, ringY(dx, -1.0), ring)   // 고리 뒤쪽
            disc(c, sx, 27, 9, glow)
            val band = blend(glow, sky, 0.3f)
            cell(c, sx - 4, 21, band, 5)
            cell(c, sx + 1, 24, band, 6)
            cell(c, sx - 5, 33, band, 6)
            for (dx in -15..15) cell(c, sx + dx, ringY(dx, 1.0), ring)    // 고리 앞쪽
            disc(c, Math.round(w * 0.27f / u), 17, 3, mid)
        }
        // 먼 풍경: 달리는 속도의 0.1배
        var hs = st.land[0]
        var off = (dist * 0.10f / u).toInt()
        if (key == "sea") {                                 // 고래
            val wx = fmod(w * 0.42f - dist * 0.03f, w + 120f) - 60f
            art(c, S.WHALE, wx, 46f, mid)
            art(c, S.WHALE, wx, 46f, sky, false, 'o')
        }
        val cap = blend(far, WHITE, if (n == 0) 0.16f else 0.75f)
        for (col in 0 until cols) {
            val k = (col + off) % S.TILE
            val h = hs[k]
            if (h > 0) rect(c, col * u, (S.BASE - h) * u, col * u + u, S.GROUND, far)
            if (key == "snow" && h > 18) {                  // 산꼭대기 눈
                for (y in 0 until maxOf(0, minOf(h - 18 - k % 3, 9))) cell(c, col, S.BASE - h + y, cap)
            }
            if (key == "cave") rect(c, col * u, 0f, col * u + u, S.ROOF[0][k] * u, far)
        }
        // 구름: 사막 · 숲 · 설원 (자리는 판이 정한다)
        if (sunny) {
            val cc = if (key == "desert") ui(n).track else blend(mid, sky, 0.25f)
            for (cl in g.clouds) art(c, S.CLOUD, cl[0], cl[1], cc)
        }
        // 가까운 풍경: 0.25배
        hs = st.land[1]
        off = (dist * 0.25f / u).toInt()
        for (col in 0 until cols) {
            val k = (col + off) % S.TILE
            val h = hs[k]
            rect(c, col * u, (S.BASE - h) * u, col * u + u, S.GROUND, mid)
            if (key == "cave") {
                rect(c, col * u, 0f, col * u + u, S.ROOF[1][k] * u, mid)
                if (k % 47 in 4..6) {                       // 벽에 박힌 수정 빛 (마름모)
                    val y = 36 + k / 47 * 7 % 20
                    if (k % 47 == 5) for (dy in -1..1) cell(c, col, y + dy, glow) else cell(c, col, y, glow)
                }
            }
            if (key == "sea" && (k % 29 < 2 || k % 43 == 9)) {   // 멀리 흔들리는 해초
                for (y in 0 until 6 + k / 29 * 5 % 10) {
                    cell(c, col + Math.round(kotlin.math.sin(y * 0.7 + t * 0.06)).toInt(), S.BASE - h - y, mid)
                }
            }
        }
        if (key == "snow") {                                // 내리는 눈
            val flake = if (n == 0) blend(sky, WHITE, 0.45f) else SNOW_DAY
            for (i in 0 until S.FLAKES.size / 3) {
                val v = S.FLAKES[i * 3 + 2] / 100f
                val px = Math.round(fmod(S.FLAKES[i * 3] * w / 1000f - dist * 0.35f * v, w)).toFloat()
                val py = Math.round(fmod(S.FLAKES[i * 3 + 1] + t * v, S.GROUND)).toFloat()
                rect(c, px, py, px + 2f, py + 2f, flake)
            }
        }
        if (key == "sea") {                                 // 공기 방울
            val col = blend(sky, title, 0.30f)
            for (i in 0 until S.BUBBLES.size / 2) {
                val px = Math.round(fmod(S.BUBBLES[i * 2] * w / 1000f - dist * 0.3f, w)).toFloat()
                val py = Math.round(fmod(S.BUBBLES[i * 2 + 1] - t * 0.5f, S.GROUND - 12f)).toFloat() + 8f
                rect(c, px, py - 2f, px + 2f, py, col)
                rect(c, px, py + 2f, px + 2f, py + 4f, col)
                rect(c, px - 2f, py, px, py + 2f, col)
                rect(c, px + 2f, py, px + 4f, py + 2f, col)
            }
        }
    }

    /** 땅 줄과 땅속 무늬 (x0~x1 만). 달리는 속도 그대로 흐른다. */
    private fun soil(c: Canvas, st: S.Stage, x0: Float, x1: Float) {
        if (x1 <= x0) return
        val key = st.key
        val dist = game.dist
        val line = ink(st.line)
        val dot = ink(st.dot)
        rect(c, x0, S.GROUND, x1, S.H, ink(st.soil))
        rect(c, x0, S.GROUND - 1f, x1, S.GROUND + if (key == "snow" || key == "forest") 1f else 0f, line)
        fun bar(x: Float, y: Int, bw: Int, color: Int = dot, h: Int = 1) {
            val a = maxOf(x0, x)
            val b = minOf(x1, x + bw)
            if (b > a) rect(c, a, S.GROUND + y, b, S.GROUND + y + h, color)
        }
        val wi = game.w.toInt()
        val span = S.SOIL_SPAN * maxOf(1, (wi + 60 + S.SOIL_SPAN - 1) / S.SOIL_SPAN)
        val bits = st.soilBits
        val nBits = bits.size / 3
        for (i in 0 until nBits * span / S.SOIL_SPAN) {
            val j = i % nBits
            val dx = bits[j * 3]
            val y = bits[j * 3 + 1]
            val bw = bits[j * 3 + 2]
            val x = Math.round(fmod(i * S.SOIL_SPAN / nBits.toFloat() + dx - dist, span.toFloat())) - 30f
            when (key) {
                "desert" -> bar(x, y, bw)
                "forest" -> {                               // 풀포기
                    if (i % 2 == 1) {
                        bar(x, -3, 2, line, 3)
                        bar(x + 4, -5, 2, line, 5)
                        bar(x + 8, -3, 2, line, 3)
                    }
                    bar(x, y + 2, bw)
                }
                "snow" -> bar(x, y, if (i % 3 != 0) 8 else 14)
                "cave" -> {                                 // 갈라진 금
                    bar(x, 2, 2, dot, 2)
                    bar(x + 2, 4, 2, dot, 2)
                    bar(x + 4, 6, if (i % 2 == 1) 6 else 2, dot, 2)
                }
                "sea" -> {                                  // 모래 물결
                    bar(x, y + 1, 10)
                    bar(x + 10, y + 2, 4)
                }
                else -> if (i % 3 == 0) {                   // 달 구덩이
                    bar(x + 2, 3, 14)
                    bar(x, 4, 2, dot, 2)
                    bar(x + 16, 4, 2, dot, 2)
                    bar(x + 2, 6, 14, line)
                } else {
                    bar(x, y + 2, bw)
                }
            }
        }
    }

    private fun art(c: Canvas, rows: Array<String>, x: Float, y: Float, color: Int, flip: Boolean = false,
                    ch: Char = '#') {
        fill.color = color
        val bx = Math.round(x).toFloat()
        val by = Math.round(y).toFloat()
        val r = Art.runs(rows, flip, ch)
        var i = 0
        while (i < r.size) {
            c.drawRect(bx + r[i], by + r[i + 1], bx + r[i] + r[i + 2], by + r[i + 1] + r[i + 3], fill)
            i += 4
        }
    }

    /** 지금 판에 쓸 색 한 벌 — 낮, 밤, 그 사이면 두 벌을 섞어서. */
    private fun colors(): Colors {
        val t = game.nightMix
        if (t <= 0f) return day
        if (t >= 1f) return night
        if (t != mixT) {
            mixT = t
            mixed = day.mix(night, t)
        }
        return mixed
    }

    /** 판이 쓰는 색만 — 낮↔밤 사이를 섞으려고 `Palette` 에서 옮겨 담는다. */
    private class Colors(
        val bg: Int, val title: Int, val label: Int, val sub: Int, val faint: Int,
        val track: Int, val green: Int, val amber: Int,
    ) {
        constructor(p: Palette) : this(p.bg, p.title, p.label, p.sub, p.faint, p.track, p.green, p.amber)

        fun mix(o: Colors, t: Float) = Colors(
            blend(bg, o.bg, t), blend(title, o.title, t), blend(label, o.label, t), blend(sub, o.sub, t),
            blend(faint, o.faint, t), blend(track, o.track, t), blend(green, o.green, t), blend(amber, o.amber, t),
        )

        private fun blend(a: Int, b: Int, t: Float): Int {
            fun ch(sh: Int) = Math.round(((a ushr sh) and 0xff) + (((b ushr sh) and 0xff) - ((a ushr sh) and 0xff)) * t)
            return (ch(24) shl 24) or (ch(16) shl 16) or (ch(8) shl 8) or ch(0)
        }
    }

    /** 낱칸 몇 개 (눈 파내기). `cells` 는 (col, row) 가 번갈아. */
    private fun cells(c: Canvas, cells: IntArray, x: Float, y: Float, color: Int) {
        fill.color = color
        val bx = Math.round(x).toFloat()
        val by = Math.round(y).toFloat()
        var i = 0
        while (i < cells.size) {
            val cx = bx + cells[i] * S.U
            val cy = by + cells[i + 1] * S.U
            c.drawRect(cx, cy, cx + S.U, cy + S.U, fill)
            i += 2
        }
    }

    private companion object {
        const val STEP = 1.0 / S.FPS
        const val MAX_CATCH_UP = 5
        const val INTRO_FRAMES = 36     // 들어오는 장면 (60fps 로 0.6초)
        const val HINT = "눌러서 점프"
        val INKS = charArrayOf('#', '+', '*')        // 단계 그림 칸 글자 → colors 의 0·1·2 번째 쌍
        val MOON = 0xFFE6EDF3.toInt()
        val WHITE = 0xFFFFFFFF.toInt()
        val SNOW_DAY = 0xFFA9C2DA.toInt()

        fun fmod(a: Float, b: Float): Float = ((a % b) + b) % b
        fun fmod(a: Double, b: Float): Float = fmod(a.toFloat(), b)

        /** 색 두 개를 t(0=a, 1=b) 만큼 섞는다. */
        fun blend(a: Int, b: Int, t: Float): Int {
            fun ch(sh: Int) = Math.round(((a ushr sh) and 0xff) + (((b ushr sh) and 0xff) - ((a ushr sh) and 0xff)) * t)
            return (ch(24) shl 24) or (ch(16) shl 16) or (ch(8) shl 8) or ch(0)
        }

        fun isNight(ctx: Context) =
            (ctx.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
        const val PAUSED = "일시 정지 · 눌러서 이어 하기"

        /** 밤에 쓸 반대 테마 — 지금이 어둡게면 밝게, 밝게면 어둡게. */
        fun flipped(ctx: Context): Context {
            val cfg = Configuration(ctx.resources.configuration)
            val nightNow = (cfg.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
            cfg.uiMode = (cfg.uiMode and Configuration.UI_MODE_NIGHT_MASK.inv()) or
                if (nightNow) Configuration.UI_MODE_NIGHT_NO else Configuration.UI_MODE_NIGHT_YES
            return ctx.createConfigurationContext(cfg)
        }
    }
}
