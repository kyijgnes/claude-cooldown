package com.kyijgnes.cooldown.wallpaper

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import com.kyijgnes.cooldown.GaugeRenderer
import com.kyijgnes.cooldown.Look
import com.kyijgnes.cooldown.Palette
import com.kyijgnes.cooldown.R
import com.kyijgnes.cooldown.Snapshot
import com.kyijgnes.cooldown.WallpaperGrab
import com.kyijgnes.cooldown.play.PlayArt
import com.kyijgnes.cooldown.play.PlayStage
import com.kyijgnes.cooldown.play.PlayStore
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/**
 * 배경화면 **그리기만** 한다 — 화면·수명 관리는 CooldownWallpaperService 가 맡는다.
 * (데스크탑에서 앱과 스킨을 나눈 것과 같은 결. 폰 없이 테스트로 그림을 뽑아 볼 수 있다)
 *
 * 두 겹이다: **배경**(쓰던 배경화면·고른 사진, 없으면 밋밋한 바다색)과
 * 그 위에 뜨는 **미터기 판**. 무엇을 어디에 그릴지는 `Look.Values` 로 받는다 —
 * 이 파일은 설정을 직접 안 읽는다(꾸미기 화면이 '저장 전' 값으로 미리보기를 그려야 하기 때문).
 */
object WallpaperArt {

