package com.kyijgnes.cooldown.play

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import com.kyijgnes.cooldown.Palette
import com.kyijgnes.cooldown.play.PlayArt.Hung
import com.kyijgnes.cooldown.play.PlayArt.Kind
import com.kyijgnes.cooldown.play.PlayArt.Reel
import com.kyijgnes.cooldown.play.Yard.Box
import com.kyijgnes.cooldown.play.Yard.Cloth
import com.kyijgnes.cooldown.play.Yard.Field
import com.kyijgnes.cooldown.play.Yard.PX
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * 놀이 그림. 그림은 시험이 스스로 그린 네모·동그라미다. 미리보기는 `build/미리보기/놀이그림_{밝게,어둡게}.png`:
 * 폭 1080px 폰의 놀이터(칸 14.8px, 300dp)를 상태마다 하나씩 세로로 쌓았다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class PlayArtPreviewTest {
    private val out = File("build/미리보기").apply { mkdirs() }
    private val dir = File("build/놀이시험").apply { mkdirs() }
    private val pal get() = Palette(RuntimeEnvironment.getApplication())
    private fun art() = pal.let { PlayArt(PlayArt.Ink(it.bg, it.track, it.label, it.title, it.red)) }

    // ---------------------------------------------------------------- 시험 그림
    private fun draw(name: String, w: Int, h: Int, paint: (Canvas, Paint) -> Unit): File {
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        paint(Canvas(bmp), Paint(Paint.ANTI_ALIAS_FLAG))
        return File(dir, "$name.png").apply { outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) } }
    }

    private fun Paint.ink(color: String, wide: Float = 0f) = apply {
        this.color = Color.parseColor(color)
        style = if (wide > 0) Paint.Style.STROKE else Paint.Style.FILL
        strokeWidth = wide
    }

    private fun ball(name: String, color: String, w: Int = 96, h: Int = 96) = draw(name, w, h) { c, p ->
        val box = RectF(5f, 5f, w - 5f, h - 5f)
        c.drawOval(box, p.ink(color)); c.drawOval(box, p.ink(LINE, 7f))
    }

    private fun crate(name: String, color: String, w: Int = 96, h: Int = 96) = draw(name, w, h) { c, p ->
        val box = RectF(5f, 5f, w - 5f, h - 5f)
        c.drawRoundRect(box, 9f, 9f, p.ink(color)); c.drawRoundRect(box, 9f, 9f, p.ink(LINE, 7f))
        c.drawLine(w / 2f, 5f, w / 2f, h - 5f, p)
    }

    private fun shirt(name: String, color: String) = draw(name, 160, 170) { c, p ->
        val path = Path().apply {
            moveTo(52f, 10f); lineTo(108f, 10f); lineTo(152f, 56f); lineTo(126f, 82f); lineTo(118f, 74f); lineTo(118f, 162f)
            lineTo(42f, 162f); lineTo(42f, 74f); lineTo(34f, 82f); lineTo(8f, 56f); close()
        }
        c.drawPath(path, p.ink(color)); c.drawPath(path, p.ink(LINE, 8f))
    }

    private fun closet(name: String, open: Boolean, pulled: Boolean = false) =
        draw(name, if (open) 741 else 360, if (open) 510 else 414) { c, p ->
            val w = if (open) 741f else 360f
            val h = if (open) 510f else 414f
            c.drawRoundRect(6f, 6f, w - 6, h - 6, 20f, 20f, p.ink("#c98f5a"))
            if (open) c.drawRect(50f, 40f, 628f, 396f, p.ink("#7a4f2e"))
            c.drawRoundRect(6f, 6f, w - 6, h - 6, 20f, 20f, p.ink(LINE, 10f))
            if (!open) c.drawLine(w / 2, 6f, w / 2, h - 6, p)
            else c.drawRect(57f, 408f, 621f, if (pulled) 490f else 471f, p.ink(if (pulled) "#5a3920" else "#e0ad78"))
            if (open) c.drawRect(57f, 408f, 621f, if (pulled) 490f else 471f, p.ink(LINE, 6f))
        }

    /** 옆으로 이어지는 빗줄기 `n` 장면을 `cols` 열로 이은 그림. */
    private fun rainReel(name: String, color: String, w: Int, h: Int, n: Int, cols: Int, drop: Boolean) = Reel(
        draw(name, w * cols, h * ((n + cols - 1) / cols)) { c, p ->
            for (i in 0 until n) {
                c.save()
                c.translate((i % cols * w).toFloat(), (i / cols * h).toFloat())
                c.clipRect(0, 0, w, h)
                p.ink(color, 2f)
                if (drop) for (k in 0 until w / 14) c.drawLine(k * 14f + 4, h - 1f, k * 14f + 7, h - 3f - (k + i) % 3 * 2, p)
                else for (k in 0 until w / 6) for (row in -2..2) {      // 위아래로 이어지게 h 의 절반마다
                    val y = (k * 53 + i * h / n) % (h / 2) + row * h / 2f
                    c.drawLine(k * 6f + 3, y, k * 6f + 3, y + 24, p)
                }
                c.restore()
            }
        }, w, h, cols, IntArray(n) { 80 })

    private val shutIm by lazy { closet("장닫힘", false) }
    private val openIm by lazy { closet("장열림", true) }
    private val pulledIm by lazy { closet("장서랍", true, true) }
    private val shirts by lazy { listOf("#6aa5e8", "#f3cf62", "#f29ab2", "#b79ae0", "#69b86b", "#ef6f6c", "#ffffff").mapIndexed { i, c -> shirt("옷$i", c) } }
    private val goodsIm by lazy {
        listOf(ball("공", "#ef6f6c"), crate("상자", "#e8b45a"), ball("잎", "#69b86b", 60, 96), crate("책", "#6aa5e8", 120, 80),
            ball("구슬", "#b79ae0", 80, 80), crate("벽돌", "#c96f4a", 150, 60))
    }
    private val spots = listOf(155f to 282f, 339f to 282f, 523f to 282f, 140f to 396f, 273f to 396f, 405f to 396f, 538f to 396f)
    private val shape = Yard.OpenShape(741f, 510f, 150f, floatArrayOf(57f, 408f, 564f, 63f), List(6) { floatArrayOf(124f + 86 * it, 444f, 54f) })
    private fun cloth(i: Int) = Cloth(160f / 170f, spots[i].let { (x, y) -> floatArrayOf(x, y, if (i < 3) 165f else 92f) })

    // ---------------------------------------------------------------- 무대 한 칸
    private val high = 790f
    private val field = Field((high - 2.8f * U) / U, 0f, 1080 / U, Box(0f, 0f, 1080 / U, high / U))
    private fun Box.px() = PlayArt.rect(this, 0f, 0f, U)
    private fun aspect(f: File) = android.graphics.BitmapFactory.decodeFile(f.path).let { it.width / it.height.toFloat() }

    private fun stand(f: File, x: Float, key: Float, up: Float = 0f) =
        (key * PX).let { h -> (h * aspect(f)).let { w -> Box(x - w / 2, field.floor - h - up, x + w / 2, field.floor - up) } }

    /** 캐릭터 자리 (크기 가늠용 동그라미). */
    private fun who(c: Canvas, x: Float, y: Float = field.floor): Box {
        val b = Box(x - 5f, y - 13f, x + 5f, y)
        c.drawOval(b.px(), Paint(Paint.ANTI_ALIAS_FLAG).ink("#fff6e8")); c.drawOval(b.px(), Paint(Paint.ANTI_ALIAS_FLAG).ink(LINE, 5f))
        return b
    }

    private fun open(a: PlayArt, c: Canvas, packed: Boolean, n: Int, pulled: Boolean = false, worn: Int = -1, litAt: Int = -1): Yard.OpenCloset {
        val shut = Yard.closetBox(field, (if (packed) 45 * 360f / 414f else Yard.CLOSET_W) * PX, (if (packed) 45f else Yard.CLOSET_KEY) * PX)
        val o = Yard.openCloset(field, shut, if (packed) shape else Yard.plainShape(n),
            List(n) { if (packed) cloth(it) else Cloth(160f / 170f) })
        val hung = o.slots.mapIndexed { i, s -> Hung(shirts[i % shirts.size], s.px(), i == worn) }
        val goods = if (pulled) o.goods(goodsIm.map(::aspect)).mapIndexed { i, b -> Hung(goodsIm[i], b.px()) } else emptyList()
        a.closetOpen(c, if (!packed) null else if (pulled) pulledIm else openIm, (if (pulled) o.pulledBox else o.box).px(),
            hung, goods, o.closeMark().px(), hung.getOrNull(litAt), if (litAt == -2) o.drawer!!.px() else null)
        return o
    }

    private fun scenes(a: PlayArt): List<Pair<String, (Canvas) -> Unit>> {
        val color = if (a.ink.dark) "#a9d4f5" else "#4b8fc9"
        val lines = rainReel("비$color", color, 274, 154, 5, 3, false)
        val drops = rainReel("튐$color", color, 186, 9, 2, 1, true)
        val pool = Reel(draw("웅덩이", 41, 14) { c, p -> c.drawOval(0f, 1f, 41f, 13f, p.ink("#8cc4ee")) }, 41, 14, 1, intArrayOf(100))
        fun rain(c: Canvas, cover: Boolean) {
            val x = 36f
            val head = field.floor - 13f - Yard.CLOUD_UP
            val s = Yard.rainShape(x, x - 2, head, field.floor).map { it * U }.toFloatArray()
            a.pool(c, pool, x * U, field.floor * U, 14 * 0.9f * PX * U, 0, 1f)
            assertTrue(a.rain(c, lines, 154 * PX * U * Yard.RAIN_FINE, drops, 9 * PX * U * Yard.RAIN_FINE, s, -60 * PX * U, 100,
                if (cover) RectF((x - 4.2f) * U, (field.floor - 9.4f) * U, (x + 4.2f) * U, field.floor * U) else null))
            if (!cover) who(c, x)
            else c.drawArc(RectF((x - 5) * U, (field.floor - 9.8f) * U, (x + 5) * U, (field.floor - 3) * U), 180f, 180f, true,
                Paint(Paint.ANTI_ALIAS_FLAG).ink("#69b86b"))
            a.thing(c, goodsIm[3], stand(goodsIm[3], x - 2, 26f, 13f + Yard.CLOUD_UP).px())
        }
        return listOf(
            "물건 · 반쯤 나타난 물건 · 떠 있는 물건과 그림자 · 닫힌 옷장" to { c ->
                who(c, 36f)
                goodsIm.take(3).forEachIndexed { i, f -> assertTrue(a.thing(c, f, stand(f, 6f + i * 9, listOf(24f, 33f, 45f)[i]).px())) }
                a.thing(c, goodsIm[4], stand(goodsIm[4], 47f, 30f).px(), 0.4f)
                a.shadow(c, 56f * U, field.floor * U, 8f * U, 12f * U)
                a.thing(c, goodsIm[3], stand(goodsIm[3], 56f, 24f, 12f).px())
                a.closetShut(c, shutIm, Yard.closetBox(field, 45 * PX * 360 / 414, 45 * PX).px(), 1f)
            },
            "올라오는 옷장 (왼쪽은 그림 없는 팩의 네모 장)" to { c ->
                for ((i, p) in listOf(0.3f, 0.7f, 1f).withIndex()) {
                    val shift = Yard.closetBox(field, Yard.CLOSET_W * PX, Yard.CLOSET_KEY * PX).move(-62f + i * 12, 0f)
                    a.closetShut(c, null, shift.px(), p)
                    a.closetShut(c, shutIm, Yard.closetBox(field, 45 * PX * 360 / 414, 45 * PX).move(-24f + i * 12, 0f).px(), p)
                }
            },
            "열린 옷장 (셋째 옷은 입음, 둘째 옷은 눌림)" to { c -> open(a, c, true, 7, worn = 2, litAt = 1) },
            "눌린 서랍" to { c -> open(a, c, true, 7, litAt = -2) },
            "열린 서랍" to { c -> open(a, c, true, 7, pulled = true, worn = 0) },
            "그림 없는 팩의 열린 장 (옷 일곱)" to { c -> who(c, 20f); open(a, c, false, 7, worn = 2, litAt = 5) },
            "그림 없는 팩의 열린 장 (옷 둘)" to { c -> who(c, 20f); open(a, c, false, 2) },
            "비 · 튀는 물방울 · 웅덩이" to { c -> rain(c, false) },
            "우산 아래는 비가 없음" to { c -> rain(c, true) },
            "물 튐 · 젖은 몸 · 비 그림 없는 비 · 반짝 · 글자" to { c ->
                var k = 0
                val b = Yard.Bits { listOf(0.1f, 0.8f, 0.4f, 0.95f, 0.6f, 0.25f)[k++ % 6] }
                for ((i, make) in listOf<() -> Unit>(
                    { b.splash(10f, 13f) }, { repeat(3) { b.drip(10f, 13f, false); b.step(0.1f) } },
                    { repeat(3) { b.drip(10f, 13f, true); b.step(0.12f) } }, { repeat(4) { b.sparkle(10f, 13f) } },
                    { b.say("냠", 10f, 13f); b.say("♥", 10f, 13f) },
                ).withIndex()) {
                    b.clear(); make(); b.step(0.06f)
                    val x = 8f + i * 14
                    who(c, x)
                    a.bits(c, b.all, x * U, field.floor * U, U)
                }
            },
        )
    }

    private fun preview(name: String) {
        val a = art()
        val list = scenes(a)
        val bmp = Bitmap.createBitmap(1080, (high * list.size).toInt(), Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(pal.bg)
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 30f }
        list.forEachIndexed { i, (title, paint) ->
            c.save()
            c.translate(0f, i * high)
            c.clipRect(0f, 0f, 1080f, high)
            p.color = pal.line; p.strokeWidth = 5f
            c.drawLine(U, field.floor * U, 1080 - U, field.floor * U, p)
            paint(c)
            p.color = pal.title
            c.drawText(title, 20f, 40f, p)
            c.restore()
        }
        File(out, "$name.png").outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
        assertTrue("쥔 그림 ${a.bytes}", a.bytes in 1..PlayArt.MAX_BYTES)
    }

    @Test
    fun `놀이 그림 밝게 미리보기`() = preview("놀이그림_밝게")

    @Test
    @Config(qualifiers = "+night")
    fun `놀이 그림 어둡게 미리보기`() = preview("놀이그림_어둡게")

    // ---------------------------------------------------------------- 약속
    private fun blank(w: Int = 200, h: Int = 200) = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    private fun Bitmap.drawn(): Int = (0 until width * height).count { getPixel(it % width, it / width) != 0 }

    @Test
    fun `깨진 물건은 안 그리고 옷장은 네모 장이 나온다`() {
        val a = art()
        val bad = File(dir, "깨짐.png").apply { writeText("그림 아님") }
        val bmp = blank()
        val c = Canvas(bmp)
        val box = RectF(10f, 10f, 180f, 180f)
        for (f in listOf(bad, File(dir, "없음.png"))) {
            assertFalse(a.thing(c, f, box)); assertFalse(a.warm(Kind.THING, f, 50f))
            assertFalse(a.rain(c, Reel(f, 10, 10, 1, intArrayOf(80)), 50f, null, 0f, floatArrayOf(0f, 0f, 200f, 0f, 200f, 200f, 0f, 200f), 0f, 0))
            a.pool(c, Reel(f, 10, 10, 1, intArrayOf(80)), 50f, 100f, 20f, 0, 1f)
            assertEquals(0, bmp.drawn())
        }
        for (f in listOf(null, bad)) {
            val one = blank().also { a.closetShut(Canvas(it), f, box, 1f) }
            assertEquals(a.ink.track, one.getPixel(30, 60))
            val two = blank().also { a.closetOpen(Canvas(it), f, box, emptyList(), emptyList(), RectF(150f, 10f, 180f, 40f)) }
            assertEquals(a.ink.bg, two.getPixel(95, 95))
        }
    }

    @Test
    fun `닫힌 장은 바닥선 아래로 안 나오고 다 내려가면 안 보인다`() {
        val a = art()
        val box = RectF(40f, 40f, 120f, 140f)
        for (f in listOf(null, shutIm)) {
            assertEquals(0, blank().also { a.closetShut(Canvas(it), f, box, 0f) }.drawn())
            val half = blank().also { a.closetShut(Canvas(it), f, box, 0.5f) }
            assertEquals("윗부분은 비어 있다", 0, half.getPixel(80, 85))
            assertNotEquals(0, half.getPixel(60, 120))
            for (x in 0 until 200) for (y in 140 until 200) assertEquals(0, half.getPixel(x, y))
        }
    }

    @Test
    fun `비는 정한 자리 안에만 내리고 우산 아래는 빈다`() {
        val a = art()
        val full = Reel(draw("가득", 20, 40) { c, _ -> c.drawColor(Color.BLUE) }, 20, 20, 1, intArrayOf(50, 50))
        val shape = floatArrayOf(80f, 40f, 120f, 40f, 160f, 200f, 40f, 200f)
        val bmp = blank()
        assertTrue(a.rain(Canvas(bmp), full, 160f, null, 0f, shape, -30f, 60, RectF(90f, 120f, 110f, 200f)))
        assertEquals(Color.BLUE, bmp.getPixel(100, 60)); assertEquals(Color.BLUE, bmp.getPixel(60, 190))
        for ((x, y) in listOf(50 to 60, 150 to 60, 100 to 30, 100 to 150, 20 to 190)) assertEquals("$x,$y", 0, bmp.getPixel(x, y))
    }

    @Test
    fun `이어 붙인 비에 틈이 없다`() {
        val a = art()
        val full = Reel(draw("틈", 37, 20) { c, _ -> c.drawColor(Color.BLUE) }, 37, 20, 1, intArrayOf(50))
        val bmp = blank()
        a.rain(Canvas(bmp), full, 27.3f, null, 0f, floatArrayOf(0f, 160f, 200f, 160f, 200f, 200f, 0f, 200f), -11.7f, 0)
        for (x in 1 until 199) assertTrue("x=$x ${Integer.toHexString(bmp.getPixel(x, 190))}", Color.alpha(bmp.getPixel(x, 190)) > 250)
        for (y in 161 until 200) assertTrue("구름까지 쌓인다 y=$y", Color.alpha(bmp.getPixel(100, y)) > 250)
    }

    @Test
    fun `그림은 그릴 크기로 쥐고 묶음째 놓고 한도를 안 넘는다`() {
        val a = art()
        assertTrue(a.warm(Kind.CLOSET, openIm, 100f))
        assertTrue("그릴 크기만큼만: ${a.bytes}", a.bytes <= 146L * 100 * 4 + 4096)
        val was = a.bytes
        assertTrue(a.warm(Kind.CLOSET, openIm, 100f))
        assertEquals("두 번 안 쥔다", was, a.bytes)
        assertTrue(a.warm(Kind.THING, goodsIm[0], 40f))
        a.drop(Kind.CLOSET)
        assertTrue(a.bytes in 1 until was)
        for (h in 300..505 step 5) { a.warm(Kind.CLOSET, openIm, h.toFloat()); assertTrue(a.bytes <= PlayArt.MAX_BYTES) }
        a.clear()
        assertEquals(0L, a.bytes)
    }

    @Test
    fun `비 장면은 길이대로 넘어가고 되풀이한다`() {
        val r = Reel(goodsIm[0], 10, 20, 2, intArrayOf(50, 100, 50))
        assertEquals(listOf(0, 0, 1, 1, 2, 0), listOf(0L, 49L, 50L, 149L, 150L, 200L).map(r::frameAt))
        assertEquals(android.graphics.Rect(0, 20, 10, 40), r.cell(2))
    }

    private companion object {
        const val U = 1080f / 95f * 1.3f
        const val LINE = "#4a3b35"
    }
}
