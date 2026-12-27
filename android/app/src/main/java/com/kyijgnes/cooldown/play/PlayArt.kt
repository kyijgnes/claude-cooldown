package com.kyijgnes.cooldown.play

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffColorFilter
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import java.io.File
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.round
import kotlin.math.roundToInt

/**
 * 놀이 그림: 물건 · 닫힌 옷장과 열린 옷장(서랍까지) · 비와 웅덩이 · 물방울 · 그림자 · 반짝 · 오르는 글자.
 * PC `skins/things.py`(창과 옷장 그림) · `rain.py` · `stage.py`(물방울·글자)와 같은 모양이다.
 *
 * - ★ 그림 파일과 네모(px)와 투명도만 받는다. 놀이 자료도 규칙도 캐릭터도 모른다. 자리는 [Yard] 가 정한다.
 * - 그림은 **그릴 크기로 줄여** 쥐고 [MAX_BYTES] 를 넘으면 오래 안 쓴 것부터 놓는다. 옷장과 비는 안 보이게 되면
 *   부르는 쪽이 [drop] 으로 놓는다. 펼치기가 느린 것은 [warm] 을 일꾼 스레드에서 먼저 부른다.
 * - 옷장 그림이 없으면 수수한 네모 장을 그린다. 물건 그림이 없거나 깨졌으면 그 물건만 안 그린다.
 */
class PlayArt(var ink: Ink) {

    /** 바탕과 글자 색. `dark` 는 바탕이 어두운가 (비 그림을 고르는 쪽이 본다). */
    class Ink(val bg: Int, val track: Int, val label: Int, val title: Int, val red: Int) {
        val dark = 0.3f * Color.red(bg) + 0.59f * Color.green(bg) + 0.11f * Color.blue(bg) < 128
    }

    /** 무엇의 그림인가. 묶음째 놓는다. */
    enum class Kind { THING, CLOSET, RAIN }

    /** 장면이 여럿인 그림 한 장 (폰팩의 <장면>: 칸 폭·높이·열·장면 길이). */
    class Reel(val file: File, val w: Int, val h: Int, val cols: Int, val ms: IntArray) {
        private val total = ms.sum()

        fun frameAt(at: Long): Int {
            if (total <= 0) return 0
            var t = at.mod(total.toLong())
            for (i in ms.indices) {
                t -= ms[i]
                if (t < 0) return i
            }
            return ms.size - 1
        }

        fun cell(i: Int): Rect {
            val x = i % cols * w
            val y = i / cols * h
            return Rect(x, y, x + w, y + h)
        }
    }

    // ---------------------------------------------------------------- 그림 창고

    private class Pic(val kind: Kind, val bmp: Bitmap?)

    private val pics = LinkedHashMap<String, Pic>(16, 0.75f, true)

    /** 지금 쥔 그림의 크기 (바이트). */
    val bytes: Long @Synchronized get() = pics.values.sumOf { it.bmp?.allocationByteCount?.toLong() ?: 0L }

    /** 높이 `high` px 로 그릴 그림을 미리 펼친다 (일꾼 스레드에서 불러도 된다). 못 읽는 그림이면 거짓. */
    fun warm(kind: Kind, file: File, high: Float): Boolean = picture(kind, file, high) != null

    /** 그 묶음의 그림을 놓는다: 옷장이 내려갔을 때, 비가 그쳤을 때. */
    @Synchronized
    fun drop(kind: Kind) {
        pics.values.removeAll { it.kind == kind }        // recycle 은 안 한다: 다른 쪽이 이 프레임에 그리고 있을 수 있다
    }

    /** 다 놓는다: 화면이 숨었을 때. */
    @Synchronized
    fun clear() = pics.clear()

    private fun picture(kind: Kind, file: File, high: Float): Bitmap? {
        val h = max(1, ceil(high).toInt())
        val key = "${file.path}|$h"
        synchronized(this) { pics[key] }?.let { return it.bmp }
        val bmp = open(file, h)                           // 잠그지 않고 펼친다: 그리는 쪽이 안 기다린다
        synchronized(this) {
            pics[key]?.let { return it.bmp }
            pics[key] = Pic(kind, bmp)
            val it = pics.entries.iterator()
            while (bytes > MAX_BYTES && pics.size > 1 && it.hasNext()) if (it.next().key != key) it.remove()
        }
        return bmp
    }

