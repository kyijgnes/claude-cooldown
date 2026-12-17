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
                     manifestName: String = "폰팩.json", withNew: Boolean = false): ByteArray {
        val files = ArrayList<Pair<String, ByteArray>>()
        val table = JSONObject()
        var k = 0
        for ((m, spec) in if (withNew) motions + newMotions else motions) {
            val (n, color) = spec
            val pic = "c0/%016x.webp".format(++k)
            files.add(pic to sheet(n, color))
            table.put(m, JSONArray().put(JSONObject().put("그림", pic).put("폭", 40).put("높이", 60).put("열", 4)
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
    fun `가져오면 고를 수 있고 고르기 전에는 클로디`() {
        assertEquals(listOf("시험떡"), import(pack()))
        assertEquals(listOf("시험떡"), BuddyPack.names(ctx))
        assertNull(BuddyPack.current(ctx))           // 가져와도 저절로 안 바뀐다 (PC 와 같다)
        BuddyPack.setActive(ctx, "시험떡")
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
        }
    }

    // ---------------------------------------------------------------- 폰 몸짓 (12-02, 설계 8절 캐A)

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

    @Test
    fun `기울기 세 단계 - 작게는 무반응 살짝은 기우뚱 많이는 미끄러져 벽에 꽈당`() = bothPacks { m, c ->
        steps(m, c, 30) { m.tilt(-1f, 9.8f, 0f) }                 // 6° 손떨림
        assertEquals(0f, m.phoneDebug().lean, 0.001f)
        steps(m, c, 30) { m.tilt(-2.5f, 9.4f, 0f) }               // 15° 기우뚱 (오른쪽이 낮다 → 머리는 왼쪽으로 버팀)
        assertTrue("기우뚱: ${m.phoneDebug()}", m.phoneDebug().lean < -0.2f)
        assertEquals("기우뚱은 안 밀린다", 0f, m.phoneDebug().x, 0.001f)
        val slid = steps(m, c, 200) { m.tilt(-6f, 7.5f, 0f) }      // 39° 미끄러짐
        assertTrue("미끄러짐 → 벽에 꽈당: $slid", slid.indexOf("허우적") in 0 until slid.indexOf("꽈당"))
        assertTrue("오른쪽 끝까지: ${m.phoneDebug()}", m.phoneDebug().x > 30f)
        val back = steps(m, c, 400) { m.tilt(0f, 9.8f, 0f) }       // 바로 세우면 걸어서 돌아온다
        assertTrue("걸어 돌아옴: $back", "걷기" in back)
        assertEquals(0f, m.phoneDebug().x, 0.001f)
    }

    @Test
    fun `눕힌 폰은 기울어도 무반응`() {
        val m = buddyMascot()
        val c = canvas()
        steps(m, c, 120) { m.tilt(-3f, 0.5f, 9.3f) }               // 책상 위 (살짝 기운 책상)
        assertEquals(0f, m.phoneDebug().lean, 0.001f)
        assertEquals(0f, m.phoneDebug().x, 0.001f)
    }

    @Test
    fun `흔들면 어질 헤롱 기절 차례로 오르고 알이 나온다`() = bothPacks { m, c ->
        m.onHatch = {}
        val seen = steps(m, c, 200) { if (it % 3 == 0 && !m.debug().fainted && !m.hasEgg) m.shake(1.5f) }
        val order = listOf("어질", "헤롱", "기절")
        assertEquals("$seen", order, seen.filter { it in order }.take(3))
        assertTrue("흔들어 기절해도 공룡알", m.hasEgg)
    }

    /** 캐릭터도 알을 깨면 공룡이 되어 판을 부르고, 판이 닫히면 캐릭터로 돌아온다 (12-18 사용자). */
    @Test
    fun `캐릭터 알을 깨면 공룡이 판을 부르고 닫으면 캐릭터로 돌아온다`() = bothPacks { m, c ->
        var opened = 0
        m.onHatch = { opened++ }
        steps(m, c, 200) { if (it % 3 == 0 && !m.debug().fainted && !m.hasEgg) m.shake(1.5f) }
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
    fun `잠금화면은 헤롱까지만 간다`() {
        val m = buddyMascot()
        m.onHatch = {}
        val c = canvas()
        val seen = steps(m, c, 200) { if (it % 2 == 0) m.shake(2.5f, allowFaint = false) }
        assertTrue("$seen", "헤롱" in seen && "기절" !in seen)
        assertTrue(!m.hasEgg)
    }

    @Test
    fun `멈추면 3초에 걸쳐 식는다`() {
        val m = buddyMascot()
        val c = canvas()
        repeat(4) { m.shake(2f); frame(m, c) }
        assertTrue("${m.phoneDebug()}", m.phoneDebug().dizzy > 1f)
        steps(m, c, 95)
        assertEquals(0f, m.phoneDebug().dizzy, 0.001f)
    }

    @Test
    fun `자는 중에 흔들면 깼다가 다시 잔다`() {
        val m = buddyMascot()
        m.mood = "잠"; m.moodAt = Long.MAX_VALUE / 2
        val c = canvas()
        steps(m, c, 10)
        assertEquals("잠", m.buddy!!.showing)
        m.shake(2f)
        val seen = steps(m, c, 200)
        assertEquals("$seen", listOf("깸", "잠"), seen.take(2))
        assertEquals("흔들기가 쌓이지 않는다", 0f, m.phoneDebug().dizzy, 0.001f)
        steps(m, c, 60) { m.tilt(-6f, 7.5f, 0f) }
        assertEquals("자는 중엔 안 미끄러진다", 0f, m.phoneDebug().x, 0.001f)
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
    fun `거꾸로 들면 허우적 바로 하면 헉헉`() {
        val m = buddyMascot()
        val c = canvas()
        val early = steps(m, c, 20) { m.tilt(0f, -9.8f, 0f) }
        assertTrue("1초 안엔 아직: $early", "허우적" !in early)
        val up = steps(m, c, 30) { m.tilt(0f, -9.8f, 0f) }
        assertTrue("$up", "허우적" in up)
        val back = steps(m, c, 30) { m.tilt(0f, 9.8f, 0f) }
        assertEquals("헉헉", back.first())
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
        steps(m, c, 200) { m.tilt(-6f, 7.5f, 0f) }
        steps(m, c, 3) { m.tilt(6f, 7.5f, 0f) }
        assertEquals("벽에 쿵은 묵직하게 한 번", 1, buzz.count { it == Haptic.Kind.HEAVY })
        steps(m, c, 300) { m.tilt(0f, 9.8f, 0f) }
        steps(m, c, 200) { if (it % 3 == 0 && !m.debug().fainted && !m.hasEgg) m.shake(2f) }
        assertEquals(Haptic.Kind.DOUBLE, buzz.last())
        assertEquals(setOf("톡", "두 번 톡", "기울이기", "흔들기"), plays)
        assertEquals(plays, BuddyPack.played(ctx))
        assertTrue("또 해도 처음이 아니다", !BuddyPack.markPlayed(ctx, "톡"))
        // 칩 보여 주기는 기록을 안 남기고 진동도 안 낸다
        m.rest()
        val before = buzz.size
        for (p in BuddyPack.PLAYS) { m.demo(p); steps(m, c, 150) }
        assertEquals("$buzz", before, buzz.size)
        assertEquals(setOf("톡", "두 번 톡", "기울이기", "흔들기"), BuddyPack.played(ctx))
        assertTrue("진동 스위치는 기본 끔", !Haptic.enabled(ctx))
        assertTrue("폰 움직임 스위치는 기본 켬", com.kyijgnes.cooldown.sense.PhoneSense.enabled(ctx))
    }

    @Test
    fun `칩을 누르면 그 동작을 한 번 보여 준다`() {
        val m = buddyMascot(withNew = true)
        val c = canvas()
        frame(m, c)
        val want = linkedMapOf("쓸기" to "간지럼", "끌기" to "끌림", "던지기" to "날아감", "흔들기" to "헤롱",
            "거꾸로" to "허우적", "두 번 톡" to "깡충")
        for ((play, motion) in want) {
            m.demo(play)
            val seen = steps(m, c, 150)
            assertTrue("$play → $seen", motion in seen)
            assertTrue("$play 는 기절까지 안 간다", "기절" !in seen)
        }
        m.demo("기울이기")
        steps(m, c, 20)
        assertTrue(m.phoneDebug().lean != 0f)
    }

    @Test
    fun `옛 팩은 새 동작을 빌린 그림으로 튼다`() {
        val m = buddyMascot()
        val ch = m.buddy!!.character
        for (mo in Buddy.NEW_MOTIONS) assertTrue("$mo 그림이 있다", ch.clips(mo).isNotEmpty())
        assertEquals("헤롱은 기절을 빌린다", ch.motions["기절"], ch.clips("헤롱"))
        assertEquals(27, Buddy.MOTIONS.size)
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
        repeat(20) { m.tilt(-2.8f, 9.3f, 0f); WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        assertTrue(m.phoneDebug().lean < -0.2f)
        shot("기우뚱")
        until("허우적") { m.tilt(-6f, 7.5f, 0f) }; repeat(6) { m.tilt(-6f, 7.5f, 0f); WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        shot("미끄러짐")
        until("꽈당") { m.tilt(-6f, 7.5f, 0f) }; shot("꽈당")
        m.tilt(0f, 9.8f, 0f); m.rest()
        until("어질") { if (it == 0) m.shake(1.5f) }; shot("어질")
        until("헤롱") { if (it % 3 == 0) m.shake(1.5f) }; shot("헤롱")
        m.rest()
        m.dragStart(); until("끌림") { m.dragTo(760f, 1150f) }; shot("끌림")
        m.dragEnd(-3000f, -1500f); until("날아감"); repeat(3) { WallpaperArt.render(ctx, Canvas(bmp), snap, 0L, Look.DEFAULT, m) }
        shot("날아감")
        m.rest()
        m.rub(); until("간지럼"); shot("간지럼")
        m.rest()
        m.feed(); until("먹기"); shot("먹기")
    }

    @Test
    fun `입력이 없으면 바로 든 폰의 기울기를 받아도 예전과 똑같이 움직인다`() {
        val a = buddyMascot()
        val b = Mascot().also { BuddyPack.sync(ctx, it, Snapshot.EMPTY) }
        val ca = Bitmap.createBitmap(540, 1170, Bitmap.Config.ARGB_8888)
        val cb = Bitmap.createBitmap(540, 1170, Bitmap.Config.ARGB_8888)
        for (i in 0 until 900) {
            b.tilt(-0.8f, 9.8f, 0.3f)                                 // 손떨림 5° · 아무 몸짓 없음
            a.step(270f, 750f, 6f, 540f, 1170f); a.draw(Canvas(ca), 270f, 750f, 6f, Color.RED, Color.WHITE)
            b.step(270f, 750f, 6f, 540f, 1170f); b.draw(Canvas(cb), 270f, 750f, 6f, Color.RED, Color.WHITE)
            assertEquals("프레임 $i", a.buddyMotion(), b.buddyMotion())
        }
        assertTrue(ca.sameAs(cb))
    }

    private fun save(bmp: Bitmap, name: String) {
        File(out, name).outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
}
