package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import com.kyijgnes.cooldown.play.Dice
import com.kyijgnes.cooldown.play.PlayRulesTest
import com.kyijgnes.cooldown.play.PlayStage
import com.kyijgnes.cooldown.play.PlayStore
import com.kyijgnes.cooldown.play.PlayWords
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import com.kyijgnes.cooldown.wallpaper.WallpaperPlay
import com.kyijgnes.cooldown.wallpaper.WallpaperReactions
import com.kyijgnes.cooldown.widget.WidgetClaudi
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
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
 * 홈 배경화면의 톡 놀이와 잠금화면·꾸미기 미리보기의 차림 (`docs/모바일 놀기 설계.md` 7.3·7.4·13절 G).
 * 배경화면이 부르는 차례 그대로(`WallpaperPlay.frame` → `WallpaperArt.render`) 가짜 시계로 돌린다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class WallpaperPlayTest {
    private val ctx get() = RuntimeEnvironment.getApplication()
    private val store get() = PlayStore(ctx, NAME)
    private var snap = Snapshot(Limit("5시간", 37f, null), Limit("주간", 62f, null), 0L, false)

    @Before
    fun clean() {
        ctx.getSharedPreferences("play", 0).edit().clear().commit()
    }

    private class Fixed(var u: Double = 0.0) : Dice {
        override fun uniform(a: Double, b: Double) = a + (b - a) * u
        override fun chance() = u
        override fun pick(n: Int) = (u * n).toInt()
    }

    /** 홈 화면 한 대. `showing`·`locked` 는 엔진이 아는 것이다. */
    private inner class Home(val w: Int = 540, val h: Int = 1170, val look: Look.Values = Look.DEFAULT) {
        val mascot = Mascot().also { m -> m.onHatch = { hatched++ } }
        val dice = Fixed()
        var hatched = 0
        var asked = 0                         // 새로고침을 부른 횟수
        var wall = 1_700_000_000_000L
        var now = 10_000L
        var showing = true
        var locked = false
        val bmp: Bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val play = WallpaperPlay(ctx, mascot) { old ->
            val ch = mascot.buddy?.character
            if (old != null && old.play === ch?.play) old
            else ch?.play?.let { PlayStage(mascot, it, PlayStore(ctx, ch.name), PlayStage.Hands.TAP, dice) { wall } }
        }
        private val reactions = WallpaperReactions(ctx, mascot, { locked }, { false }, { now }, { false }, {}, { asked++ })
        var stage: PlayStage? = null

        fun frame(n: Int = 1) = repeat(n) {
            now += 33
            wall += 33
            stage = play.frame(showing && !locked)
            WallpaperArt.render(ctx, Canvas(bmp), snap, wall, look, mascot, locked, stage = stage, tick = now)
        }

        fun sec(s: Double) = frame((s * 1000 / 33).toInt() + 1)

        fun until(why: String, sec: Double, ok: () -> Boolean) {
            var n = (sec * 1000 / 33).toInt()
            while (!ok()) {
                if (n-- <= 0) fail("$why · ${stage?.look()?.let { "${it.act}/${it.role} ${it.state} ${it.things.keys}" }}")
                frame()
            }
        }

        fun hide() { showing = false; play.hidden() }
        fun show() { showing = true; mascot.rest(); frame() }

        /** 엔진과 같은 차례의 누름: 알 → 물건·옷장 → 캐릭터. 떼기는 안 온다. */
        fun tap(x: Float, y: Float) {
            val fw = w.toFloat()
            val fh = h.toFloat()
            if (WallpaperArt.hitsEgg(fw, fh, look, snap, mascot, x, y)) mascot.crackEgg()
            else if (!play.press(x, y, now) && WallpaperArt.hitsMascot(fw, fh, look, snap, mascot, x, y)) {
                mascot.press()
                reactions.tapped()
            }
        }

        private val u get() = WallpaperArt.mascotCell(w.toFloat())
        fun tapCell(x: Float, y: Float) = tap(look.mascotX * w + x * u, WallpaperArt.mascotCy(w.toFloat(), h.toFloat(), look, snap) + y * u)
        fun tapThing() = stage!!.look().things.values.single().let { tapCell(it.cx, it.cy) }
        fun tapBody() = mascot.bodyAt().let { tapCell(it[0], it[1]) }
        val things get() = stage?.look()?.things?.keys ?: emptySet()
        fun shot(): IntArray = IntArray(w * h).also { bmp.getPixels(it, 0, w, 0, 0, w, h) }
    }

    // ================================================================ 톡 놀이
    @Test
    fun `간식이 벽시계대로 생기고 톡 하면 걸어와 먹는다`() {
        importPack(ctx)
        val r = Home()
        r.sec(3.0)
        assertTrue("처음은 10분 뒤", r.things.isEmpty())
        r.hide()
        r.wall += 600_000
        r.show()
        r.until("숨어 있던 시간도 센다", 3.0) { r.things.isNotEmpty() }
        assertEquals("먹을 것", setOf("사과"), r.things)
        r.sec(1.0)
        r.tapThing()
        r.until("먹는다", 12.0) { r.stage!!.look().state.full == 1 }
        assertEquals("물건을 누를 때는 새로고침을 안 부른다", 0, r.asked)
        r.until("없어진다", 5.0) { r.things.isEmpty() }
        assertTrue("준 뒤에는 2분에서 5분 뒤", store.spawn()!!.at - r.wall / 1000.0 in 100.0..300.0)
        r.until("제자리로", 30.0) { !r.stage!!.look().hold }
        r.tapBody()
        assertEquals("캐릭터를 누르면 새로고침", 1, r.asked)
    }

    @Test
    fun `닫힌 옷장을 톡 하면 옷 하나가 나오고 톡 하면 입는다`() {
        importPack(ctx)
        val r = Home()
        val first = r.dressUp()
        assertEquals(first, store.outfit())
        assertEquals("옷장도 새로고침을 안 부른다", 0, r.asked)
        r.sec(3.0)
        assertEquals("배경화면의 캐릭터도 입었다", first, r.mascot.buddy!!.outfit)
        assertEquals("5분에서 10분 뒤 벗는다", 300.0, PlayWords.Tune.STRIP_AFTER.first, 0.0)
        r.hide()
        r.wall += 301_000
        r.show()
        assertEquals("보일 때 벗는 장면을 튼다", first, store.outfit())
        r.until("벗는다", 10.0) { store.outfit().isEmpty() }
    }

    /** 거닐다 옷장이 나오면 톡, 나온 옷을 톡. 입은 차림 이름을 준다. */
    private fun Home.dressUp(): String {
        dice.u = 0.1
        until("거닐다 옷장", 400.0) { stage?.look()?.closet?.let { it.on && it.p >= 1f } == true }
        dice.u = 0.0
        val shut = stage!!.look().shut
        tapCell(shut.cx, shut.cy)
        assertFalse("홈에는 열린 옷장이 없다", stage!!.look().closet.open)
        val cloth = things.single()
        sec(1.0)
        tapThing()
        until("입는다", 12.0) { store.outfit().isNotEmpty() }
        val o = stage!!.play.outfits.getValue(store.outfit())
        assertEquals("나온 옷을 입는다", cloth, o.item)
        until("끝", 10.0) { stage!!.look().act.isEmpty() }
        return o.name
    }

    // ================================================================ 잠금 · 숨음
    @Test
    fun `잠기면 물건을 거두고 차림은 남고 벗을 때가 지났으면 벗고 있다`() {
        importPack(ctx)
        val r = Home()
        r.dueNow()
        r.sec(2.0)
        assertEquals(1, r.things.size)
        store.setOutfit(OUTFIT, 300.0, r.wall)
        r.frame()
        val at = r.stage!!.look().things.values.single()
        val held = r.stage!!
        r.locked = true
        r.frame()
        assertNull("잠금화면에는 무대가 없다", r.stage)
        assertTrue("물건을 거뒀다", held.look().things.isEmpty() && !held.look().closet.seen)
        assertEquals("입은 그대로", OUTFIT, r.mascot.buddy!!.outfit)
        r.tapCell(at.cx, at.cy)
        r.sec(2.0)
        assertTrue(held.look().things.isEmpty())
        assertEquals(OUTFIT, store.outfit())
        r.wall += 300_000
        r.frame()
        assertEquals("벽시계로 벗을 때가 지났다", "", store.outfit())
        assertEquals("", r.mascot.buddy!!.outfit)
        r.locked = false
        r.dueNow()
        r.until("풀리면 다시 논다", 3.0) { r.things.isNotEmpty() }
    }

    private fun Home.dueNow() = store.setSpawn(com.kyijgnes.cooldown.play.Spawn(at = wall / 1000.0))

    @Test
    fun `숨으면 놀이 그림을 놓고 서기 한 장만 남긴다`() {
        importPack(ctx)
        val before = Buddy.Sheets.names().size          // 앞 시험들이 남긴 것
        fun mine() = Buddy.Sheets.names().size - before
        val r = Home()
        r.dueNow()
        r.sec(2.0)
        r.tapThing()
        r.sec(3.0)
        assertTrue("${mine()}", mine() > 1)
        assertTrue(r.stage!!.art.bytes > 0)
        val stage = r.stage!!
        r.hide()
        assertEquals("물건 그림", 0L, stage.art.bytes)
        settle { mine() <= 1 }
        // 잠금화면이 펼친 차림 그림도 숨을 때 놓는다
        store.setOutfit(OUTFIT, 300.0, r.wall)
        r.locked = true
        r.show()
        repeat(6) { r.mascot.greet(); r.sec(3.0) }
        assertTrue("${mine()}", mine() > 1)
        r.hide()
        settle { mine() <= 1 }
    }

    /** 일꾼이 펼치던 것이 끝나기를 잠깐 기다린다. */
    private fun settle(ok: () -> Boolean) {
        repeat(100) { if (ok()) return; Thread.sleep(20) }
        fail("안 놓은 그림: ${Buddy.Sheets.names()}")
    }

    // ================================================================ 전과 같은 것
    @Test
    fun `마구 두드리면 전처럼 기절하고 알을 깨면 공룡 판이 열린다`() {
        importPack(ctx)
        for (outfit in listOf("", OUTFIT)) {
            val r = Home()
            r.dueNow()
            r.sec(1.0)
            store.setOutfit(outfit, 400.0, r.wall)
            r.until("기절", 12.0) { r.tapBody(); r.frame(2); r.mascot.debug().fainted }
            r.until("알", 5.0) { r.mascot.hasEgg }
            assertTrue("그동안 물건이 없다", r.things.isEmpty())
            r.until("깨진다", 20.0) { r.tapEgg(); r.frame(4); r.hatched == 1 }
            assertTrue(r.mascot.dino)
        }
    }

    private fun Home.tapEgg() {
        for (x in -30..30 step 3) if (WallpaperArt.hitsEgg(w.toFloat(), h.toFloat(), look, snap, mascot,
                look.mascotX * w + x * WallpaperArt.mascotCell(w.toFloat()), WallpaperArt.mascotCy(w.toFloat(), h.toFloat(), look, snap) + 3f * WallpaperArt.mascotCell(w.toFloat()))) {
            tapCell(x.toFloat(), 3f)
            return
        }
    }

    @Test
    fun `클로디와 놀이 없는 팩의 배경화면은 전과 같다`() {
        for (bare in listOf(false, true)) {
            if (bare) importPack(ctx) { it.remove("놀이") } else BuddyPack.names(ctx).forEach { BuddyPack.remove(ctx, it) }
            val r = Home()
            r.dueNow()
            val plain = Mascot().also { it.onHatch = {} }
            val bmp = Bitmap.createBitmap(r.w, r.h, Bitmap.Config.ARGB_8888)
            for (i in 0 until 900) {
                if (i % 200 == 40) { r.tapBody(); plain.press() }
                r.frame()
                assertNull(r.stage)
                WallpaperArt.render(ctx, Canvas(bmp), snap, r.wall, Look.DEFAULT, plain, false)
                if (i % 30 == 0) assertTrue("$bare $i", bmp.sameAs(r.bmp))
            }
        }
    }

    // ================================================================ 차림만 보이는 곳
    @Test
    fun `꾸미기 미리보기는 입은 차림을 보이고 벗을 때가 지났으면 벗긴다`() {
        importPack(ctx)
        fun shot(wall: Long): Bitmap = Bitmap.createBitmap(270, 585, Bitmap.Config.ARGB_8888).also {
            WallpaperArt.render(ctx, Canvas(it), snap, wall, Look.DEFAULT, Mascot())
        }
        val t = 1_700_000_000_000L
        val bare = shot(t)
        store.setOutfit(OUTFIT, 300.0, t)
        assertFalse("차림이 보인다", bare.sameAs(shot(t + 299_000)))
        assertTrue("5분이 지나면 맨몸", bare.sameAs(shot(t + 301_000)))
        assertEquals("", store.outfit())
    }

    // ================================================================ 진짜 팩으로 뽑는 그림
    /**
     * PC 에서 만든 진짜 폰용 팩으로 본 홈·잠금화면·꾸미기·위젯 (`COOLDOWN_PHONE_PACK=<zip 경로>` 일 때만).
     * 그림은 `build/미리보기/놀이배경_*.png` 에만 남는다.
     */
    @Test
    @Config(qualifiers = "w360dp-h780dp-xxhdpi")
    fun `진짜 팩 배경화면 밝게`() = real("밝게")

    @Test
    @Config(qualifiers = "w360dp-h780dp-night-xxhdpi")
    fun `진짜 팩 배경화면 어둡게`() = real("어둡게")

    private fun real(tone: String) {
        val path = System.getenv("COOLDOWN_PHONE_PACK") ?: return
        BuddyPack.names(ctx).forEach { BuddyPack.remove(ctx, it) }
        val name = BuddyPack.importStream(ctx, File(path).inputStream()).firstOrNull { n ->
            BuddyPack.setActive(ctx, n)
            BuddyPack.current(ctx)?.play != null
        } ?: return
        val st = PlayStore(ctx, name)
        val out = File("build/미리보기").apply { mkdirs() }
        fun save(b: Bitmap, what: String) =
            File(out, "놀이배경_${what}_$tone.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
        val r = Home(1080, 2340)
        snap = Snapshot(Limit("5시간", 37f, r.wall + 3 * 3_600_000L), Limit("주간", 62f, r.wall + 4 * 86_400_000L), r.wall, false)
        st.setSpawn(com.kyijgnes.cooldown.play.Spawn(at = r.wall / 1000.0))
        r.frame(20)
        r.until("간식", 5.0) { r.things.isNotEmpty() }
        r.sec(1.5)
        save(r.bmp, "홈_간식")
        r.tapThing()
        r.until("받는다", 15.0) { r.stage!!.look().let { it.shown && it.role !in listOf("", "걷기", "쳐다봄", "뛰기") } }
        r.frame(8)
        save(r.bmp, "홈_먹는중")
        r.until("끝", 30.0) { !r.stage!!.look().hold && r.things.isEmpty() }
        r.dice.u = 0.1
        r.until("옷장", 600.0) { r.stage!!.look().closet.let { it.on && it.p >= 1f } }
        r.dice.u = 0.0
        save(r.bmp, "홈_옷장")
        r.stage!!.look().shut.let { r.tapCell(it.cx, it.cy) }
        r.sec(0.9)
        save(r.bmp, "홈_옷장톡_옷나옴")
        r.tapThing()
        r.until("입는다", 15.0) { st.outfit().isNotEmpty() }
        r.until("끝", 20.0) { r.stage!!.look().act.isEmpty() && !r.stage!!.look().hold }
        r.sec(2.0)
        save(r.bmp, "홈_입은뒤")
        r.locked = true
        r.sec(1.0)
        save(r.bmp, "잠금화면_차림")
        // 차림마다 위젯과 꾸미기 미리보기 한 장씩을 한 줄로
        val outfits = r.mascot.buddy!!.character.play!!.outfits.values.toList()
        val slotW = 192
        val slotH = 173
        val rows = listOf("idle", "poke", "egg")
        val sheet = Bitmap.createBitmap(slotW * (outfits.size + 1), slotH * rows.size, Bitmap.Config.ARGB_8888)
        val c = Canvas(sheet).also { it.drawColor(if (tone == "밝게") Color.rgb(150, 190, 225) else Color.rgb(38, 52, 70)) }
        val now = System.currentTimeMillis()
        for ((x, o) in (listOf("") + outfits.map { it.name }).withIndex()) {
            st.setOutfit(o, 600.0, now)
            for ((y, s) in rows.withIndex()) {
                val pic = WidgetClaudi.bitmap(ctx, slotW, slotH, WidgetClaudi.State(s, if (s == "egg") 1 else 0), now, charging = false)
                assertTrue(pic.byteCount < 1_000_000)
                c.drawBitmap(pic, (x * slotW).toFloat(), (y * slotH).toFloat(), null)
            }
        }
        save(sheet, "위젯칸_차림전부")
        st.setOutfit(outfits.first().name, 600.0, now)
        val view = android.view.LayoutInflater.from(ctx).inflate(R.layout.widget_wide, null)
        val gw = 960 - slotW
        view.findViewById<android.widget.ImageView>(R.id.canvas).setImageBitmap(GaugeRenderer.wide(ctx, gw, slotH, snap, r.wall, card = false))
        view.findViewById<android.widget.ImageView>(R.id.claudi).setImageBitmap(
            WidgetClaudi.bitmap(ctx, slotW, slotH, WidgetClaudi.State("poke", 0), now))
        val exact = android.view.View.MeasureSpec.EXACTLY
        view.measure(android.view.View.MeasureSpec.makeMeasureSpec(960, exact), android.view.View.MeasureSpec.makeMeasureSpec(240, exact))
        view.layout(0, 0, 960, 240)
        val wide = Bitmap.createBitmap(960, 240, Bitmap.Config.ARGB_8888)
        Canvas(wide).let { it.drawColor(if (tone == "밝게") Color.rgb(150, 190, 225) else Color.rgb(38, 52, 70)); view.draw(it) }
        save(wide, "넓은위젯_차림")
        val act = org.robolectric.Robolectric.buildActivity(CustomizeActivity::class.java).setup().get()
        val page = act.window.decorView
        page.measure(android.view.View.MeasureSpec.makeMeasureSpec(1080, exact), android.view.View.MeasureSpec.makeMeasureSpec(2340, exact))
        page.layout(0, 0, 1080, 2340)
        val shot = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        page.draw(Canvas(shot))
        save(shot, "꾸미기_차림")
    }

    companion object {
        const val NAME = "시험떡"
        const val OUTFIT = "곰"

        private fun pics(v: Any?, out: MutableSet<String> = LinkedHashSet()): Set<String> {
            when (v) {
                is JSONObject -> for (k in v.keys()) v.get(k).let { if (k == "그림" && it is String) out.add(it) else pics(it, out) }
                is JSONArray -> for (i in 0 until v.length()) pics(v.get(i), out)
            }
            return out
        }

        /** 공통 사례의 놀이 자료로 만든 팩. 그림은 이름마다 색이 다른 한 점이다. */
        fun importPack(ctx: android.content.Context, change: (JSONObject) -> Unit = {}) {
            val ch = JSONObject(PlayRulesTest.character("놀이").toString()).put("이름", NAME).put("폴더", "c0")
            ch.getJSONObject("놀이").put("옷장", JSONObject.NULL)      // 수수한 네모 장
            change(ch)
            val bytes = ByteArrayOutputStream()
            ZipOutputStream(bytes).use { z ->
                fun put(name: String, b: ByteArray) { z.putNextEntry(ZipEntry(name)); z.write(b); z.closeEntry() }
                put("폰팩.json", JSONObject().put("형식", 1).put("캐릭터", JSONArray(listOf(ch))).toString().toByteArray())
                for (p in pics(ch)) put(p, ByteArrayOutputStream().also {
                    val dot = Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888)
                    dot.setPixel(0, 0, p.hashCode() or (0xFF shl 24))
                    dot.compress(Bitmap.CompressFormat.PNG, 100, it)
                }.toByteArray())
            }
            BuddyPack.names(ctx).forEach { BuddyPack.remove(ctx, it) }
            BuddyPack.importStream(ctx, ByteArrayInputStream(bytes.toByteArray()))
            BuddyPack.setActive(ctx, NAME)
            assertNotNull(BuddyPack.current(ctx))
        }
    }
}