    /** 높이 `h` px 보다 크면 줄여서 펼친다 (키우지는 않는다). */
    private fun open(file: File, h: Int): Bitmap? = try {
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(file.path, o)
        var step = 1
        while (o.outHeight / (step * 2) >= h) step *= 2
        val im = BitmapFactory.decodeFile(file.path, BitmapFactory.Options().apply {
            inSampleSize = step
            inPreferredConfig = Bitmap.Config.ARGB_8888
        })
        if (im == null || im.height <= h) im
        else Bitmap.createScaledBitmap(im, max(1, (im.width * h / im.height.toFloat()).roundToInt()), h, true)
    } catch (e: Throwable) {                              // 깨진 그림이거나 메모리가 모자라다: 그 그림만 안 나온다
        null
    }

    private val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val path = Path()

    private fun alpha(a: Float) = (a.coerceIn(0f, 1f) * 255).roundToInt()

    private fun fill(color: Int, a: Float = 1f) = pen.apply {
        style = Paint.Style.FILL
        this.color = color
        alpha = (Color.alpha(color) * a.coerceIn(0f, 1f)).roundToInt()
    }

    private fun line(color: Int, wide: Float) = pen.apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeWidth = wide
        this.color = color
    }

    // ---------------------------------------------------------------- 물건

    /** 물건 하나. 그림을 못 읽으면 안 그리고 거짓. */
    fun thing(c: Canvas, file: File, box: RectF, a: Float = 1f): Boolean {
        val bmp = picture(Kind.THING, file, box.height()) ?: return false
        paint.alpha = alpha(a)
        c.drawBitmap(bmp, null, box, paint)
        return true
    }

    /** 떠 있는 것 아래 바닥의 그림자. `high` 는 뜬 높이(px): 높을수록 작고 옅다. 어두운 바탕에서는 밝은 색. */
    fun shadow(c: Canvas, x: Float, floor: Float, wide: Float, high: Float, a: Float = 1f) {
        val k = 1 / (1 + max(0f, high) / max(1f, wide * 2))
        val w = wide * 0.42f * (0.5f + 0.5f * k)
        val h = w * 0.16f
        c.drawOval(x - w, floor - h, x + w, floor + h, fill(if (ink.dark) ink.label else Color.BLACK, (if (ink.dark) 0.35f else 0.2f) * k * a))
    }

    // ---------------------------------------------------------------- 옷장

    /** 닫힌 옷장. `box` 는 다 올라왔을 때의 네모, `p` 는 올라온 몫: 바닥선 뒤에서 솟는다. */
    fun closetShut(c: Canvas, file: File?, box: RectF, p: Float) {
        if (p <= 0f) return
        c.save()
        c.clipRect(box.left - 1, box.top - 1, box.right + 1, box.bottom)
        c.translate(0f, (1 - p.coerceAtMost(1f)) * box.height())
        val bmp = file?.let { picture(Kind.CLOSET, it, box.height()) }
        if (bmp == null) plainShut(c, box) else {
            paint.alpha = 255
            c.drawBitmap(bmp, null, box, paint)
        }
        c.restore()
    }

    /** 열린 옷장에 걸린 옷이나 서랍 속 물건. `gone` 이면 입었거나 꺼내 든 것: 옷 모양 그늘만 남긴다. */
    class Hung(val file: File, val box: RectF, val gone: Boolean = false)

    /**
     * 열린 옷장. `box` 는 `file` 을 그릴 네모(서랍이 열렸으면 서랍이 열린 그림과 그 네모), `mark` 는 닫기 × 의 네모.
     * `file` 이 없으면 네모 장. `lit` 은 손가락이 눌린 옷·물건, `litDrawer` 는 눌린 서랍의 네모.
     */
    fun closetOpen(
        c: Canvas, file: File?, box: RectF, clothes: List<Hung>, goods: List<Hung>, mark: RectF,
        lit: Hung? = null, litDrawer: RectF? = null, litMark: Boolean = false,
    ) {
        val bmp = file?.let { picture(Kind.CLOSET, it, box.height()) }
        if (bmp == null) plainOpen(c, box, clothes.size) else {
            paint.alpha = 255
            c.drawBitmap(bmp, null, box, paint)
            if (litDrawer != null) {                      // 눌린 서랍: 밝은 데만 더 밝게, 검은 테두리는 그대로
                c.save()
                c.clipRect(litDrawer)
                paint.colorFilter = LAMP
                c.drawBitmap(bmp, null, box, paint)
                paint.colorFilter = null
                c.restore()
            }
        }
        for (h in clothes + goods) hang(c, h, h === lit)
        closeMark(c, mark, litMark)
    }

    private fun hang(c: Canvas, h: Hung, lit: Boolean) {
        val bmp = picture(Kind.CLOSET, h.file, h.box.height()) ?: return
        if (h.gone) {
            paint.colorFilter = PorterDuffColorFilter(ink.label, PorterDuff.Mode.SRC_IN)
            paint.alpha = if (lit) 150 else 90
        } else {
            paint.alpha = 255
        }
        val up = if (lit && !h.gone) h.box.height() * 0.06f else 0f
        c.save()
        c.translate(0f, -up)
        c.drawBitmap(bmp, null, h.box, paint)
        c.restore()
        paint.colorFilter = null
    }

    private fun closeMark(c: Canvas, m: RectF, lit: Boolean) {
        val r = m.width() / 2
        val x = m.centerX()
        val y = m.centerY()
        val edge = r / 9
        c.drawCircle(x, y, r - edge / 2, fill(if (lit) ink.red else ink.bg))
        c.drawCircle(x, y, r - edge / 2, line(ink.label, edge))
        val d = r * 0.36f
        val pen = line(if (lit) ink.bg else ink.title, r * 0.2f)
        c.drawLine(x - d, y - d, x + d, y + d, pen)
        c.drawLine(x - d, y + d, x + d, y - d, pen)
    }

    /** 팩에 옷장 그림이 없을 때의 닫힌 장: 문 두 짝과 손잡이. */
    private fun plainShut(c: Canvas, b: RectF) {
        val k = b.height() / Yard.CLOSET_KEY
        plate(c, b, k)
        val x = b.centerX()
        c.drawLine(x, b.top + 5 * k, x, b.bottom - 6 * k, line(ink.label, 2 * k))
        for (s in intArrayOf(-1, 1)) c.drawCircle(x + s * 5 * k, b.centerY(), 1.7f * k, fill(ink.label))
    }

    /** 팩에 옷장 그림이 없을 때의 열린 장: 네 벌마다 봉 하나 ([Yard.plainShape] 와 같은 줄 수). */
    private fun plainOpen(c: Canvas, b: RectF, clothes: Int) {
        val k = b.height() / Yard.plainShape(clothes).h
        plate(c, b, k)
        c.drawRoundRect(b.left + 7 * k, b.top + 7 * k, b.right - 7 * k, b.bottom - 7 * k, 3 * k, 3 * k, fill(ink.bg))
        for (i in 1 until Yard.plainRows(clothes)) {
            val y = b.top + (10 + 46 * i) * k
            c.drawLine(b.left + 8 * k, y, b.right - 8 * k, y, line(ink.label, 2 * k))
        }
    }

    private fun plate(c: Canvas, b: RectF, k: Float) {
        c.drawRoundRect(b, 5 * k, 5 * k, fill(ink.track))
        c.drawRoundRect(b.left + k, b.top + k, b.right - k, b.bottom - k, 4 * k, 4 * k, line(ink.label, 2 * k))
    }

    // ---------------------------------------------------------------- 비

    /**
     * 비가 내린다: 옆으로 이어지는 그림을 바닥부터 구름까지 쌓아 늘어놓고 `shape`(구름 아래 사다리꼴, [Yard.rainShape] 를 px 로)
     * 안에서만 보인다. 그림은 `left` 에 붙어 있어 캐릭터가 움직여도 빗줄기가 안 끌린다.
     * `high`·`dropHigh` 는 빗줄기와 튀는 물방울의 높이, `cover` 는 비가 안 떨어지는 네모(우산 아래).
     * 그림을 못 읽으면 거짓 (부르는 쪽이 물방울로 대신한다).
     */
    fun rain(
        c: Canvas, lines: Reel, high: Float, drops: Reel?, dropHigh: Float, shape: FloatArray, left: Float, ms: Long,
        cover: RectF? = null,
    ): Boolean {
        val rows = picture(Kind.RAIN, lines.file, sheetHigh(lines, high)) ?: return false
        val floor = shape[5]
        path.rewind()
        path.moveTo(shape[0], shape[1])
        for (i in 2 until shape.size step 2) path.lineTo(shape[i], shape[i + 1])
        path.close()
        c.save()
        c.clipPath(path)
        if (cover != null) c.clipOutRect(cover)
        tiles(c, rows, lines, high, shape, left, floor, ms, up = true)
        if (drops != null) picture(Kind.RAIN, drops.file, sheetHigh(drops, dropHigh))
            ?.let { tiles(c, it, drops, dropHigh, shape, left, floor, ms) }
        c.restore()
        return true
    }

    private fun tiles(c: Canvas, bmp: Bitmap, r: Reel, high: Float, shape: FloatArray, left: Float, floor: Float, ms: Long, up: Boolean = false) {
        val wide = r.w * high / r.h
        val lo = min(shape[0], shape[6])
        val hi = max(shape[2], shape[4])
        val from = floor((lo - left) / wide).toInt()
        val src = cut(bmp, r, r.frameAt(ms))
        paint.alpha = 255
        for (i in from..floor((hi - left) / wide).toInt()) {
            // 이음매가 비치지 않게 양 끝을 점에 맞춘다
            var low = floor
            do {
                val top = if (up) round(low - high) else low - high
                c.drawBitmap(bmp, src, RectF(round(left + i * wide), top, round(left + (i + 1) * wide), low), paint)
                low = top
            } while (up && high >= 1f && low > shape[1])
        }
    }

    /** 웅덩이. 바닥 가운데가 (`x`, `floor`), `high` 는 지금 크기, `a` 는 마르면서 옅어지는 정도. */
    fun pool(c: Canvas, r: Reel, x: Float, floor: Float, high: Float, ms: Long, a: Float) {
        if (high <= 0f || a <= 0f) return
        val bmp = picture(Kind.RAIN, r.file, r.h * ceil(r.ms.size / r.cols.toFloat())) ?: return
        val w = r.w * high / r.h
        paint.alpha = alpha(a)
        c.drawBitmap(bmp, cut(bmp, r, r.frameAt(ms)), RectF(x - w / 2, floor - high, x + w / 2, floor), paint)
    }

    /** 장면 하나가 `high` px 가 되는 그림 전체의 높이. */
    private fun sheetHigh(r: Reel, high: Float) = ceil(high) * ceil(r.ms.size / r.cols.toFloat())

    /** 줄여 펼친 그림에서 그 장면의 자리. */
    private fun cut(bmp: Bitmap, r: Reel, i: Int): Rect {
        val s = r.cell(i)
        val kx = bmp.width / (r.w * min(r.cols, r.ms.size)).toFloat()
        val ky = bmp.height / (r.h * ceil(r.ms.size / r.cols.toFloat()))
        return Rect((s.left * kx).roundToInt(), (s.top * ky).roundToInt(), (s.right * kx).roundToInt(), (s.bottom * ky).roundToInt())
    }

    // ---------------------------------------------------------------- 튀는 것

    /** 물방울과 글자들. (`x`, `y`) 는 캐릭터 발 가운데, `u` 는 칸 하나(px). */
    fun bits(c: Canvas, all: List<Yard.Bit>, x: Float, y: Float, u: Float) {
        for (b in all) {
            val bx = x + b.x * u
            val by = y + b.y * u
            if (b.text.isEmpty()) drop(c, bx, by, u * Yard.PX) else word(c, b.text, bx, by, u * Yard.PX)
        }
    }

    /** 물방울 하나 (6×8 PC px). (`x`, `y`) 는 한가운데. */
    private fun drop(c: Canvas, x: Float, y: Float, k: Float) {
        path.rewind()
        path.moveTo(x, y - 4 * k)
        path.quadTo(x + 2.4f * k, y - 0.6f * k, x + 2.4f * k, y + 1.4f * k)
        path.arcTo(x - 2.4f * k, y - k, x + 2.4f * k, y + 3.8f * k, 0f, 180f, false)
        path.quadTo(x - 2.4f * k, y - 0.6f * k, x, y - 4 * k)
        path.close()
        c.drawPath(path, fill(WATER))
    }

    /** 바탕색 테두리를 두른 글자. (`x`, `y`) 는 한가운데. */
    private fun word(c: Canvas, text: String, x: Float, y: Float, k: Float) {
        val color = when (text) { "♥" -> PINK; Yard.SPARK -> GOLD; else -> ink.title }
        pen.typeface = Typeface.DEFAULT_BOLD
        pen.textSize = 12 * k
        pen.textAlign = Paint.Align.CENTER
        val base = y - (pen.ascent() + pen.descent()) / 2
        c.drawText(text, x, base, line(ink.bg, 2 * k).apply { strokeJoin = Paint.Join.ROUND })
        c.drawText(text, x, base, fill(color))
    }

    companion object {
        /** 물건·옷장·비를 합쳐 쥐는 한도 (설계 10절). */
        const val MAX_BYTES = 12L * 1024 * 1024
        private val WATER = Color.parseColor("#6db7ee")
        private val PINK = Color.parseColor("#ff6f91")
        private val GOLD = Color.parseColor("#ffd54a")
        private val LAMP = ColorMatrixColorFilter(ColorMatrix().apply { setScale(1.3f, 1.3f, 1.3f, 1f) })

        /** [Yard] 의 네모(칸)를 px 로. (`ox`, `oy`) 는 원점, `u` 는 칸 하나. */
        fun rect(b: Yard.Box, ox: Float, oy: Float, u: Float) =
            RectF(ox + b.l * u, oy + b.t * u, ox + b.r * u, oy + b.b * u)
    }
}