    private val REGULAR: Typeface = Typeface.create("sans-serif", Typeface.NORMAL)
    private val MEDIUM: Typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)




    // ── 미터기 판 (모든 값이 판 너비 u 의 비율. 크기를 키워도 구도가 안 무너진다) ──
    private const val BLOCK_W = 0.82f        // 판 너비 ÷ 화면 너비 (크기 1.0 일 때)
    private const val BAR_STEP = 0.29f       // 막대 한 줄의 높이
    private const val NUMBER_STEP = 0.30f    // 숫자 한 줄의 높이

    /**
     * @param look   지금 그릴 값 한 벌. 꾸미기 화면은 **저장 전 값**을 넘겨 미리보기를 그린다.
     * @param mascot 클로디를 그릴 상태 뭉치. 상태를 들고 있으므로 **그리는 쪽이 하나씩 갖고**
     *               넘겨 준다(이 파일은 상태를 안 갖는다). null 이면 안 그린다.
     * @param mark   캐릭터 옆 새로고침 표시(`PetRefresh`). null 이면 안 그린다.
     * @param stage  홈에서 노는 무대(`WallpaperPlay`). null 이면 차림만 보인다(잠금화면·꾸미기 미리보기).
     * @param tick   무대의 시계(`SystemClock.uptimeMillis`, 손가락의 `eventTime` 과 같은 것).
     * @param meter  미터기를 그릴지 — 공룡 점프 중에는 그 자리가 판이라 안 그린다(`boardTop`).
     */
    fun render(
        ctx: Context, c: Canvas, snap: Snapshot, now: Long,
        look: Look.Values = Look.read(ctx), mascot: Mascot? = null, locked: Boolean = true,
        meter: Boolean = true, mark: com.kyijgnes.cooldown.PetRefresh.Mark? = null,
        stage: PlayStage? = null, tick: Long = android.os.SystemClock.uptimeMillis(),
    ) {
        val p = Palette(ctx)
        val w = c.width.toFloat()
        val h = c.height.toFloat()

        // 배경 — 상어(별도 앱의 그림) → 사진 → 그것도 없으면 밋밋한 바다색
        val shark = look.scene == Look.SHARK
        if (shark) drawSea(c, w, h, p)
        val drawn = when {
            shark -> SharkPack.draw(ctx, c, w, h, now, locked, p, look.seaSize, look.seaX, look.seaY)
            else -> drawPhoto(ctx, c, w, h, look)
        }
        if (!drawn && !shark) drawSea(c, w, h, p)

        if (meter) drawMeter(ctx, c, w, h, snap, now, p, look)

        // ★ 클로디는 **미터기 판 위에** 그린다 — 판 안쪽에 앉혀 두므로 뒤로 가면 가려진다.
        //   자리 비움·축하 폭죽이 화면 크기를 알아야 해서 `step` 에도 그릴 자리를 넘긴다.
        if (look.mascot && mascot != null) {
            val cx = look.mascotX * w
            val cy = mascotCy(w, h, look, snap)
            val u = mascotCell(w)
            if (stage == null) undress(ctx, now)
            com.kyijgnes.cooldown.BuddyPack.sync(ctx, mascot, now = now)   // 고른 캐릭터가 클로디 자리에
            if (stage != null) {
                if (stage.art.ink.let { it.bg != p.bg || it.title != p.title }) stage.art.ink = PlayArt.Ink(p.bg, p.track, p.label, p.title, p.red)
                stage.field(PlayStage.fieldOf(cx, cy, u, w, h))
                stage.shown()
                stage.tick(tick)
            }
            mascot.step(cx, cy, u, w, h)
            stage?.drawBack(c)
            // 뒤 셋(초록·빨강·흰빛)은 완주 축하 폭죽에만 쓴다
            mascot.draw(c, cx, cy, u, p.coral, p.bg, p.amber, p.label,
                p.green, p.red, p.title)
            stage?.drawFront(c)
            com.kyijgnes.cooldown.PetRefresh.drawBeside(c, mark, mascot, cx, cy, u, p, now)
        }
    }

    /** 무대가 없는 곳(잠금화면·미리보기·위젯)이 그리기 전에: 벗을 때가 지난 차림을 벗겨 적는다. */
    fun undress(ctx: Context, now: Long) {
        val ch = com.kyijgnes.cooldown.BuddyPack.current(ctx) ?: return
        if (ch.play != null) PlayStage.stripOverdue(PlayStore(ctx, ch.name), now)
    }

    // ---------------------------------------------------------------- 배경

    /** 클로디 도트 한 칸(px). 화면 너비 기준이라 어느 폰에서나 같은 비율로 보인다. */
    fun mascotCell(w: Float): Float = w / 95f

    /** 누른 자리가 클로디 위인가 — 배경화면 터치와 꾸미기 화면 끌기가 같은 판정을 쓴다. */
    fun hitsMascot(w: Float, h: Float, look: Look.Values, snap: Snapshot, mascot: Mascot, x: Float, y: Float) =
        look.mascot && mascot.hits(look.mascotX * w, mascotCy(w, h, look, snap), mascotCell(w), x, y)

    /** 누른 자리가 클로디 곁의 공룡알 위인가 (알이 없으면 거짓). */
    fun hitsEgg(w: Float, h: Float, look: Look.Values, snap: Snapshot, mascot: Mascot, x: Float, y: Float) =
        look.mascot && mascot.hitsEgg(look.mascotX * w, mascotCy(w, h, look, snap), mascotCell(w), x, y)

    /**
     * 줄어든 판(5시간 한도 없음)이 아래로 붙은 만큼 클로디를 같이 내리는 규칙.
     * 저장값(`mascotY`)은 언제나 '둘일 때 판' 기준이고, **그릴 때만** 여기를 거친다.
     *
     *  - `near`~`seat`: 판 위쪽에 앉았거나 바로 위에 섰다 → 판과 같은 만큼(`drop`) 내린다.
     *  - `seat` 아래: 주간 글자를 안 가리는 가장 낮은 자리(`seat + drop`)까지만 내린다.
     *    그보다 아래에 둔 것은 주간이 제자리이므로 그대로 둔다.
     *  - `near` 위로 `fade` 만큼 가는 동안 옮기는 양이 0 으로 준다. 그 밖은 따로 놓아 둔 것이라 안 옮긴다.
     *
     * 끊긴 데 없이 이어지고 뒤집히지 않아서, 끌 때 `toSaved` 로 거꾸로 풀면 손가락 자리에 그대로 온다.
     */
    private class Seat(val drop: Float, val near: Float, val seat: Float, val fade: Float) {
        fun toDrawn(y: Float): Float = when {
            y >= seat -> max(y, seat + drop)
            y >= near -> y + drop
            y > near - fade -> y + drop * (y - near + fade) / fade
            else -> y
        }

        fun toSaved(y: Float): Float = when {
            y >= seat + drop -> y
            y >= near + drop -> y - drop
            y > near - fade -> near - fade + (y - near + fade) * fade / (fade + drop)
            else -> y
        }
    }

    /** `cx` 에 있는 클로디가 따를 규칙. 판이 안 줄었으면(한도 둘·링) null — 저장값 그대로 그린다. */
    private fun seatOf(w: Float, h: Float, look: Look.Values, snap: Snapshot, cx: Float): Seat? {
        if (snap.limits.size != 1) return null
        val two = meterRect(w, h, look, false)
        val one = meterRect(w, h, look, true)
        val cell = mascotCell(w)
        val gap = 4f * cell                 // 판에서 이만큼 안이면 붙어 있는 것으로 본다
        val fade = 8f * cell
        val aside = max(two.left - cx, cx - two.right) - MascotSprite.COLS / 2f * cell - gap
        val drop = (one.top - two.top) * (1f - aside / fade).coerceIn(0f, 1f)
        if (drop <= 0f) return null
        val half = MascotSprite.ROWS / 2f * cell
        val textTop = two.width() * (if (look.meter == Look.NUMBERS) 0.160f else 0.193f)   // 첫 줄 남은 시간의 윗변
        return Seat(drop, two.top - half - gap, two.top + textTop - half, fade)
    }

    /** 클로디 한가운데가 그려지는 높이. 그리기·누르기·끌기가 모두 이 값을 본다. */
    fun mascotCy(w: Float, h: Float, look: Look.Values, snap: Snapshot): Float {
        val y = look.mascotY * h
        return seatOf(w, h, look, snap, look.mascotX * w)?.toDrawn(y) ?: y
    }

    /** 클로디를 화면의 (x, y) 로 끌어 놓은 값 — 그리면 바로 그 자리에 온다. */
    fun dragMascot(w: Float, h: Float, look: Look.Values, snap: Snapshot, x: Float, y: Float): Look.Values =
        look.withMascotPos(x / w, (seatOf(w, h, look, snap, x)?.toSaved(y) ?: y) / h)

    /**
     * 알에서 깬 공룡 점프 판의 위끝 — **미터기 자리가 판이 된다**(앱 첫 화면에서 게이지 자리가
     * 판이 되는 것과 같다). 미터기 자리는 사용자가 홈 화면 빈 곳에 맞춰 둔 곳이라 거기가 가장 덜
     * 가린다. 판이 떠 있는 동안 미터기는 안 그린다(`render(meter = false)`) — 반쯤 가리면 지저분했다.
     * 상태바·아래 끝에 걸리지 않게 화면 안으로 가둔다.
     */
    fun boardTop(w: Float, h: Float, look: Look.Values, snap: Snapshot, boardH: Float): Float {
        val top = meterRect(w, h, look, snap).centerY() - boardH / 2f
        return top.coerceIn(h * 0.06f, h * 0.96f - boardH)
    }

    /** 배경으로 쓸 그림이 없을 때의 밋밋한 바탕. 밝게는 단색, 어둡게는 위아래로 깊어진다. */
    private fun drawSea(c: Canvas, w: Float, h: Float, p: Palette) {
        val sea = Paint().apply {
            shader = LinearGradient(
                0f, 0f, 0f, h,
                intArrayOf(p.seaTop, p.seaBottom),
                floatArrayOf(0f, 0.7f),
                Shader.TileMode.CLAMP,
            )
        }
        c.drawRect(0f, 0f, w, h, sea)
    }

    /** 고른 사진(또는 쓰던 배경화면)을 화면에 꽉 차게. 못 읽으면 false — 부르는 쪽이 상어로 내려간다. */
    private fun drawPhoto(ctx: Context, c: Canvas, w: Float, h: Float, look: Look.Values): Boolean {
        if (look.scene == Look.SHARK) return false
        val bmp = photoFor(ctx, photoUri(ctx, look)) ?: return false
        c.drawBitmap(bmp, null, photoRect(bmp, w, h, look), Paint(Paint.FILTER_BITMAP_FLAG))
        return true
    }

    /**
     * 어떤 그림을 배경으로 쓸지 — **고른 사진이 없으면 폰에 걸려 있던 배경화면**을 쓴다.
     * 아무것도 안 고른 사람에게 쓰던 배경 그대로 + 미터기가 보이는 게 기본이다.
     */
    private fun photoUri(ctx: Context, look: Look.Values): String =
        look.photo.ifEmpty { WallpaperGrab.saved(ctx) }

    /** 짧은 쪽을 화면에 맞춰 꽉 채우고, 남는 쪽은 사용자가 끌어 둔 자리로 자른다. */
    private fun photoRect(bmp: Bitmap, w: Float, h: Float, look: Look.Values): RectF {
        val s = max(w / bmp.width, h / bmp.height)
        val dw = bmp.width * s
        val dh = bmp.height * s
        val left = -(dw - w) * look.bgX
        val top = -(dh - h) * look.bgY
        return RectF(left, top, left + dw, top + dh)
    }

    // ---------------------------------------------------------------- 미터기 판

    /**
     * 미터기 판이 놓이는 자리. **화면 밖으로 못 나간다** — 끌다가 넘겨도 여기서 잡는다.
     * (끌기는 언제나 이 '이미 잡힌 자리'에서 시작하므로 되돌릴 때 먹통 구간이 안 생긴다)
     *
     * 5시간 한도가 없으면 판이 주간 하나만큼 작아진다. 글자·게이지 크기는 그대로다(`meterUnit`).
     * ★ **아래 변과 가로 가운데는 그대로 두고 줄인다.** 저장값(`meterX/Y`)은 언제나 '둘일 때 판'의
     *   한가운데다. 주간이 둘일 때와 같은 자리에 있고, 한도가 돌아오면 그 위로 5시간 줄이 생긴다.
     *   제목 줄 옆에 앉은 클로디는 판과 같이 내려간다(`mascotCy`).
     */
    fun meterRect(w: Float, h: Float, look: Look.Values, snap: Snapshot): RectF =
        meterRect(w, h, look, snap.limits.size == 1)

    private fun meterRect(w: Float, h: Float, look: Look.Values, one: Boolean): RectF {
        val pad = w * 0.03f
        val u = meterUnit(w, look)
        val bw = if (one && look.meter == Look.RINGS) u / 2f else u
        val bh = blockHeight(look.meter, u, one)
        val cx = pin(look.meterX * w, pad + bw / 2f, w - pad - bw / 2f)
        val cy = pin(look.meterY * h + dropShift(look, u, one), pad + bh / 2f, h - pad - bh / 2f)
        return RectF(cx - bw / 2f, cy - bh / 2f, cx + bw / 2f, cy + bh / 2f)
    }

    /** 미터기 글자·게이지 크기의 기준 = 한도가 둘일 때의 판 너비. 화면을 넘으면 글자가 통째로 잘린다. */
    private fun meterUnit(w: Float, look: Look.Values): Float =
        min(w * BLOCK_W * look.meterSize, w - w * 0.03f * 2f)

    /** 아래 변을 그대로 두고 줄인 판의 한가운데가 저장값보다 얼마나 아래인가 (둘일 때 0). */
    private fun dropShift(look: Look.Values, u: Float, one: Boolean): Float =
        (blockHeight(look.meter, u, false) - blockHeight(look.meter, u, one)) / 2f

    /** 판이 화면보다 크면 가둘 수가 없다 — 그럴 땐 가운데. */
    private fun pin(v: Float, lo: Float, hi: Float) =
        if (lo > hi) (lo + hi) / 2f else v.coerceIn(lo, hi)

    /** 링은 옆으로 나란해서 하나여도 높이가 같다(너비가 반이 된다). 나머지는 한 줄만큼 낮아진다. */
    private fun blockHeight(style: String, u: Float, one: Boolean): Float = when (style) {
        Look.RINGS -> u * 0.532f
        Look.NUMBERS -> u * (if (one) 0.514f - NUMBER_STEP else 0.514f)
        Look.NONE -> 0f
        else -> u * (if (one) 0.586f - BAR_STEP else 0.586f)
    }

    private fun drawMeter(
        ctx: Context, c: Canvas, w: Float, h: Float, snap: Snapshot, now: Long,
        p: Palette, look: Look.Values,
    ) {
        if (look.meter == Look.NONE) return
        val r = meterRect(w, h, look, snap)
        val u = if (snap.limits.size == 1) meterUnit(w, look) else r.width()   // 둘일 때는 전과 점 하나까지 같게

        if (look.plateOn) {
            // 판은 글자 둘레로 좀 더 넓게. 미터기를 모서리까지 끌어도 화면 밖으로는 안 나간다
            val pad = u * 0.055f
            val plate = RectF(
                max(r.left - pad, 0f), max(r.top - pad, 0f),
                min(r.right + pad, w), min(r.bottom + pad, h),
            )
            c.drawRoundRect(
                plate, pad * 1.4f, pad * 1.4f,
                Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = (0xC4 shl 24) or (p.bg and 0xFFFFFF)
                },
            )
        }

        when (look.meter) {
            Look.RINGS -> drawRings(c, r, u, snap, now, p)
            Look.NUMBERS -> drawNumbers(c, r, u, snap, now, p)
            else -> drawBars(c, r, u, snap, now, p)
        }
    }

    /** 막대, 한도마다 한 줄. `[5시간] [47%] [━━게이지━━] [2시간 07분 후]` */
    private fun drawBars(c: Canvas, r: RectF, u: Float, snap: Snapshot, now: Long, p: Palette) {
        c.drawText("클로드 쿨다운", r.left, r.top + u * 0.045f, paint(u * 0.040f, p.faint, REGULAR))

        snap.limits.forEachIndexed { i, limit ->
            val top = r.top + u * (0.1374f + BAR_STEP * i)
            c.drawText(limit.label, r.left, top, paint(u * 0.044f, p.label, REGULAR))

            val pctBase = top + u * 0.100f
            val pctPt = paint(u * 0.104f, if (limit.pct == null) p.faint else p.title, MEDIUM)
            c.drawText(limit.pctText(), r.left, pctBase, pctPt)

            // 배경화면은 보이는 동안 매 프레임 다시 그리므로 남은 시간을 상대 시간으로 써도 안 틀린다
            val leftPt = paint(u * 0.044f, p.faint, REGULAR)
            val left = limit.leftText(now)
            c.drawText(left, r.right - leftPt.measureText(left), pctBase, leftPt)

            val barTop = pctBase + u * 0.0366f
            GaugeRenderer.drawBar(
                c, RectF(r.left, barTop, r.right, barTop + u * 0.0219f), limit.pct, p,
                snap.due(limit, now),
            )
        }
    }

    /** 링, 한도마다 하나 — 시계 옆에 두면 숫자가 덜 겹친다. */
    private fun drawRings(c: Canvas, r: RectF, u: Float, snap: Snapshot, now: Long, p: Palette) {
        val d = u * 0.40f
        val cell = u / 2f

        snap.limits.forEachIndexed { i, limit ->
            val cx = r.left + cell * (i + 0.5f)
            GaugeRenderer.drawArc(
                c, RectF(cx - d / 2f, r.top, cx + d / 2f, r.top + d), limit.pct, p, d * 0.10f,
                snap.due(limit, now),
            )

            val numPt = paint(d * 0.30f, if (limit.pct == null) p.faint else p.title, MEDIUM)
            center(c, limit.pctText(), cx, r.top + d * 0.52f, numPt)
            center(c, limit.label, cx, r.top + d + u * 0.040f, paint(u * 0.045f, p.label, REGULAR))
            center(c, limit.leftText(now), cx, r.top + d + u * 0.095f, paint(u * 0.038f, p.faint, REGULAR))
        }
    }

    /** 숫자만 — 게이지 없이 크게. 잠금화면 시계 아래에 두면 깔끔하다. */
    private fun drawNumbers(c: Canvas, r: RectF, u: Float, snap: Snapshot, now: Long, p: Palette) {
        snap.limits.forEachIndexed { i, limit ->
            val labelBase = r.top + u * (0.046f + NUMBER_STEP * i)
            c.drawText(limit.label, r.left, labelBase, paint(u * 0.046f, p.label, REGULAR))

            val pctBase = labelBase + u * 0.158f
            val pctPt = paint(u * 0.158f, if (limit.pct == null) p.faint else p.title, MEDIUM)
            c.drawText(limit.pctText(), r.left, pctBase, pctPt)

            val leftPt = paint(u * 0.044f, p.faint, REGULAR)
            val left = limit.leftText(now)
            c.drawText(left, r.right - leftPt.measureText(left), pctBase, leftPt)
        }
    }

    private fun center(c: Canvas, text: String, cx: Float, base: Float, pt: Paint) {
        c.drawText(text, cx - pt.measureText(text) / 2f, base, pt)
    }

    private fun paint(size: Float, color: Int, face: Typeface) =
        Paint(Paint.ANTI_ALIAS_FLAG).apply {
            textSize = size
            this.color = color
            typeface = face
        }

    // ---------------------------------------------------------------- 끌어서 옮기기

    /** 손가락이 미터기 판을 짚었는가. 아니면 배경을 끄는 것으로 본다. */
    fun hitsMeter(w: Float, h: Float, look: Look.Values, snap: Snapshot, x: Float, y: Float): Boolean {
        if (look.meter == Look.NONE) return false
        val r = meterRect(w, h, look, snap)
        val grab = meterUnit(w, look) * 0.06f
        return x >= r.left - grab && x <= r.right + grab &&
            y >= r.top - grab && y <= r.bottom + grab
    }

    /**
     * 미터기 판을 끈 만큼 옮긴 값. 자리 계산은 `meterRect` 한 곳에만 있다.
     * 판만 끌 때 클로디는 화면에서 안 움직인다 — 줄어든 판에서 멀어져 내리는 양이 바뀌면 그만큼 저장값을 맞춘다.
     */
    fun dragMeter(w: Float, h: Float, look: Look.Values, snap: Snapshot, dx: Float, dy: Float): Look.Values {
        val r = meterRect(w, h, look, snap)
        val shift = dropShift(look, meterUnit(w, look), snap.limits.size == 1)
        val moved = look.withMeterPos((r.centerX() + dx) / w, (r.centerY() - shift + dy) / h)
        val cy = mascotCy(w, h, look, snap)
        if (!look.mascot || abs(mascotCy(w, h, moved, snap) - cy) < 0.01f) return moved
        return moved.copy(mascotY = dragMascot(w, h, moved, snap, look.mascotX * w, cy).mascotY)
    }

    /** 배경을 끈 만큼 옮긴 값 — 상어면 상어가, 사진이면 잘려 나간 쪽이 따라온다. */
    fun dragBg(ctx: Context, w: Float, h: Float, look: Look.Values, dx: Float, dy: Float): Look.Values {
        if (look.scene == Look.SHARK) return look.withBg(look.bgX + dx / w, look.bgY + dy / h)
        val bmp = photoFor(ctx, photoUri(ctx, look)) ?: return look
        val r = photoRect(bmp, w, h, look)
        val overW = r.width() - w
        val overH = r.height() - h
        return look.withBg(
            if (overW > 1f) -(r.left + dx) / overW else look.bgX,
            if (overH > 1f) -(r.top + dy) / overH else look.bgY,
        )
    }

    // ---------------------------------------------------------------- 사진 읽기

    private var photoKey = ""
    private var photo: Bitmap? = null

    /**
     * 고른 사진. **주소가 같으면 다시 안 읽는다** — 16fps 로 다시 그리는 화면이라
     * 매 프레임 디코딩하면 폰이 뜨거워진다.
     *
     * ★ 캐시 키에 **캔버스 크기를 넣지 말 것.** 색을 재려고 96×211 로 작게 한 번 그리는
     *   길(`onComputeColors`)이 있어서, 크기를 키로 쓰면 그릴 때마다 큰 사진을 다시 읽는다.
     *   크기는 화면 해상도로 한 번만 정하고, 캔버스가 작으면 그릴 때 줄이면 그만이다.
     */
    private fun photoFor(ctx: Context, uri: String): Bitmap? {
        if (uri.isEmpty()) return null
        // ★★ **주소만으로 캐시하면 안 된다.** 쓰던 배경화면은 늘 같은 파일 이름
        //   (`phone_wallpaper.png`)에 덮어써서, 배경을 바꿔도 주소가 그대로다 —
        //   그러면 **배경화면 그리는 프로세스가 옛 그림을 계속 쓴다**(실제로 그랬다).
        //   파일이 마지막으로 바뀐 때를 키에 섞어 내용이 바뀌면 다시 읽게 한다.
        val key = "$uri|${stampOf(uri)}"
        if (key == photoKey && photo != null) return photo
        val dm = ctx.resources.displayMetrics
        photoKey = key
        photo = decodePhoto(ctx, uri, dm.widthPixels, dm.heightPixels)
        return photo
    }

    /** 파일이면 마지막으로 바뀐 때. 고른 사진(content://)은 주소가 바뀌니 0 이면 된다. */
    private fun stampOf(uri: String): Long = try {
        if (uri.startsWith("file://")) {
            java.io.File(android.net.Uri.parse(uri).path ?: "").lastModified()
        } else {
            0L
        }
    } catch (e: Exception) {
        0L
    }

    private fun decodePhoto(ctx: Context, uri: String, w: Int, h: Int): Bitmap? = try {
        val target = android.net.Uri.parse(uri)
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        ctx.contentResolver.openInputStream(target).use { BitmapFactory.decodeStream(it, null, bounds) }
        val opts = BitmapFactory.Options().apply {
            inSampleSize = sampleSize(bounds.outWidth, bounds.outHeight, w, h)
        }
        ctx.contentResolver.openInputStream(target).use { BitmapFactory.decodeStream(it, null, opts) }
    } catch (e: Exception) {
        null   // 지운 사진·권한 만료 — 상어 바다로 내려간다
    } catch (e: OutOfMemoryError) {
        null   // 배경화면이 통째로 죽느니 바다를 보여 준다
    }

    /**
     * 몇 분의 1 로 줄여 읽을지. 잘라 쓸 만큼은 남기되, **화면 넓이의 3배를 넘기지 않는다** —
     * 폰 사진은 4000×3000 이 흔한데(48MB) 배경화면 프로세스는 그만한 메모리를 못 받는다.
     */
    private fun sampleSize(srcW: Int, srcH: Int, w: Int, h: Int): Int {
        if (srcW <= 0 || srcH <= 0 || w <= 0 || h <= 0) return 1
        var s = 1
        while (srcW / (s * 2) >= w && srcH / (s * 2) >= h) s *= 2
        val cap = 3L * w * h
        while (srcW.toLong() / s * (srcH / s) > cap) s *= 2
        return s
    }

    /** 사진을 바꾸면 캐시를 버린다(주소가 같아도 내용이 다를 수 있다). */
    fun forgetPhoto() {
        photoKey = ""
        photo = null
    }
}
