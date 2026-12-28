package com.kyijgnes.cooldown.play

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import com.kyijgnes.cooldown.BuddyPack
import com.kyijgnes.cooldown.Snapshot
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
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

/** 놀이 칸이 든 폰팩 가져오기 · 차림 표 · 보는 쪽과 크기와 빠르기 · 미리 펼치기와 놓기 · 적어 두는 것. 그림은 여기서 만든 색 네모다. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class PlayDataTest {
    private val ctx get() = RuntimeEnvironment.getApplication()

    @Before
    fun clean() {
        BuddyPack.root(ctx).deleteRecursively()
        BuddyPack.setActive(ctx, null)
        ctx.getSharedPreferences("play", 0).edit().clear().commit()
    }

    private fun png(w: Int, h: Int, paint: (Canvas) -> Unit = { it.drawColor(Color.RED) }): ByteArray {
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        paint(Canvas(bmp))
        return ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
    }

    private fun copy(o: JSONObject) = JSONObject(o.toString())

    private fun pics(v: Any?, out: MutableSet<String> = LinkedHashSet()): Set<String> {
        when (v) {
            is JSONObject -> for (k in v.keys()) v.get(k).let { if (k == "그림" && it is String) out.add(it) else pics(it, out) }
            is JSONArray -> for (i in 0 until v.length()) pics(v.get(i), out)
        }
        return out
    }

    /** 공통 사례의 놀이 자료를 진짜 폰팩으로 묶는다 (그림은 한 점짜리). */
    private fun zip(vararg chars: JSONObject, without: Set<String> = emptySet()): ByteArray {
        val bytes = ByteArrayOutputStream()
        val dot = png(1, 1)
        ZipOutputStream(bytes).use { z ->
            fun put(name: String, b: ByteArray) { z.putNextEntry(ZipEntry(name)); z.write(b); z.closeEntry() }
            put("폰팩.json", JSONObject().put("형식", 1).put("캐릭터", JSONArray(chars.toList())).toString().toByteArray())
            for (p in chars.flatMap { pics(it) }.toSet() - without) put(p, dot)
        }
        return bytes.toByteArray()
    }

    private fun character(name: String = "시험떡") = copy(PlayRulesTest.character("놀이")).put("이름", name).put("폴더", "c0")

    private fun import(b: ByteArray): Buddy.Character {
        BuddyPack.importStream(ctx, ByteArrayInputStream(b))
        return BuddyPack.current(ctx)!!
    }

    // ---------------------------------------------------------------- 가져오기
    @Test
    fun `놀이 칸이 든 팩을 가져오면 그림까지 다 들어온다`() {
        val src = character()
        val ch = import(zip(src))
        val p = ch.play!!
        val raw = src.getJSONObject("놀이")
        assertEquals(raw.getJSONObject("물건").keys().asSequence().toList(), p.items.keys.toList())
        assertEquals(raw.getJSONObject("차림").keys().asSequence().toList(), p.outfits.keys.toList())
        assertEquals(raw.getJSONArray("조합").length(), p.combos.size)
        assertEquals(listOf("1", "2", "먹음"), p.outfits.getValue("겹빵").stages.keys.toList())
        assertTrue(p.outfits.getValue("우비").ownEat && !p.outfits.getValue("곰").ownEat)
        assertEquals(2, p.wardrobe!!.spots.size)
        assertEquals(140, p.wardrobe!!.openHeight)
        assertEquals(2, p.wardrobe!!.drawer!!.cells.size)
        assertEquals(1, p.rain!!.lines.size)
        assertEquals(1, p.rain!!.pools.size)
        assertNotNull(p.rain!!.drops)
        assertTrue(p.tryout)
        assertEquals("차림의 큰 그림", 2.4f, p.tallest, 0.001f)
        val dir = BuddyPack.root(ctx).listFiles()!!.single()
        assertEquals("쓰는 그림이 다 있다", pics(src).map { File(it).name }.toSet() + "캐릭터.json", dir.list()!!.toSet())
        assertTrue(p.items.values.all { it.image.file.isFile } && p.wardrobe!!.drawer!!.image.file.isFile)
        // 사례 하나: 가져온 자료로도 규칙이 돈다
        val sc = PlayRules.decide(State(spot = "바닥"), Act("줌", "사과"), p, Dice.of(kotlin.random.Random(1)))
        assertEquals("먹음", sc.result)
        assertTrue(p.stepClip(sc.steps[0])!!.file.isFile)
    }

    @Test
    fun `놀이 칸이 없으면 전과 같다`() {
        val plain = character().apply { remove("놀이") }
        val ch = import(zip(plain))
        assertNull(ch.play)
        assertEquals(Buddy.Clip.file(plain.getJSONObject("동작").getJSONArray("서기").getJSONObject(0), File(".")).name,
            ch.clips("서기")[0].file.name)
        val b = Buddy(ch)
        b.wear("곰", "1")
        assertEquals("놀이가 없으면 입지도 않는다", "", b.outfit)
    }

    @Test
    fun `깨진 놀이 칸이면 그 캐릭터만 놀이 없이 가져온다`() {
        fun broken(why: String, without: (JSONObject) -> Set<String> = { emptySet() }, spoil: (JSONObject) -> Unit = {}) {
            clean()
            val bad = character("가떡")
            val lost = without(copy(bad.getJSONObject("놀이")))
            spoil(bad.getJSONObject("놀이"))
            val good = copy(PlayRulesTest.character("놀이 짝")).put("이름", "나떡").put("폴더", "c1")
            // 두 번째 캐릭터의 그림은 c1 폴더에
            val moved = JSONObject(good.toString().replace("c0\\/", "c1\\/"))
            assertEquals(why, listOf("가떡", "나떡"), BuddyPack.importStream(ctx, ByteArrayInputStream(zip(bad, moved, without = lost))))
            val ch = BuddyPack.current(ctx)!!
            assertEquals(why, "가떡", ch.name)
            assertNull(why, ch.play)
            assertTrue(why, ch.clips("서기")[0].file.isFile)
            BuddyPack.setActive(ctx, "나떡")
            assertNotNull("$why · 옆 캐릭터의 놀이는 산다", BuddyPack.current(ctx)!!.play)
        }
        fun first(o: JSONObject, key: String) = o.getJSONObject(key).let { it.getJSONObject(it.keys().next()) }
        broken("물건이 목록이 아님") { it.put("물건", JSONArray()) }
        broken("물건이 하나도 없음") { it.put("물건", JSONObject()) }
        broken("키가 글자") { first(it, "물건").put("키", "크다") }
        broken("모르는 형식 번호") { it.put("형식", 2) }
        broken("차림 동작이 빔") { first(it, "차림").put("동작", JSONObject()) }
        broken("그림 크기가 안 맞음") { first(it, "물건").getJSONObject("그림").put("폭", 9) }
        broken("장면 칸 수가 안 맞음") { o ->
            first(o, "차림").getJSONObject("동작").getJSONArray("서기").getJSONObject(0).put("ms", JSONArray(listOf(100, 100)))
        }
        broken("남의 폴더 그림", without = { setOf("../캐릭터.json") }) { first(it, "물건").getJSONObject("그림").put("그림", "../캐릭터.json") }
        broken("옷장 자리가 이상함") { it.getJSONObject("옷장").getJSONObject("자리").put("왕관", JSONArray(listOf(1, 2))) }
        broken("그림 파일이 빠짐", without = { setOf(it.getJSONObject("옷장").getJSONObject("열림").getString("그림")) })
    }

    @Test
    fun `모르는 낱말은 그 성질과 그 조합만 버린다`() {
        val src = character()
        val play = src.getJSONObject("놀이")
        val n = play.getJSONArray("조합").length()
        play.getJSONObject("물건").getJSONObject("사과").getJSONArray("성질").put("새 성질")
        play.getJSONArray("조합").getJSONObject(0).getJSONObject("상태").put("새 조건", true)
        play.getJSONArray("조합").getJSONObject(1).put("한 일", "새 한 일")
        play.put("새 칸", 1)
        val p = import(zip(src)).play!!
        assertEquals(setOf("먹을 것"), p.items.getValue("사과").props)
        assertEquals(n - 2, p.combos.size)
    }

    // ---------------------------------------------------------------- 차림
    @Test
    fun `차림을 입은 채 어느 동작을 골라도 맨몸 그림이 안 나온다`() {
        for (which in listOf("놀이", "놀이 짝")) {
            val names = PlayRulesTest.cases.getJSONObject("그림 이름")
            val ch = Buddy.Character.parse(PlayRulesTest.character(which), File("없는 폴더"))
            val p = ch.play!!
            fun source(c: Buddy.Clip) = names.getString("c0/${c.file.name}")
            for (o in p.outfits.values) for (stage in listOf("") + o.stages.keys + "모르는 단계") {
                val b = Buddy(ch)
                b.wear(o.name, stage)
                Buddy.MOTIONS.forEachIndexed { i, m ->
                    val got = ch.clips(m, o.name, stage) + listOfNotNull(p.motion(m, o.name, stage), p.clip(m, o.name, "사과", stage)) +
                        PlayWords.ROLE_MOTION.keys.mapNotNull { p.clip(it, o.name, "책", stage) } + listOfNotNull(p.rest(o.name, stage))
                    assertTrue(got.isNotEmpty())
                    for (c in got) assertTrue("${o.name} · $stage · $m → ${source(c)}", source(c).startsWith("차림/${o.name}/"))
                    b.update(m, i, i * 200)
                    assertEquals(m, b.showing)
                }
            }
            // 표에 빈 동작이 있어도 그 표 안에서 빌린다
            val one = mapOf("서기" to listOf(p.outfits.values.first().motions.getValue("서기")[0]))
            for (m in Buddy.MOTIONS) assertEquals(one["서기"], Buddy.find(one, m))
        }
    }

    @Test
    fun `적어 둔 차림이 그리는 쪽마다 입혀진다`() {
        import(zip(character()))
        val app = Mascot()
        val home = Mascot()
        BuddyPack.sync(ctx, app, Snapshot.EMPTY)
        BuddyPack.sync(ctx, home, Snapshot.EMPTY)
        val same = app.buddy
        assertEquals("", app.buddy!!.outfit)
        PlayStore(ctx, "시험떡").setOutfit("겹빵", 400.0)
        PlayStore(ctx, "시험떡").setStage("1")
        for (m in listOf(app, home)) {
            BuddyPack.sync(ctx, m, Snapshot.EMPTY)
            assertEquals("겹빵", m.buddy!!.outfit)
            assertEquals("1", m.buddy!!.stage)
        }
        assertTrue("캐릭터를 새로 세우지 않는다", app.buddy === same)
        PlayStore(ctx, "시험떡").setOutfit("")
        BuddyPack.sync(ctx, app, Snapshot.EMPTY)
        assertEquals("", app.buddy!!.outfit)
    }

    // ---------------------------------------------------------------- 그리기
    private fun file(name: String, w: Int, h: Int, paint: (Canvas) -> Unit): File =
        File(ctx.cacheDir, name).apply { writeBytes(png(w, h, paint)) }

    /** 왼쪽 반은 빨강, 오른쪽 반은 파랑인 그림. */
    private fun halves(name: String) = file(name, 40, 60) { c ->
        c.drawColor(Color.RED)
        c.drawRect(20f, 0f, 40f, 60f, android.graphics.Paint().apply { color = Color.BLUE })
    }

    private fun buddyOf(clip: Buddy.Clip) = Buddy(Buddy.Character("시험떡", true, mapOf("서기" to listOf(clip))))

    @Test
    fun `보는 쪽과 크기대로 그린다`() {
        fun shot(faces: String, size: Float, dir: Int): Bitmap {
            val b = buddyOf(Buddy.Clip(halves("반반.png"), 40, 60, 1, intArrayOf(100), 0, faces, size))
            val bmp = Bitmap.createBitmap(200, 200, Bitmap.Config.ARGB_8888)
            b.update("서기", 0, 0)
            b.draw(Canvas(bmp), 100f, 190f, 60f, dir, 0)
            assertEquals(40f * size, b.widthAt(60f), 0.01f)
            return bmp
        }
        fun left(faces: String, dir: Int) = shot(faces, 1f, dir).getPixel(90, 160)
        assertEquals("안 적혔으면 캐릭터(오른쪽)를 따름", Color.RED, left("", 1))
        assertEquals(Color.BLUE, left("", -1))
        assertEquals("왼쪽을 보는 그림은 거꾸로", Color.BLUE, left("왼쪽", 1))
        assertEquals(Color.RED, left("왼쪽", -1))
        assertEquals("정면은 안 뒤집음", Color.RED, left("정면", 1))
        assertEquals(Color.RED, left("정면", -1))
        assertEquals("키는 60", 0, shot("", 1f, 1).getPixel(90, 120))
        assertTrue("크기 2 면 120", shot("", 2f, 1).getPixel(90, 80) != 0)
    }

    private fun until(why: String, ok: () -> Boolean) {
        val end = System.currentTimeMillis() + 10_000
        while (!ok()) {
            assertTrue(why, System.currentTimeMillis() < end)
            Thread.sleep(5)
        }
    }

    @Test
    fun `놀이 장면은 펼쳐진 뒤에 바뀌고 빠르기대로 넘어간다`() {
        val idle = Buddy.Clip(halves("서기.png"), 40, 60, 1, intArrayOf(100), 0)
        // 두 칸: 초록 330ms, 검정 330ms
        val reel = Buddy.Clip(file("장면.png", 80, 60) { c ->
            c.drawColor(Color.GREEN)
            c.drawRect(40f, 0f, 80f, 60f, android.graphics.Paint().apply { color = Color.BLACK })
        }, 40, 60, 2, intArrayOf(330, 330), 0)
        val b = buddyOf(idle)
        fun color(f: Int): Int {
            val bmp = Bitmap.createBitmap(100, 100, Bitmap.Config.ARGB_8888)
            b.draw(Canvas(bmp), 50f, 90f, 60f, 1, f)
            return bmp.getPixel(40, 60)
        }
        b.update("서기", 0, 0)
        assertEquals(Color.RED, color(0))
        assertFalse("아직 안 펼쳐졌으면 기다린다", b.play(reel, 1))
        assertEquals("그동안 지금 그림", Color.RED, color(1))
        until("일꾼이 펼친다") { Buddy.Sheets.ready(reel.file) }
        assertTrue(b.play(reel, 10, pace = 0.5f))
        b.update("걷기", 1, 11)
        assertTrue("장면이 도는 동안 원래 동작이 안 낀다", b.playing === reel)
        assertEquals(Color.GREEN, color(10 + 15))        // 495ms × 0.5
        assertEquals(Color.BLACK, color(10 + 25))        // 825ms × 0.5
        assertTrue(b.play(reel, 40, pace = 1.5f, once = true))
        assertEquals(Color.BLACK, color(40 + 7))         // 231ms × 1.5
        assertEquals("한 번만이면 끝 장면", Color.BLACK, color(40 + 200))
        b.endPlay()
        b.update("서기", 1, 300)
        assertNull(b.playing)
        assertEquals(Color.RED, color(300))
    }

    @Test
    fun `창고는 48MB 를 안 넘고 숨으면 쓰던 것을 놓는다`() {
        fun big(name: String) = Buddy.Clip(file(name, 1500, 2000) { it.drawColor(Color.RED) }, 1500, 2000, 1, intArrayOf(100), 0)  // 12MB
        val idle = Buddy.Clip(halves("쉼.png"), 40, 60, 1, intArrayOf(100), 0)
        val a = buddyOf(idle)
        val other = buddyOf(idle)
        a.update("서기", 0, 0)
        val c = Canvas(Bitmap.createBitmap(10, 10, Bitmap.Config.ARGB_8888))
        a.draw(c, 5f, 10f, 10f, 1, 0)
        val clips = (0 until 7).map { big("큰 $it.png") }
        var peak = 0L
        for (clip in clips) {
            a.warm(clip)
            until("펼침") { peak = maxOf(peak, Buddy.Sheets.bytes); Buddy.Sheets.ready(clip.file) }
        }
        assertTrue("펼치는 중에도 $peak", peak in 36_000_000L..Buddy.Sheets.MAX_BYTES)
        assertTrue("가장 새것은 남아 있다", clips.last().file.name in Buddy.Sheets.names())
        assertFalse("오래된 것은 버렸다", clips.first().file.name in Buddy.Sheets.names())
        // 다른 화면이 같이 쓰는 그림은 그쪽이 놓을 때까지 산다
        other.warm(clips[6])
        a.draw(c, 5f, 10f, 10f, 1, 1)
        a.letGo()
        val left = Buddy.Sheets.names()
        assertTrue("서기는 남는다: $left", "쉼.png" in left)
        assertEquals("$left", listOf("큰 6.png"), left.filter { it.startsWith("큰") })
        other.letGo()
        assertTrue(Buddy.Sheets.names().none { it.startsWith("큰") })
        assertTrue("${Buddy.Sheets.bytes}", Buddy.Sheets.bytes < 1_000_000)
        // 못 펼치는 그림은 기다리게 하지 않는다
        val bad = Buddy.Clip(File(ctx.cacheDir, "없음.png"), 1, 1, 1, intArrayOf(100), 0)
        a.warm(bad)
        until("없는 그림에서 안 멈춘다") { Buddy.Sheets.ready(bad.file) }
        a.draw(c, 5f, 10f, 10f, 1, 2)
    }

    // ---------------------------------------------------------------- 적어 두는 것
    @Test
    fun `옷은 벽시계로 벗고 캐릭터마다 따로 적는다`() {
        val a = PlayStore(ctx, "가떡")
        val b = PlayStore(ctx, "나떡")
        val t = 1_700_000_000_000L
        val st = a.stamp()
        a.setOutfit("왕관", 300.0, t)
        assertTrue(a.stamp() != st)
        assertEquals("왕관", PlayStore(ctx, "가떡").outfit())
        assertEquals("", b.outfit())
        assertFalse(a.stripDue(t + 299_000))
        assertTrue("화면을 안 봐도 지난 시간을 센다", a.stripDue(t + 300_000))
        a.touched(t + 200_000)
        assertFalse("손대면 처음부터", a.stripDue(t + 499_000))
        a.touched(t + 205_000)
        assertEquals("1/30 이 안 지났으면 안 적는다", 100.0, a.alone(t + 300_000), 0.001)
        assertEquals("시계가 뒤로 가면 0", 0.0, a.alone(t), 0.001)
        a.setStage("1")
        assertEquals("1", a.stage())
        a.setOutfit("곰", 300.0, t)
        assertEquals("갈아입으면 단계는 처음", "", a.stage())
        a.setOutfit("", now = t)
        assertFalse(a.stripDue(t + 9_000_000))
        // 물건이 생기는 때와 차례
        assertNull(a.spawn())
        val s = Spawn(1_700_000_123.5, 2, "사과")
        a.setSpawn(s)
        assertEquals(s, a.spawn())
        assertNull(b.spawn())
        val now = a.stamp()
        a.setNote(PlayStore.LEFT_TURN, "책")
        assertEquals("책", a.note(PlayStore.LEFT_TURN, ""))
        assertEquals("꼴이 다르면 바탕값", 7L, a.note(PlayStore.LEFT_TURN, 7L))
        assertEquals("차례만 바뀐 것은 그리는 쪽을 안 깨운다", now, a.stamp())
    }
}
