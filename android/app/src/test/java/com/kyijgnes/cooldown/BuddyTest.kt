package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import com.kyijgnes.cooldown.widget.WidgetClaudi
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * 캐릭터팩(`BuddyPack`·`Buddy`) — 가져오기 검사 · 누르기 단계 · 1모션 · 미리보기 그림(`build/미리보기/캐릭터_*.png`).
 * 그림은 여기서 색 네모로 그려 만든다(저장소에 남의 그림을 안 둔다).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class BuddyTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }

    @Before
    fun clean() {
        BuddyPack.root(ctx).deleteRecursively()
        BuddyPack.setActive(ctx, null)
    }

    /** 색 네모 장면 n 개를 늘어놓은 묶음 그림 (PNG 바이트. 폰은 내용으로 형식을 알아본다). */
    private fun sheet(n: Int, color: Int, w: Int = 40, h: Int = 60, cols: Int = 4): ByteArray {
        val rows = (n + cols - 1) / cols
        val bmp = Bitmap.createBitmap(w * minOf(cols, n), h * rows, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        val p = Paint()
        for (i in 0 until n) {
            p.color = color
            p.alpha = 255 - i * 20
            val x = (i % cols) * w
            val y = (i / cols) * h
            c.drawRect((x + 4).toFloat(), (y + 6 + i % 3).toFloat(), (x + w - 4).toFloat(), (y + h).toFloat(), p)
        }
        return ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
    }

    private val motions = linkedMapOf(
        "서기" to (4 to Color.rgb(90, 160, 220)), "걷기" to (4 to Color.rgb(90, 200, 120)),
        "놀람" to (3 to Color.rgb(250, 200, 40)), "짜증" to (3 to Color.rgb(240, 140, 40)),
        "화남" to (3 to Color.rgb(230, 60, 40)), "포기" to (3 to Color.rgb(120, 120, 120)),
        "기절" to (8 to Color.rgb(160, 80, 200)), "모르는동작" to (2 to Color.BLACK),
    )

    /** 새 동작 아홉 (12-02) — `pack(withNew = true)` 일 때만 넣는다. 없는 팩이 옛 팩이다. */
    private val newMotions = linkedMapOf(
        "어질" to (3 to Color.rgb(250, 120, 200)), "헤롱" to (3 to Color.rgb(200, 90, 230)),
        "끌림" to (2 to Color.rgb(40, 200, 200)), "날아감" to (2 to Color.rgb(60, 120, 250)),
        "헉헉" to (3 to Color.rgb(160, 220, 80)), "꽈당" to (3 to Color.rgb(140, 70, 30)),
        "허우적" to (2 to Color.rgb(250, 90, 120)), "간지럼" to (3 to Color.rgb(255, 170, 60)),
        "먹기" to (3 to Color.rgb(110, 180, 110)),
    )

    private fun pack(name: String = "시험떡", extra: List<Pair<String, ByteArray>> = emptyList(),
                     manifestName: String = "폰팩.json", withNew: Boolean = false,
                     wide: Map<String, Int> = emptyMap()): ByteArray {
        val files = ArrayList<Pair<String, ByteArray>>()
        val table = JSONObject()
        var k = 0
        for ((m, spec) in if (withNew) motions + newMotions else motions) {
            val (n, color) = spec
            val pic = "c0/%016x.webp".format(++k)
            val w = wide[m] ?: 40
            files.add(pic to sheet(n, color, w))
            table.put(m, JSONArray().put(JSONObject().put("그림", pic).put("폭", w).put("높이", 60).put("열", 4)
                .put("ms", JSONArray(List(n) { 200 })).put("되감기", 0)))
        }
        val manifest = JSONObject().put("형식", 1).put("바 캐릭터", name).put("캐릭터", JSONArray().put(
            JSONObject().put("이름", name).put("폴더", "c0").put("보는 쪽", "오른쪽").put("동작", table)))
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { z ->
            z.putNextEntry(ZipEntry(manifestName)); z.write(manifest.toString().toByteArray()); z.closeEntry()
            for ((n, b) in files + extra) { z.putNextEntry(ZipEntry(n)); z.write(b); z.closeEntry() }
        }
        return bytes.toByteArray()
    }

    private fun import(b: ByteArray) = BuddyPack.importStream(ctx, ByteArrayInputStream(b))

    @Test
    fun `가져오면 바로 서고 같은 이름은 바꿔 넣는다`() {
        assertEquals(listOf("시험떡"), import(pack()))
        assertEquals(listOf("시험떡"), BuddyPack.names(ctx))
        val ch = BuddyPack.current(ctx)
        assertNotNull(ch)
        assertTrue("모르는 동작은 버린다", "모르는동작" !in ch!!.motions)
        assertEquals(setOf("서기", "걷기", "놀람", "짜증", "화남", "포기", "기절"), ch.motions.keys)
        // 같은 이름을 또 가져오면 바꿔 넣는다 (둘이 되지 않는다)
        import(pack())
        assertEquals(listOf("시험떡"), BuddyPack.names(ctx))
        BuddyPack.remove(ctx, "시험떡")
        assertNull(BuddyPack.current(ctx))
        assertTrue(BuddyPack.names(ctx).isEmpty())
    }

    @Test
    fun `클로디는 가져온 캐릭터가 없을 때만 선다`() {
        assertNull("팩이 없으면 클로디", BuddyPack.active(ctx))
        BuddyPack.setActive(ctx, "없는 이름")
        assertNull(BuddyPack.active(ctx))
        BuddyPack.setActive(ctx, null)                          // 클로디로 저장돼 있음
        import(pack("나떡"))
        assertEquals("가져오면 바로 그 캐릭터", "나떡", BuddyPack.current(ctx)!!.name)
        import(pack("가떡"))
        assertEquals("고른 것이 없으면 첫 캐릭터", "가떡", BuddyPack.active(ctx))
        BuddyPack.setActive(ctx, "나떡")
        assertEquals("고른 것이 있으면 그것", "나떡", BuddyPack.active(ctx))
        import(pack("다떡"))
        assertEquals("다른 것을 가져와도 안 바뀐다", "나떡", BuddyPack.active(ctx))
        BuddyPack.setActive(ctx, "없는 이름")
        assertEquals("이름이 사라졌으면 첫 캐릭터", "가떡", BuddyPack.current(ctx)!!.name)
        BuddyPack.setActive(ctx, "나떡")
        BuddyPack.remove(ctx, "나떡")
        assertEquals("고른 것을 빼면 첫 캐릭터", "가떡", BuddyPack.current(ctx)!!.name)
        BuddyPack.setActive(ctx, null)
        val m = Mascot()
        BuddyPack.sync(ctx, m, Snapshot.EMPTY)
        assertEquals("그리는 쪽에도 클로디가 안 선다", "가떡", m.buddy!!.character.name)
        BuddyPack.remove(ctx, "가떡")
        BuddyPack.remove(ctx, "다떡")
        assertNull("마지막 팩을 빼면 클로디", BuddyPack.current(ctx))
        BuddyPack.sync(ctx, m, Snapshot.EMPTY)
        assertNull(m.buddy)
    }

    @Test
    fun `이상한 파일은 통째로 거절하고 아무것도 안 남긴다`() {
        fun bad(b: ByteArray, why: String) {
            try {
                import(b)
                fail("들어가면 안 된다: $why")
            } catch (e: BuddyPack.PackError) {
                // 바라던 것
            }
            assertTrue(why, BuddyPack.names(ctx).isEmpty())
            assertTrue(why, (BuddyPack.root(ctx).listFiles() ?: emptyArray()).none { it.name.startsWith("_") })
        }
        bad(pack(extra = listOf("../밖.webp" to ByteArray(4))), "경로 탈출")
        bad(pack(extra = listOf("c0/a.exe" to ByteArray(4))), "그림 아닌 파일")
        bad(pack(manifestName = "팩.json"), "PC 끼리 쓰는 캐릭터팩")
        bad("zip 아님".toByteArray(), "zip 아님")
    }

    private fun buddyMascot(withNew: Boolean = false): Mascot {
        import(pack(withNew = withNew))
        BuddyPack.setActive(ctx, "시험떡")
        val m = Mascot()
        BuddyPack.sync(ctx, m, Snapshot.EMPTY)
        assertNotNull(m.buddy)
        return m
    }

    private fun frame(m: Mascot, c: Canvas) {
        m.step(540f, 1500f, 12f, 1080f, 2340f)
        m.draw(c, 540f, 1500f, 12f, Color.RED, Color.WHITE)
    }

    @Test
    fun `자꾸 누르면 놀람 짜증 화남 포기 기절 차례로 오르고 내려가지 않는다`() {
        val m = buddyMascot()
        val c = Canvas(Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888))
        val seen = ArrayList<String>()
        for (i in 0 until 400) {
            if (i % 3 == 0 && "기절" !in seen) m.press()
            if (i % 3 == 1) m.release()
            frame(m, c)
            val now = m.buddy!!.showing
            if (seen.lastOrNull() != now) seen.add(now)
        }
        val order = listOf("놀람", "짜증", "화남", "포기", "기절")
        assertEquals("단계가 이 차례로만 바뀐다: $seen", order, seen.filter { it in order }.take(5))
    }

    @Test
    fun `한 번 누르면 놀람 그림 하나를 끝까지 틀고 평소로 돌아온다`() {
        val m = buddyMascot()
        val c = Canvas(Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888))
        frame(m, c)
        m.press(); m.release()
        val shown = ArrayList<String>()
        repeat(150) { frame(m, c); shown.add(m.buddy!!.showing) }
        // 놀람 그림(3장 × 200ms = 18프레임) 동안은 다른 그림으로 안 바뀐다
        assertTrue(shown.take(18).all { it == "놀람" })
        assertTrue("평소로 돌아온다: ${shown.last()}", shown.last() !in listOf("놀람", "짜증", "화남", "포기"))
    }

    @Test
    fun `사용량으로 기분을 정한다`() {
        val now = 1_753_800_000_000L
        fun s(five: Float, reset: Long) = Snapshot(Limit("5시간", five, reset), Limit("주간", 10f, now + 9e8.toLong()), now, false)
        assertEquals("여유", BuddyPack.moodOf(s(30f, now + 3_600_000L), now))
        assertEquals("보통", BuddyPack.moodOf(s(60f, now + 3_600_000L), now))
        assertEquals("허둥", BuddyPack.moodOf(s(85f, now + 3_600_000L), now))
        assertEquals("잠", BuddyPack.moodOf(s(100f, now + 3_600_000L), now))
        assertTrue(BuddyPack.moodOf(s(100f, now - 60_000L), now).startsWith("풀림"))
        assertEquals("여유", BuddyPack.moodOf(s(100f, now - 3_600_000L), now))   // 오래전에 풀린 것 (새 창은 0%)
    }

    @Test
    fun `허둥은 5시간만 보고 잠은 주간 한도도 본다`() {
        val now = 1_753_800_000_000L
        fun s(five: Float, week: Float) =
            Snapshot(Limit("5시간", five, now + 3_600_000L), Limit("주간", week, now + 9e8.toLong()), now, false)
        assertEquals("여유", BuddyPack.moodOf(s(14f, 94f), now))
        assertEquals("허둥", BuddyPack.moodOf(s(85f, 10f), now))
        assertEquals("잠", BuddyPack.moodOf(s(14f, 100f), now))
    }

    @Test
    fun `캐릭터 미리보기 그림을 남긴다`() {
        val m = buddyMascot()
        m.onHatch = {}
        val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        val snap = Snapshot(Limit("5시간", 37f, null), Limit("주간", 62f, null), 0L, false)
        WallpaperArt.render(ctx, Canvas(bmp), snap, 1_753_800_000_000L, Look.DEFAULT, m)
        save(bmp, "캐릭터_서기.png")
        repeat(60) { if (it % 2 == 0) m.press() else m.release(); WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        repeat(40) { WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        save(bmp, "캐릭터_기절_알.png")
        assertTrue("기절시키면 캐릭터일 때도 알이 나온다", m.hasEgg)
        save(WidgetClaudi.bitmap(ctx, 230, 140, WidgetClaudi.State("egg", 1)), "캐릭터_위젯_알.png")
        save(WidgetClaudi.bitmap(ctx, 230, 140, WidgetClaudi.State("idle", 0)), "캐릭터_위젯_평소.png")
    }

    /**
     * PC 에서 만든 진짜 폰용 팩으로 미리보기 (`COOLDOWN_PHONE_PACK=<zip 경로>` 일 때만, 그림은 build 에만 남는다).
     * 캐릭터마다 동작 줄을 한 장에 늘어놓는다: 동작마다 첫·가운데 장면.
     */
    @Test
    fun `진짜 팩 미리보기`() {
        val path = System.getenv("COOLDOWN_PHONE_PACK") ?: return
        val names = BuddyPack.importStream(ctx, File(path).inputStream())
        for ((ci, name) in names.withIndex()) {
            BuddyPack.setActive(ctx, name)
            val ch = BuddyPack.current(ctx)!!
            val list = com.kyijgnes.cooldown.wallpaper.Buddy.MOTIONS.filter { it in ch.motions }
            val cell = 150
            val bmp = Bitmap.createBitmap(cell * 2 * 6, cell * ((list.size + 5) / 6), Bitmap.Config.ARGB_8888)
            val c = Canvas(bmp)
            c.drawColor(Color.rgb(222, 236, 250))
            list.forEachIndexed { i, m ->
                for (k in 0..1) {
                    val x = ((i % 6) * 2 + k) * cell + cell / 2f
                    val y = (i / 6 + 1) * cell - 6f
                    com.kyijgnes.cooldown.wallpaper.Buddy.still(ch, m, c, x, y, cell - 20f, if (k == 0) 0f else 0.5f)
                }
            }
            save(bmp, "실제팩_$ci.png")
            ch.play?.let { realPlay(ch, it, "실제팩_${ci}_차림.png") }
        }
    }

    /** 진짜 팩의 놀이: 그림을 하나도 빠짐없이 펼쳐 보고(창고는 48MB 를 안 넘음), 차림과 단계마다 네 동작을 그린다. */
    private fun realPlay(ch: Buddy.Character, p: com.kyijgnes.cooldown.play.Play, name: String) {
        val layers = p.outfits.values.flatMap { o -> o.stages.values + o.motions.let { listOf(it) } }
        val clips = (p.roles.values + p.items.values.flatMap { it.roles.values } + p.outfits.values.flatMap { it.roles.values } +
            p.outfits.values.flatMap { o -> o.bites.flatMap { listOf(it.tap, it.then) } } + layers.flatMap { it.values } +
            ch.motions.values).flatten().distinctBy { it.file.path }
        var peak = 0L
        var most = 0L
        for (c in clips) {
            val bmp = Buddy.Sheets.get(c.file)
            assertNotNull("${c.file}", bmp)
            most = maxOf(most, bmp!!.byteCount.toLong())
            peak = maxOf(peak, Buddy.Sheets.bytes)
        }
        assertTrue("$peak", peak <= Buddy.Sheets.MAX_BYTES)
        val rows = listOf("" to "") + p.outfits.values.flatMap { o -> (listOf("") + o.stages.keys).map { o.name to it } }
        val show = listOf("서기", "놀람", "걷기", "끌림", "잠", "축하")
        val cell = 150
        val bmp = Bitmap.createBitmap(cell * 2 * show.size, cell * 2 * rows.size, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(Color.rgb(222, 236, 250))
        rows.forEachIndexed { y, (outfit, stage) ->
            val b = Buddy(ch)
            b.wear(outfit, stage)
            show.forEachIndexed { x, m ->
                b.update(m, x, x * 300)
                b.draw(c, cell * (2 * x + 1f), cell * 2 * (y + 1) - 8f, 110f, 1, x * 300 + 8)
            }
        }
        save(bmp, name)
        println("놀이 그림 ${clips.size}개 · 가장 큰 한 장 ${most / 1048576f}MB · 창고 최고 ${peak / 1048576f}MB · 큰 그림 ${p.tallest}배")
    }

    // ---------------------------------------------------------------- 손가락 놀이 · 인사 · 먹기 (12-02, 설계 8절 캐A)

    private fun steps(m: Mascot, c: Canvas, n: Int, each: (Int) -> Unit = {}): List<String> {
        val seen = ArrayList<String>()
        repeat(n) { i ->
            each(i)
            frame(m, c)
            val now = m.buddy!!.showing
            if (seen.lastOrNull() != now) seen.add(now)
        }
        return seen
    }

    private fun canvas() = Canvas(Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888))

    /** 옛 팩(새 동작 없음)과 새 팩 둘 다로 같은 놀이가 되는지 본다. */
    private fun bothPacks(test: (Mascot, Canvas) -> Unit) {
        for (withNew in listOf(false, true)) {
            clean()
            val m = buddyMascot(withNew)
            assertEquals("옛 팩 판정", !withNew, BuddyPack.lacksNewMotions(m.buddy!!.character))
            test(m, canvas())
        }
    }

    /** 손에 매단 채 초에 7~8번씩 방향을 바꾸며 흔든다. 기절해서 떨어지면 손을 놓은 것으로 본다. */
    private fun shakeHeld(m: Mascot, c: Canvas, n: Int): List<String> {
        frame(m, c)
        assertTrue(m.dragStart())
        return steps(m, c, n) { if (m.phoneDebug().dragging) { m.dragTo(540f, 1300f); if (it % 4 == 0) m.shake(1) } }
    }

    @Test
    fun `끌며 흔들면 어질 헤롱 기절 차례로 오르고 알이 나온다`() = bothPacks { m, c ->
        m.onHatch = {}
        val seen = shakeHeld(m, c, 260)
        val order = listOf("끌림", "어질", "헤롱", "기절")
        assertEquals("$seen", order, seen.take(4))
        assertTrue("흔들어 기절해도 공룡알", m.hasEgg)
        assertEquals("손에서 떨어져 바닥에", 0f, m.phoneDebug().y, 0.001f)
    }

    @Test
    fun `끌지 않을 때는 흔들어도 안 어지럽고 멈추면 식는다`() {
        val m = buddyMascot()
        val c = canvas()
        frame(m, c)
        m.shake(20)
        assertEquals(0f, m.phoneDebug().dizzy, 0f)
        m.dragStart()
        steps(m, c, 3) { m.dragTo(640f, 1300f) }
        m.shake(24)
        assertEquals("헤롱", steps(m, c, 5).last())
        assertTrue("매달린 채 멈추면 한 단계씩 내려온다", steps(m, c, 600).containsAll(listOf("헤롱", "어질", "끌림")))
        m.shake(24)
        m.dragEnd(4000f, -2500f)
        val seen = steps(m, c, 95)
        assertTrue("어지러우면 던져도 그냥 떨어진다: $seen", "날아감" !in seen && "헤롱" in seen)
        assertEquals("놓으면 3초 안에 깬다", 0f, m.phoneDebug().dizzy, 0.001f)
        steps(m, c, 400)
        assertEquals("제자리로", 0f, m.phoneDebug().x, 0.001f)
    }

    @Test
    fun `자는 캐릭터도 끌며 흔들면 어지럽고 놓으면 다시 잔다`() {
        val m = buddyMascot()
        m.mood = "잠"; m.moodAt = Long.MAX_VALUE / 2
        val c = canvas()
        steps(m, c, 10)
        assertEquals("잠", m.buddy!!.showing)
        m.dragStart()
        m.shake(12)
        assertEquals("어질", steps(m, c, 3) { m.dragTo(560f, 1400f) }.last())
        m.dragEnd(0f, 0f)
        assertEquals("잠", steps(m, c, 300).last())
    }

    /** 캐릭터도 알을 깨면 공룡이 되어 판을 부르고, 판이 닫히면 캐릭터로 돌아온다 (12-18 사용자). */
    @Test
    fun `캐릭터 알을 깨면 공룡이 판을 부르고 닫으면 캐릭터로 돌아온다`() = bothPacks { m, c ->
        var opened = 0
        m.onHatch = { opened++ }
        shakeHeld(m, c, 260)
        assertTrue(m.hasEgg)
        repeat(com.kyijgnes.cooldown.dino.DinoSpec.EGG_CRACKS.size + 1) { m.crackEgg(); steps(m, c, 4) }
        steps(m, c, 60)
        assertEquals("판은 한 번 부른다", 1, opened)
        assertTrue("알에서 깬 공룡이 캐릭터 자리에", m.dino && !m.hasEgg)
        m.unmorph()
        val back = steps(m, c, 90)
        assertTrue("닫으면 캐릭터로: $back", !m.dino && back.isNotEmpty())
    }

    @Test
    fun `끌어서 세게 던지면 날아감 뒤 꽈당 살살 던지면 헉헉`() = bothPacks { m, c ->
        frame(m, c)
        assertTrue(m.dragStart())
        val held = steps(m, c, 10) { m.dragTo(700f, 1300f) }
        assertEquals(listOf("끌림"), held)
        assertTrue("손끝을 따라온다: ${m.phoneDebug()}", m.phoneDebug().x > 5f && m.phoneDebug().y < -5f)
        m.dragEnd(4000f, -2500f)
        val hard = steps(m, c, 400)
        assertTrue("세게: $hard", hard.indexOf("날아감") in 0 until hard.indexOf("꽈당"))
        steps(m, c, 600)
        assertEquals("제자리로 걸어 돌아옴", 0f, m.phoneDebug().x, 0.001f)

        assertTrue(m.dragStart())
        steps(m, c, 5) { m.dragTo(600f, 1580f) }
        m.dragEnd(700f, 0f)
        val soft = steps(m, c, 300)
        assertTrue("살살: $soft", "날아감" in soft && "헉헉" in soft && "꽈당" !in soft)
    }

    /** 누운 그림은 선 그림보다 훨씬 넓다. 벽 옆에 떨어져도 반이 잘리지 않고 다 보인다 (12-28 실기). */
    @Test
    fun `벽 옆에 뻗은 넓은 그림이 칸 밖으로 안 잘린다`() {
        import(pack(withNew = true, wide = mapOf("꽈당" to 160)))
        BuddyPack.setActive(ctx, "시험떡")
        val c = canvas()
        val half = 13f * 160 / 60 / 2                  // 칸
        for (side in listOf(-1, 1)) {
            val m = Mascot()
            BuddyPack.sync(ctx, m, Snapshot.EMPTY)
            frame(m, c)
            var lain = 0
            var deep = false
            for (go in 0 until 6) {
                assertTrue(m.dragStart())
                steps(m, c, 5) { m.dragTo(540f + side * 480f, 1300f) }
                m.dragEnd(0f, 1500f + 300f * go)     // 벽 옆에서 아래로 세게
                lain = 0
                repeat(700) {
                    frame(m, c)
                    if (m.buddy!!.showing == "꽈당") lain++ else lain = 0
                    if (lain > 0 && kotlin.math.abs(m.phoneDebug().x) + half > 45f) deep = true
                    if (lain > 12) assertTrue("${m.bodyAt()[0]}", kotlin.math.abs(m.bodyAt()[0]) + half <= 45.01f)
                }
                assertEquals("제자리로 다 돌아온다", 0f, m.bodyAt()[0], 0.001f)
            }
            assertTrue("벽 옆에 뻗은 적이 있어야 시험이 된다", deep)
        }
    }

    /** 끌려가 뻗은 자리 옆에 낳은 알이 캐릭터가 돌아올 제자리를 덮었다 (12-28 실기). */
    @Test
    fun `옆으로 끌려가 뻗어도 알이 제자리로 돌아온 캐릭터를 안 가린다`() {
        for (x in listOf(20f, 200f, 380f, 470f, 540f, 640f, 760f, 900f, 1060f)) {
            clean()
            val m = buddyMascot(withNew = true)
            m.onHatch = {}
            val c = canvas()
            frame(m, c)
            assertTrue(m.dragStart())
            var n = 0
            while (!m.hasEgg && n++ < 600) {
                if (m.phoneDebug().dragging) { m.dragTo(x, 1300f); if (n % 4 == 0) m.shake(1) }
                frame(m, c)
            }
            assertTrue(m.hasEgg)
            val body = m.bodyAt()[0]
            steps(m, c, 20)                            // 다 굴러 나왔다
            val seen = (-450..450).map { it / 10f }.filter { m.hitsEgg(540f, 1500f, 12f, 540f + it * 12f, 1500f + 3 * 12f) }
            val at = (seen.first() + seen.last()) / 2
            assertTrue("$x: 뻗은 자리 $body · 알 $at", kotlin.math.abs(at - body) >= 12.5f && kotlin.math.abs(at) >= 12.5f)
            assertTrue("$x: 화면 안 $at", kotlin.math.abs(at) <= 40f)
        }
    }

    @Test
    fun `느리게 놓으면 떨어져 튄 뒤 제자리로`() {
        val m = buddyMascot()
        val c = canvas()
        frame(m, c)
        m.dragStart()
        steps(m, c, 5) { m.dragTo(620f, 1450f) }
        m.dragEnd(10f, 10f)
        val seen = steps(m, c, 400)
        assertTrue("$seen", "날아감" !in seen && "꽈당" !in seen && "헉헉" !in seen)
        assertEquals(0f, m.phoneDebug().x, 0.001f)
        assertEquals(0f, m.phoneDebug().y, 0.001f)
    }

    @Test
    fun `쓸면 간지럼 두 번 톡은 깡충 충전은 먹기 화면 켜짐은 인사`() = bothPacks { m, c ->
        frame(m, c)
        m.rub()
        assertEquals("간지럼", steps(m, c, 5).first())
        steps(m, c, 150)
        m.press(); m.release(); m.doubleTap()
        assertEquals("깡충", steps(m, c, 3).last())
        steps(m, c, 150)
        m.feed()
        assertEquals("먹기", steps(m, c, 3).first())
        steps(m, c, 150)
        m.rest(); m.greet()
        assertEquals("인사", steps(m, c, 3).first())
    }

    @Test
    fun `진동과 놀이 기록은 밖으로 알린다`() {
        val m = buddyMascot()
        val c = canvas()
        val buzz = ArrayList<Haptic.Kind>()
        val plays = LinkedHashSet<String>()
        m.onHaptic = { buzz.add(it) }
        m.onPlay = { plays.add(it); BuddyPack.markPlayed(ctx, it) }
        m.onHatch = {}
        frame(m, c)
        m.press(); m.release()
        assertEquals(Haptic.Kind.TICK, buzz.last())
        m.doubleTap()
        assertEquals(Haptic.Kind.CLICK, buzz.last())
        steps(m, c, 60)
        m.dragStart(); m.dragTo(700f, 1300f)
        m.dragEnd(4000f, -2500f)
        steps(m, c, 700)
        assertTrue("벽에 쿵은 묵직하게: $buzz", Haptic.Kind.HEAVY in buzz)
        shakeHeld(m, c, 200)
        assertEquals(Haptic.Kind.DOUBLE, buzz.last())
        assertEquals(setOf("톡", "두 번 톡", "끌기", "던지기"), plays)
        assertEquals(plays, BuddyPack.played(ctx))
        assertTrue("또 해도 처음이 아니다", !BuddyPack.markPlayed(ctx, "톡"))
        // 칩 보여 주기는 기록을 안 남기고 진동도 안 낸다
        m.rest()
        val before = buzz.size
        for (p in BuddyPack.PLAYS) { m.demo(p); steps(m, c, 150) }
        assertEquals("$buzz", before, buzz.size)
        assertEquals(setOf("톡", "두 번 톡", "끌기", "던지기"), BuddyPack.played(ctx))
        assertTrue("진동 스위치는 기본 끔", !Haptic.enabled(ctx))
    }

    @Test
    fun `칩을 누르면 그 동작을 한 번 보여 준다`() {
        val m = buddyMascot(withNew = true)
        val c = canvas()
        frame(m, c)
        val want = linkedMapOf("쓸기" to "간지럼", "끌기" to "끌림", "던지기" to "날아감",
            "톡" to "놀람", "두 번 톡" to "깡충")
        assertEquals("칩은 다섯", BuddyPack.PLAYS.toSet(), want.keys)
        for ((play, motion) in want) {
            m.demo(play)
            val seen = steps(m, c, 150)
            assertTrue("$play → $seen", motion in seen)
            assertTrue("$play 는 기절까지 안 간다", "기절" !in seen)
        }
    }

    @Test
    fun `옛 팩은 새 동작을 빌린 그림으로 튼다`() {
        val m = buddyMascot()
        val ch = m.buddy!!.character
        for (mo in Buddy.NEW_MOTIONS) assertTrue("$mo 그림이 있다", ch.clips(mo).isNotEmpty())
        assertEquals("헤롱은 기절을 빌린다", ch.motions["기절"], ch.clips("헤롱"))
        assertEquals("PC 가 아는 동작 전부", 33, Buddy.MOTIONS.size)
    }

    @Test
    fun `새 동작 미리보기 그림을 남긴다`() {
        val m = buddyMascot(withNew = true)
        m.onHatch = {}
        val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        val snap = Snapshot(Limit("5시간", 37f, null), Limit("주간", 62f, null), 0L, false)
        fun until(motion: String, each: (Int) -> Unit = {}) {
            for (i in 0 until 400) {
                each(i)
                WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m)
                if (m.buddy!!.showing == motion) return
            }
            fail("$motion 이 안 나옴: ${m.buddy!!.showing}")
        }
        fun shot(name: String) = save(bmp, "캐릭터_$name.png")
        repeat(5) { WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        m.dragStart(); m.shake(12); until("어질") { m.dragTo(760f, 1150f) }; shot("어질")
        m.shake(12); until("헤롱"); shot("헤롱")
        m.rest()
        m.dragStart(); until("끌림") { m.dragTo(760f, 1150f) }; shot("끌림")
        m.dragEnd(-3000f, -1500f); until("날아감"); repeat(3) { WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        shot("날아감")
        m.rest()
        m.rub(); until("간지럼"); shot("간지럼")
        m.rest()
        m.feed(); until("먹기"); shot("먹기")
    }

    private fun save(bmp: Bitmap, name: String) {
        File(out, name).outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
}
