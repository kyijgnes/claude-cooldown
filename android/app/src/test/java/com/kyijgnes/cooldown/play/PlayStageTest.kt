package com.kyijgnes.cooldown.play

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.MotionEvent
import com.kyijgnes.cooldown.BuddyPack
import com.kyijgnes.cooldown.Snapshot
import com.kyijgnes.cooldown.StageTouch
import com.kyijgnes.cooldown.play.PlayStage.Hands
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.MascotSprite
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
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
import kotlin.math.abs

/**
 * 놀이 무대: 가짜 시계와 가짜 손가락으로 설계 5절 「화면」·「홈」 칸과 8.4 「이기는 차례」를 못박는다.
 * 자료는 공통 사례(`play_cases.json`)의 「놀이」이고 그림은 한 점짜리다(몸 폭 = 키 13칸).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class PlayStageTest {
    private val ctx get() = RuntimeEnvironment.getApplication()

    @Before
    fun clean() {
        ctx.getSharedPreferences("play", 0).edit().clear().commit()
    }

    // ---------------------------------------------------------------- 꾸밈
    private fun pics(v: Any?, out: MutableSet<String> = LinkedHashSet()): Set<String> {
        when (v) {
            is JSONObject -> for (k in v.keys()) v.get(k).let { if (k == "그림" && it is String) out.add(it) else pics(it, out) }
            is JSONArray -> for (i in 0 until v.length()) pics(v.get(i), out)
        }
        return out
    }

    /** 바탕 팩을 가져온다. 파일이 백 개가 넘어 한 번만 진짜로 가져오고 그 뒤로는 그 폴더를 이어 쓴다. */
    private fun import() {
        val root = BuddyPack.root(ctx)
        val kept = packed
        if (kept == null) {
            import { }
            val dir = java.nio.file.Files.createTempDirectory("놀이팩").toFile()
            root.copyRecursively(dir)
            dir.walk().forEach { it.deleteOnExit() }
            packed = dir
            return
        }
        if (root.walk().none { it.name == "캐릭터.json" }) for (f in kept.walk()) {
            val to = File(root, f.relativeTo(kept).path)
            if (f.isDirectory) to.mkdirs() else java.nio.file.Files.createLink(to.toPath(), f.toPath())
        }
        BuddyPack.setActive(ctx, NAME)
        warm()
    }

    private fun warm() = BuddyPack.root(ctx).walk().filter { it.extension == "webp" }.forEach { Buddy.Sheets.get(it, 999) }   // 일꾼을 안 기다리게

    private fun import(change: (JSONObject) -> Unit) {
        val ch = JSONObject(PlayRulesTest.character("놀이").toString()).put("이름", NAME).put("폴더", "c0")
        // 옷장 그림도 한 점이라 자리를 그 안의 몫으로 고친다
        ch.optJSONObject("놀이")?.getJSONObject("옷장")?.apply {
            put("자리", JSONObject().apply {
                listOf("곰 옷", "우비", "갓", "왕관", "날개", "찐빵 옷", "겹빵 옷").forEachIndexed { i, n -> put(n, JSONArray(listOf(0.1 + 0.12 * i, 0.5, 0.1))) }
            })
            getJSONObject("서랍").put("누르는 곳", JSONArray(listOf(0.1, 0.85, 0.8, 0.13)))
                .put("칸", JSONArray(listOf(JSONArray(listOf(0.3, 0.95, 0.1)), JSONArray(listOf(0.7, 0.95, 0.1)))))
        }
        change(ch)
        val dot = ByteArrayOutputStream().also {
            Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.PNG, 100, it)
        }.toByteArray()
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { z ->
            fun put(name: String, b: ByteArray) { z.putNextEntry(ZipEntry(name)); z.write(b); z.closeEntry() }
            put("폰팩.json", JSONObject().put("형식", 1).put("캐릭터", JSONArray(listOf(ch))).toString().toByteArray())
            for (p in pics(ch)) put(p, dot)
        }
        BuddyPack.importStream(ctx, ByteArrayInputStream(bytes.toByteArray()))
        warm()
    }

    /** 값을 정해 두는 주사위. */
    private class Fixed(var u: Double = 0.5) : Dice {
        val picks = ArrayDeque<Int>()
        override fun uniform(a: Double, b: Double) = a + (b - a) * u
        override fun chance() = u
        override fun pick(n: Int) = picks.removeFirstOrNull()?.coerceAtMost(n - 1) ?: (u * n).toInt()
    }

    private val store get() = PlayStore(ctx, NAME)

    /** 폰 한 대: 가짜 시계 · 놀이터(또는 홈 화면) · 손가락 하나. */
    private inner class Rig(hands: Hands = Hands.ALL, val dice: Fixed = Fixed(), fresh: Boolean = true, val w: Float = 1080f) {
        val home = hands == Hands.TAP
        val h = if (home) 2400f else 790f
        val u = w / 95f * (if (home) 1f else 1.3f)
        val cx = w / 2
        val cy = if (home) 1500f else h - (MascotSprite.ROWS / 2f + 2f) * u
        val mascot = Mascot()
        var now = 10_000L
        var wall = 1_700_000_000_000L
        val bmp: Bitmap = Bitmap.createBitmap(8, 8, Bitmap.Config.ARGB_8888)      // 그리는 길만 지나간다
        val stage: PlayStage
        val roles = ArrayList<String>()       // 지나간 걸음의 구실
        val acts = ArrayList<String>()
        var bare = 0                          // 무대가 쥔 동안 평소 그림이 보인 프레임
        private var mine = false
        private val fingers = StageTouch(mascot, object : StageTouch.Place {
            override fun cx() = this@Rig.cx
            override fun cy() = this@Rig.cy
            override fun u() = this@Rig.u
        }, fling = true)

        init {
            if (fresh) import()
            BuddyPack.sync(ctx, mascot, Snapshot.EMPTY)
            stage = PlayStage(mascot, mascot.buddy!!.character.play!!, store, hands, dice) { wall }
            stage.finger = 126f
            stage.field(PlayStage.fieldOf(cx, cy, u, w, h))
            mascot.step(cx, cy, u, w, h)
            stage.shown()
        }

        val look get() = stage.look()
        val state get() = look.state

        fun frame(n: Int = 1) = repeat(n) {
            now += 33
            wall += 33
            BuddyPack.sync(ctx, mascot, Snapshot.EMPTY)
            stage.tick(now)
            mascot.step(cx, cy, u, w, h)
            val c = Canvas(bmp)
            stage.drawBack(c)
            mascot.draw(c, cx, cy, u, 1, 2, 3, 4, 5, 6, 7)
            stage.drawFront(c)
            val l = look
            if (l.shown && (roles.lastOrNull() != l.role || last != l.step to l.act)) { roles += l.role; last = l.step to l.act }
            if (l.act.isNotEmpty() && acts.lastOrNull() != l.act) acts += l.act
            if (l.act.isEmpty()) last = -1 to ""
            if (l.hold && l.shown && mascot.buddy!!.let { it.playing == null && it.showing in Buddy.EVERYDAY }) bare++
        }

        private var last = -1 to ""

        fun sec(s: Double) = frame((s * 1000 / 33).toInt() + 1)

        fun until(why: String, sec: Double = 20.0, ok: () -> Boolean) {
            var n = (sec * 1000 / 33).toInt()
            while (!ok()) {
                if (n-- <= 0) fail("$why · 걸음 $roles · ${text()}")
                frame()
            }
        }

        fun text() = look.let { "${it.act}/${it.role}#${it.step} ${it.state} 쥠=${it.hold} 놂=${it.out} (${it.x}, ${it.y}) ${it.things.keys} 옷장=${it.closet.on}/${it.closet.open}" }

        fun px(x: Float) = cx + x * u
        fun py(y: Float) = cy + y * u

        // 손가락 하나 (화면의 차례대로: 무대가 먼저, 안 받으면 캐릭터)
        fun down(x: Float, y: Float) {
            mine = stage.touch(MotionEvent.ACTION_DOWN, px(x), py(y), now)
            if (!mine) fingers.onEvent(MotionEvent.ACTION_DOWN, px(x), py(y), now)
        }

        fun move(x: Float, y: Float) {
            if (mine) stage.touch(MotionEvent.ACTION_MOVE, px(x), py(y), now)
            else fingers.onEvent(MotionEvent.ACTION_MOVE, px(x), py(y), now)
        }

        fun up(x: Float, y: Float) {
            if (mine) stage.touch(MotionEvent.ACTION_UP, px(x), py(y), now)
            else fingers.onEvent(MotionEvent.ACTION_UP, px(x), py(y), now)
        }

        fun tapAt(x: Float, y: Float) {
            down(x, y); frame(2); up(x, y); frame()
        }

        fun tap(name: String) = look.things.getValue(name).let { tapAt(it.cx, it.cy) }
        fun tapBody() = look.let { tapAt(it.x, it.y - 10f) }

        /** (x0, y0) 에서 (x, y) 로 천천히 끌고 간다. 떼지는 않는다. */
        fun drag(x0: Float, y0: Float, x: Float, y: Float, frames: Int = 15) {
            down(x0, y0)
            for (i in 1..frames) { frame(); move(x0 + (x - x0) * i / frames, y0 + (y - y0) * i / frames) }
            frame(6)
            move(x, y)
        }

        fun drop(x: Float, y: Float) { up(x, y); frame() }

        fun carry(name: String, x: Float, y: Float, frames: Int = 15) =
            look.things.getValue(name).let { drag(it.cx, it.cy, x, y, frames) }

        fun carryBody(x: Float, y: Float) = look.let { drag(it.x, it.y - 6f, x, y) }

        fun place(name: String, x: Float = -16f) { stage.place(name, x); sec(0.7) }

        /** 놀이가 끝나 캐릭터를 놓아줄 때까지. */
        fun rest() = until("놓아준다", 60.0) { !look.hold && look.act.isEmpty() }

        fun wear(outfit: String, after: Double = 400.0) { store.setOutfit(outfit, after, wall); frame() }

        /** 실제로 흐른 벽시계만 (화면이 숨어 있던 시간). */
        fun away(sec: Double) { wall += (sec * 1000).toLong() }
    }

    private fun near(why: String, a: Float, b: Float, by: Float = 0.6f) = assertTrue("$why: $a ≠ $b", abs(a - b) <= by)

    // ================================================================ 놀이가 없으면 전과 같다
    /** 고른 놀이 없이 한 판 굴린 자취 (자리 · 동작). 자리 난수를 한 번이라도 더 뽑으면 뒤가 다 달라진다. */
    private fun trail(m: Mascot): String {
        val u = 14.78f
        val cx = 540f
        val cy = 700f
        var ms = 0L
        val t = StageTouch(m, object : StageTouch.Place {
            override fun cx() = cx
            override fun cy() = cy
            override fun u() = u
        }, fling = true)
        val sum = java.security.MessageDigest.getInstance("SHA-1")
        val c = Canvas(Bitmap.createBitmap(1080, 790, Bitmap.Config.ARGB_8888))
        for (f in 0 until 6000) {
            ms += 33
            val (bx, by) = m.bodyAt().let { cx + it[0] * u to cy + it[1] * u }
            when (f % 1500) {
                100, 300, 306, 700 -> t.down(bx, by, ms)
                103, 303, 309, 760 -> t.up(bx, by, ms)
                400 -> t.down(bx, by, ms)
                in 401..420 -> t.move(bx + 10, by - 12, ms)
                421 -> t.up(bx + 60, by - 60, ms)
                900 -> m.greet()
                950 -> m.feed()
            }
            m.step(cx, cy, u, 1080f, 790f)
            m.draw(c, cx, cy, u, 1, 2, 3, 4, 5, 6, 7)
            sum.update("${m.motion()} ${m.bodyAt().joinToString { "%.3f".format(it) }} ${m.buddy?.showing}\n".toByteArray())
        }
        return sum.digest().joinToString("") { "%02x".format(it) }.take(16)
    }

    @Test
    fun `놀이 자료가 없으면 무대가 안 생기고 걸음이 전과 같다`() {
        val claudi = Mascot()
        assertNull(GONE_STAGE, sync(claudi, null))
        import { it.remove("놀이") }
        val plain = Mascot().also { BuddyPack.sync(ctx, it, Snapshot.EMPTY) }
        assertNotNull(plain.buddy)
        assertNull(GONE_STAGE, sync(plain, null))
        // 이 두 줄은 무대를 넣기 전(f02ad10)의 Mascot 으로 뽑은 값이다
        assertEquals("클로디", TRAIL_CLAUDI, trail(claudi))
        assertEquals("놀이 없는 캐릭터", TRAIL_PLAIN, trail(plain))
    }

    private fun sync(m: Mascot, old: PlayStage?) = PlayStage.sync(old, ctx, m, Hands.ALL)

    @Test
    fun `무대는 캐릭터가 바뀔 때만 새로 생긴다`() {
        import()
        val m = Mascot().also { BuddyPack.sync(ctx, it, Snapshot.EMPTY) }
        val a = sync(m, null)
        assertNotNull(a)
        assertSame(a, sync(m, a))
        assertNotNull(m.onPlayTap)
        import { it.remove("놀이") }
        BuddyPack.sync(ctx, m, Snapshot.EMPTY)
        assertNull(sync(m, a))
        assertNull("뗀 무대는 안 불린다", m.onPlayTap)
    }

    // ================================================================ 생기는 때
    @Test
    fun `캐릭터 화면은 열고 1초 반에 하나 마당이 비면 3초 뒤에 하나`() {
        val r = Rig(dice = Fixed(0.3))
        r.sec(1.3)
        assertTrue(r.look.things.isEmpty())
        r.sec(0.3)
        assertEquals(setOf("사과"), r.look.things.keys)
        assertTrue("오른쪽 끝은 옷장 몫", r.look.things.getValue("사과").r < 0)
        r.until("다 나타나면 쳐다본다", 2.0) { "쳐다봄" in r.roles }
        assertEquals("건드리기 전은 바 안", "바 안", r.state.spot)
        r.rest()
        assertEquals("혼자 먹지 않는다", setOf("사과"), r.look.things.keys)
        repeat(5) { r.sec(20.0); r.mascot.greet() }        // 오래 심심하면 자리를 비워 물건을 거둔다: 여기서는 막는다
        assertEquals("하나뿐이다", setOf("사과"), r.look.things.keys)
        r.until("2분 안 건드리면 사라진다", 25.0) { r.look.things.isEmpty() }
        r.sec(2.7)
        assertTrue(r.look.things.isEmpty())
        r.sec(0.6)
        assertEquals("같은 것이 잇달아 안 나온다", setOf("하드"), r.look.things.keys)
    }

    @Test
    fun `홈은 벽시계로 10분 뒤 하나 준 뒤에는 2분에서 5분`() {
        var r = Rig(Hands.TAP, Fixed(0.0))
        r.sec(5.0)
        assertTrue(r.look.things.isEmpty())
        assertEquals(r.wall / 1000.0 + 595, store.spawn()!!.at, 1.0)
        r.stage.hidden()
        r.away(590.0)
        r.stage.shown()
        r.sec(1.0)
        assertTrue("아직이다", r.look.things.isEmpty())
        r.sec(6.0)
        assertEquals("숨어 있던 시간도 센다", setOf("사과"), r.look.things.keys)
        val body = r.look.things.getValue("사과")
        near("캐릭터 바로 왼쪽", body.r, r.look.x - 6.5f, 2f)
        assertEquals("다음은 20분에서 40분 뒤", r.wall / 1000.0 + 1200, store.spawn()!!.at, 10.0)
        r.tap("사과")
        r.until("먹는다") { r.state.full == 1 }
        assertEquals("준 뒤에는 2분에서 5분", r.wall / 1000.0 + 120, store.spawn()!!.at, 5.0)
        r.rest()
        // 다른 프로세스 때처럼 새로 만들어도 적어 둔 때가 이어진다
        val at = store.spawn()!!.at
        r = Rig(Hands.TAP, Fixed(0.0), fresh = false).also { it.wall = r.wall }
        r.sec(1.0)
        assertEquals(at, store.spawn()!!.at, 0.01)
    }

    @Test
    fun `홈에는 비구름이 안 나온다`() {
        val r = Rig(Hands.TAP, Fixed(0.9))
        val rest = r.stage.play.items.values.filter { it.auto && "먹을 것" !in it.props }.map { it.name }
        r.dice.picks += listOf(rest.indexOf("비구름"), rest.indexOf("책"))
        r.away(700.0)
        r.until("하나 생긴다", 3.0) { r.look.things.isNotEmpty() }
        assertEquals(setOf("책"), r.look.things.keys)
    }

    @Test
    fun `첫 화면은 차림만이라 물건도 옷장도 없다`() {
        val r = Rig(Hands.WEAR, Fixed(0.0))
        r.sec(90.0)
        assertTrue(r.look.things.isEmpty() && !r.look.closet.seen)
        r.wear("겹빵")
        r.tapBody()
        r.until("파먹기는 된다") { r.state.stage == "1" }
        r.rest()
        r.down(r.look.x, r.look.y - 6f)
        r.until("꾹 벗기도 된다", 6.0) { r.state.outfit.isEmpty() }
    }

    // ================================================================ 주기
    @Test
    fun `물건을 톡 하면 걸어와서 먹고 제자리로 돌아간다`() {
        val r = Rig()
        r.place("사과", -25f)
        r.tap("사과")
        r.until("먹는다") { r.state.full == 1 }
        assertEquals(listOf("걷기", "먹음"), r.roles.takeLast(2))
        assertTrue("먹으러 왔다", r.look.x < -12f)
        assertEquals("건드린 뒤는 바닥", "바닥", r.state.spot)
        r.until("사라진다") { r.look.things.isEmpty() }
        r.rest()
        near("제자리", r.look.x, r.mascot.playHome)
        assertEquals("다시 바 안", "바 안", r.state.spot)
        assertEquals("걸음 사이에 평소 그림이 안 낀다", 0, r.bare)
        assertFalse(r.mascot.playBusy())
    }

    @Test
    fun `배가 부르면 거절하고 같은 것 세 번째에는 갸웃한다`() {
        val r = Rig()
        for (i in 1..3) {
            r.place("사과")
            r.tap("사과")
            r.until("$i 번째", 30.0) { r.state.full == i }
            r.until("다 먹음") { r.look.act.isEmpty() }
        }
        assertEquals("갸웃", r.roles.takeLast(2)[0])
        r.place("하드")
        r.tap("하드")
        r.until("거절", 10.0) { "거절" in r.roles }
        r.until("돌려놓는다") { r.look.act.isEmpty() }
        assertEquals(setOf("하드"), r.look.things.keys)
        assertEquals(3, r.state.full)
    }

    /** 배부를 때 몸에 놓은 것은 거절하고 비켜 섰다가, 돌아오며 그 앞을 덮어 물건이 안 보였다 (12-28 실기). */
    @Test
    fun `놀이가 끝나고 돌아온 캐릭터가 물건을 안 가린다`() {
        for ((name, at) in listOf("하드" to 0f, "하드" to -3f, "하드" to 3f, "하드" to -7f, "하드" to 7f, "그루터기" to 0f, "덤불" to 2f)) {
            clean()
            val r = Rig()
            if (name == "하드") for (i in 1..3) {
                r.place("사과")
                r.tap("사과")
                r.until("$i 번째", 30.0) { r.state.full == i }
                r.until("다 먹음") { r.look.act.isEmpty() }
            }
            r.place(name)
            r.carry(name, at, -4f)
            r.drop(at, -4f)
            r.sec(1.0)
            r.rest()
            near("$name $at: 제자리", r.look.x, r.mascot.playHome)
            val box = r.look.things[name] ?: continue          // 놀다가 없어지는 것도 있다
            assertTrue("$name $at: 가려진다 ${r.text()}", abs(box.cx - r.look.x) >= (13f + box.w) / 2 - 0.6f)
            assertTrue("$name $at: 칸 밖", box.l >= -36.6f && box.r <= 36.6f)
        }
    }

    /** 캐릭터를 들어 옮겼다 놓으면 무대가 아니라 캐릭터가 혼자 걸어 돌아온다. 그때도 안 가린다. */
    @Test
    fun `들려 갔다 혼자 돌아온 캐릭터도 물건을 안 가린다`() {
        for (at in listOf(-4f, 0f, 4f)) for (to in listOf(-22f, 22f)) {
            clean()
            val r = Rig()
            r.place("돌", -25f)
            r.carry("돌", at, -20f)
            r.drop(at, -20f)
            r.until("보고 나서 비켜 섰다", 8.0) { r.look.hold && r.look.act.isEmpty() && abs(r.look.x - r.look.things.getValue("돌").cx) > 8f }
            val x0 = r.look.x
            r.down(x0, r.look.y - 6f)                          // 휙 던진다: 장면이 안 받고 캐릭터가 날아간다
            for (i in 1..6) { r.frame(); r.move(x0 + (to - x0) * i / 6, -2f - 3f * i) }
            r.up(to, -20f)
            r.sec(1.0)
            assertFalse("혼자 걸어온다", r.look.hold)
            r.rest()
            r.sec(12.0)
            val box = r.look.things["돌"] ?: continue
            assertTrue("$at $to: 가려진다 ${r.text()}", abs(box.cx - r.look.x) >= (13f + box.w) / 2 - 0.6f)
        }
    }

    /** 톡 하나로 되는 놀이 전부. 「화면」과 「홈」이 같다. */
    @Test
    fun `성질마다 톡으로 준 장면이 나온다`() {
        val table = mapOf(
            "사과" to listOf("먹음"), "책" to listOf("쥐고 놂"), "물음표" to listOf("생각", "깨달음"), "바구니" to listOf("버둥", "숨 고름"),
            "그루터기" to listOf("앉음"), "덤불" to listOf("숨음", "나옴"), "구름" to listOf("탐", "내림"), "돌" to listOf("쳐다봄"),
            "종" to listOf("하트"), "곰 옷" to listOf("입음"),
        )
        for (hands in listOf(Hands.ALL, Hands.TAP)) for ((name, want) in table) {
            clean()
            val r = Rig(hands)
            val dead = r.stage
            r.place(name, if (hands == Hands.TAP) -12f else -20f)
            r.rest()
            r.roles.clear()
            r.tap(name)
            r.until("$hands · $name", 60.0) { r.roles.containsAll(want) }
            assertEquals("$hands · $name", want, r.roles.filter { it in want }.distinct())
            assertEquals(0, r.bare)
            dead.detach()
        }
    }

    @Test
    fun `쥔 것은 손에 있다가 여섯 초 뒤 발치에 내려놓는다`() {
        val r = Rig()
        r.place("책")
        r.tap("책")
        r.until("쥔다") { r.state.held == "책" }
        r.until("장면이 끝난다") { r.look.act.isEmpty() }
        assertEquals("책", r.state.held)
        near("손에", r.look.things.getValue("책").cx, r.look.x, 7f)
        assertTrue(r.look.things.getValue("책").b < PlayStage.FLOOR)
        r.rest()
        assertEquals("", r.state.held)
        r.sec(1.0)
        near("바닥에", r.look.things.getValue("책").b, PlayStage.FLOOR, 0.05f)
        assertFalse("내려놓은 것에 다시 놀라지 않는다", r.look.hold)
    }

    @Test
    fun `앉은 채 누르면 일어나고 숨은 채 누르면 나온다`() {
        val r = Rig()
        r.place("그루터기")
        r.tap("그루터기")
        r.until("앉는다") { r.look.role == "앉음" && r.look.shown }
        r.tapBody()
        assertTrue("다음 걸음", r.look.role != "앉음")
        assertEquals("원래 톡 반응이 안 낀다", 0, r.bare)
        r.rest()
        r.place("덤불", -20f)
        r.tap("덤불")
        r.until("숨는다") { r.look.gone }
        assertEquals("속", r.state.spot)
        r.sec(1.0)
        near("숨은 자리", r.look.x, r.look.things.getValue("덤불").cx)
        r.tap("덤불")                                      // 캐릭터가 안 보이니 덤불을 톡
        r.until("나온다", 8.0) { !r.look.gone }
    }

    // ================================================================ 차림
    @Test
    fun `입으면 모든 화면이 같이 입고 갈아입고 꾹 누르면 벗는다`() {
        val r = Rig()
        r.place("곰 옷")
        r.tap("곰 옷")
        r.until("입는다") { r.state.outfit == "곰" }
        assertEquals("곰", store.outfit())
        assertEquals("곰", r.mascot.buddy!!.outfit)
        val other = Mascot().also { BuddyPack.sync(ctx, it, Snapshot.EMPTY) }
        assertEquals("곰", other.buddy!!.outfit)
        r.until("끝") { r.look.act.isEmpty() }
        r.place("우비")
        r.tap("우비")
        r.until("갈아입는다") { r.state.outfit == "우비" }
        r.rest()
        val l = r.look
        r.down(l.x, l.y - 6f)
        r.sec(1.0)
        assertEquals("아직", "우비", r.state.outfit)
        r.sec(0.4)
        assertTrue("꾹 1.2초", r.look.role == "벗음")
        r.up(l.x, l.y - 6f)
        r.until("벗었다", 4.0) { store.outfit().isEmpty() }
        assertFalse("그 누르기는 거기서 끝: 안 튕긴다", r.mascot.motion() == "눌림")
        assertEquals(0, r.bare)
        r.rest()
    }

    @Test
    fun `제 몸을 먹는 차림은 누를 때마다 한 입씩 끝에는 얼굴이 남는다`() {
        for (hands in Hands.values()) {
            clean()
            val r = Rig(hands)
            r.wear("겹빵")
            for (want in listOf("1", "2", "먹음")) {
                r.tapBody()
                r.until("$hands · $want", 5.0) { r.state.stage == want }
                assertEquals(want, store.stage())
                r.until("한 입 끝", 8.0) { r.look.act.isEmpty() }
            }
            r.rest()
            r.tapBody()
            r.frame()
            assertEquals("다 먹었으면 원래 톡", "놀람", r.mascot.motion())
            r.stage.detach()
        }
    }

    @Test
    fun `빠르게 두 번 눌러도 깡충 없이 파먹는다`() {
        val r = Rig()
        r.wear("겹빵")
        r.tapBody()
        r.tapBody()
        r.until("두 입", 8.0) { r.state.stage == "2" }
        assertFalse(r.mascot.motion() == "깡충")
    }

    @Test
    fun `벗을 때는 벽시계로 세고 손대면 처음부터다`() {
        val r = Rig()
        r.wear("곰", 400.0)
        r.sec(2.0)
        r.stage.hidden()
        r.away(390.0)
        r.stage.shown()
        r.sec(1.0)
        assertEquals("곰", store.outfit())
        r.tapBody()                                        // 손댔다
        r.away(390.0)
        r.sec(3.0)
        assertEquals("처음부터 다시", "곰", store.outfit())
        r.away(20.0)
        r.until("벗는 장면", 10.0) { r.look.role == "벗음" }
        assertEquals("", store.outfit())
        r.rest()
        // 무대가 없는 곳
        store.setOutfit("곰", 400.0, 1_000_000L)
        assertFalse(PlayStage.stripOverdue(store, 1_399_000L))
        assertTrue(PlayStage.stripOverdue(store, 1_400_000L))
        assertEquals("", store.outfit())
    }

    @Test
    fun `때 됨은 보이는 동안만 센다`() {
        val r = Rig(Hands.TAP)
        r.wear("갓")
        r.sec(8.0)
        r.stage.hidden()
        r.away(100.0)
        r.stage.shown()
        r.sec(0.5)
        assertFalse("때 됨" in r.acts)
        r.until("9초째", 1.5) { "때 됨" in r.acts }
        r.rest()
        assertEquals("갓", store.outfit())
    }

    @Test
    fun `큰 모자를 써도 누르는 자리는 몸만이다`() {
        import { ch ->
            val hat = ch.getJSONObject("놀이").getJSONObject("차림").getJSONObject("갓").getJSONObject("동작")
            for (k in hat.keys()) hat.getJSONArray(k).let { for (i in 0 until it.length()) it.getJSONObject(i).put("크기", 2.0) }
        }
        val r = Rig(fresh = false)
        fun half(): Int {
            r.frame(3)
            val y = r.py(r.look.y - 5f)
            return (0..400).count { r.mascot.hits(r.cx, r.cy, r.u, r.px(r.look.x) + it, y) }
        }
        val bare = half()
        r.wear("갓")
        r.frame(3)
        assertEquals(2f, r.mascot.buddy!!.size, 0.01f)
        assertEquals(bare, half())
    }

    // ================================================================ 옷장
    private fun openCloset(r: Rig) {
        r.until("옷장", 10.0) { r.look.closet.p >= 1f }
        r.look.shut.let { r.tapAt(it.cx, it.cy) }
        assertTrue("열린다", r.look.closet.open)
    }

    /** 거닐다 옷장이 나오게 한다. */
    private fun stroll(r: Rig) {
        r.dice.u = 0.1
        r.until("거닐다 옷장", 300.0) { r.look.closet.on }
        r.dice.u = 0.5
    }

    @Test
    fun `거닐다 오른쪽 끝에서 옷장이 나오고 10분에 한 번까지다`() {
        val r = Rig()
        stroll(r)
        near("오른쪽 끝에 닿아서", r.look.x + 6.5f, r.look.shut.l - Yard.CLOSET_GAP, 1f)
        r.until("비켜 선다", 5.0) { r.look.x + 6.5f <= r.look.shut.l }
        r.until("8초 안 누르면 내려간다", 9.0) { !r.look.closet.on }
        r.rest()
        r.dice.u = 0.1
        r.sec(60.0)
        assertFalse(r.look.closet.seen)
    }

    @Test
    fun `열린 옷장에서 옷을 톡 하면 입고 입은 옷 자리를 톡 하면 벗는다`() {
        val r = Rig()
        stroll(r)
        openCloset(r)
        val o = r.look.opened!!
        val names = r.stage.play.outfits.values.toList()
        val i = names.indexOfFirst { it.name == "곰" }
        r.tapAt(o.slots[i].cx, o.slots[i].cy)
        r.until("입는다", 10.0) { r.state.outfit == "곰" }
        r.until("끝", 6.0) { r.look.act.isEmpty() }
        assertTrue("열린 채다", r.look.closet.open)
        r.tapAt(o.slots[i].cx, o.slots[i].cy)
        r.until("벗는다", 10.0) { r.state.outfit.isEmpty() }
        r.until("끝", 6.0) { r.look.act.isEmpty() }
        // 서랍: 여섯(칸 수)까지, 톡 하면 튀어나온다
        r.tapAt(o.drawer!!.cx, o.drawer!!.cy)
        assertEquals(2, r.look.goods.size)
        val (name, box) = r.look.goods[0]
        r.tapAt(box.cx, box.cy)
        assertEquals(1, r.look.goods.size)
        assertTrue(name in r.look.things)
        r.sec(1.5)
        near("밖에 섰다", r.look.things.getValue(name).b, PlayStage.FLOOR, 0.05f)
        o.closeMark().let { r.tapAt(it.cx, it.cy) }
        assertFalse("× 로 닫는다", r.look.closet.open)
        r.until("내려간다", 3.0) { !r.look.closet.seen }
    }

    @Test
    fun `열린 옷장은 10초 안 만지면 내려간다`() {
        val r = Rig()
        stroll(r)
        openCloset(r)
        r.sec(9.5)
        assertTrue(r.look.closet.open)
        r.until("내려간다", 2.0) { !r.look.closet.on }
        r.rest()
    }

    @Test
    fun `홈의 옷장은 톡 할 때마다 다음 옷이 나오고 입은 옷 차례면 벗는다`() {
        val r = Rig(Hands.TAP)
        stroll(r)
        r.until("올라온다", 2.0) { r.look.closet.p >= 1f }
        val shut = r.look.shut
        assertTrue("캐릭터 바로 옆", shut.l > r.look.x && shut.l - r.look.x < 14f)
        val first = r.stage.play.outfits.values.first()
        r.tapAt(shut.cx, shut.cy)
        assertFalse("열린 장은 없다", r.look.closet.open)
        assertEquals(setOf(first.item), r.look.things.keys)
        r.tapAt(shut.cx, shut.cy)
        assertEquals("하나만", setOf(r.stage.play.outfits.values.elementAt(1).item), r.look.things.keys)
        store.setNote(PlayStore.CLOSET_TURN, "")
        r.tapAt(shut.cx, shut.cy)
        r.tap(first.item)
        r.until("입는다", 10.0) { r.state.outfit == first.name }
        r.until("끝", 6.0) { r.look.act.isEmpty() }
        store.setNote(PlayStore.CLOSET_TURN, "")
        if (!r.look.closet.on) return fail("옷장이 먼저 내려갔다")
        r.tapAt(shut.cx, shut.cy)
        r.until("벗는다", 10.0) { r.state.outfit.isEmpty() }
        r.until("8초 뒤 내려간다", 12.0) { !r.look.closet.on }
        r.rest()
    }

    // ================================================================ 이기는 차례 (설계 8.4)
    @Test
    fun `공룡알과 자리 비움에는 물건을 거두고 접는다`() {
        val r = Rig()
        r.place("책")
        r.tap("책")
        r.until("쥔다") { r.look.role == "쥐고 놂" }
        r.mascot.shakeOut()
        r.frame(2)
        assertTrue(r.mascot.playOff())
        assertTrue(r.look.things.isEmpty() && !r.look.hold && r.look.act.isEmpty())
        r.sec(3.0)
        assertTrue("그동안 안 생긴다", r.look.things.isEmpty() || !r.mascot.playOff())
    }

    /** 끌며 흔들어 기절까지. */
    private fun Mascot.shakeOut() {
        dragStart()
        repeat(40) { shake(2) }
    }

    @Test
    fun `숨으면 바로 접고 물건을 거둔다 차림은 그대로다`() {
        val r = Rig()
        r.wear("곰")
        r.place("책")
        r.tap("책")
        r.sec(0.5)
        r.stage.hidden()
        assertFalse(r.look.hold)
        assertTrue(r.look.things.isEmpty() && r.look.act.isEmpty() && !r.look.closet.seen)
        assertEquals("곰", r.state.outfit)
        assertNull("놀이 그림을 놓는다", r.mascot.buddy!!.playing)
        assertFalse("숨은 동안 안 받는다", r.stage.touch(MotionEvent.ACTION_DOWN, r.px(-16f), r.py(0f), r.now))
        r.sec(3.0)
        assertTrue(r.look.things.isEmpty())
        r.stage.shown()
        r.sec(1.8)
        assertEquals(1, r.look.things.size)
        assertEquals(State(outfit = "곰", spot = "바 안", mood = r.state.mood, yard = r.state.yard).full, r.state.full)
    }

    @Test
    fun `기분이 바뀌어도 장면을 안 끊고 자는 캐릭터는 깨고 나서 받는다`() {
        val r = Rig()
        r.place("책")
        r.tap("책")
        r.until("쥔다") { r.look.role == "쥐고 놂" && r.look.shown }
        r.mascot.mood = "허둥"
        r.mascot.moodAt = Long.MAX_VALUE / 2
        r.stage.tick(r.now + 33)
        r.mascot.step(r.cx, r.cy, r.u, r.w, r.h)
        assertEquals("쥐고 놂", r.look.role)
        r.rest()
        r.stage.hidden(); r.stage.shown()
        r.stage.place("사과", -16f)
        fun sleepy() { r.mascot.mood = "잠"; r.now += 33; r.stage.tick(r.now); r.mascot.step(r.cx, r.cy, r.u, r.w, r.h); r.mascot.draw(Canvas(r.bmp), r.cx, r.cy, r.u, 1, 2, 3, 4, 5, 6, 7) }
        repeat(100) { sleepy() }
        val b = r.look.things.getValue("사과")
        r.stage.touch(MotionEvent.ACTION_DOWN, r.px(b.cx), r.py(b.cy), r.now)
        r.stage.touch(MotionEvent.ACTION_UP, r.px(b.cx), r.py(b.cy), r.now)
        val seen = LinkedHashSet<String>()
        repeat(400) { sleepy(); if (r.look.shown) seen += r.look.role }
        assertEquals(listOf("깸", "걷기", "먹음"), seen.toList().take(3))
    }

    @Test
    fun `새 한 일은 걸음이 끝나는 대로 가벼운 걸음이면 바로`() {
        val r = Rig()
        r.place("물음표", -14f)
        r.place("사과", -25f)
        r.tap("물음표")
        r.until("생각", 10.0) { r.look.role == "생각" && r.look.shown }
        r.tap("사과")
        assertEquals("무거운 걸음은 안 끊는다", "생각", r.look.role)
        r.until("잇는다", 12.0) { r.state.full == 1 }
        r.until("끝") { r.look.act.isEmpty() }
        r.place("책", -14f)
        r.place("하드", 14f)                               // 놀고 있었으니 톡 안 해도 걸어간다
        r.until("걷는 중", 5.0) { r.look.role == "걷기" && r.look.shown }
        r.tap("책")
        r.frame(2)
        assertEquals("가벼운 걸음은 바로 넘어간다", "책", r.look.target)
    }

    @Test
    fun `캐릭터 톡은 장면을 접고 원래 반응을 보인 뒤 돌아간다`() {
        val r = Rig()
        r.place("종", -14f)
        r.tap("종")
        r.until("하트", 10.0) { r.look.role == "하트" && r.look.shown }
        r.tapBody()
        assertTrue(r.look.act.isEmpty())
        assertEquals("놀람", r.mascot.motion())
        assertNull(r.mascot.buddy!!.playing)
        assertTrue("물건은 그대로", "종" in r.look.things)
        r.rest()
        near("제자리", r.look.x, r.mascot.playHome)
    }

    @Test
    fun `두 번 톡과 쓸기는 장면을 접는다`() {
        for (what in listOf<(Mascot) -> Unit>({ it.press(); it.release(); it.press(); it.doubleTap(); it.release() }, { it.rub() }, { it.feed() })) {
            clean()
            val r = Rig()
            r.place("물음표", -14f)
            r.tap("물음표")
            r.until("생각", 10.0) { r.look.role == "생각" && r.look.shown }
            what(r.mascot)
            r.frame(2)
            assertTrue(r.look.act.isEmpty())
            assertNull(r.mascot.buddy!!.playing)
            assertTrue(r.mascot.motion() in setOf("깡충", "간지럼", "먹기"))
            r.rest()
        }
    }

    @Test
    fun `홈은 톡만 된다`() {
        val r = Rig(Hands.TAP)
        r.place("사과", -12f)
        val b = r.look.things.getValue("사과")
        assertFalse("빈 곳은 안 받는다", r.stage.touch(MotionEvent.ACTION_DOWN, r.px(30f), r.py(-60f), r.now))
        assertTrue(r.stage.touch(MotionEvent.ACTION_DOWN, r.px(b.cx), r.py(b.cy), r.now))
        r.stage.touch(MotionEvent.ACTION_MOVE, r.px(b.cx + 20), r.py(b.cy - 20), r.now + 50)
        r.frame()
        assertEquals("안 끌린다", "", r.look.hands)
        r.until("누르는 순간 준 것이다", 12.0) { r.state.full == 1 }
        r.rest()
        r.wear("곰")
        val l = r.look
        r.down(l.x, l.y - 6f)
        r.sec(3.0)
        assertEquals("꾹 벗기는 없다", "곰", store.outfit())
        r.up(l.x, l.y - 6f)
        r.rest()
        r.wear("날개")
        r.mascot.dragStart()
        r.mascot.dragTo(r.px(0f), r.py(-40f))
        r.frame()
        r.mascot.dragEnd(0f, 0f)
        r.frame()
        assertEquals("놓는 자리도 안 본다", "", r.look.act)
    }

    @Test
    fun `그림이 아직 안 펼쳐졌으면 지금 그림으로 기다린다`() {
        import()
        val r = Rig(fresh = false)
        r.place("책")
        r.rest()
        val files = r.stage.play.items.getValue("책").roles.getValue("쥐고 놂").map { it.file }
        Buddy.Sheets.drop(999, emptyList())
        r.mascot.buddy!!.letGo()
        for (f in files) assertFalse(Buddy.Sheets.ready(f))
        r.tap("책")
        val end = System.currentTimeMillis() + 10_000
        while (r.look.role != "쥐고 놂" || !r.look.shown) {
            assertTrue(System.currentTimeMillis() < end)
            r.frame()
            Thread.sleep(2)
        }
        assertSame(files[0].path, r.mascot.buddy!!.playing!!.file.path)
    }

    // ================================================================ 끌기 · 던지기
    @Test
    fun `먹을 것을 들면 쫓아오고 캐릭터에 놓으면 먹는다`() {
        val r = Rig()
        r.place("사과", -25f)
        r.rest()
        r.carry("사과", 15f, -4f)
        assertEquals("사과", r.look.hands)
        val b = r.look.things.getValue("사과")
        near("손끝 위에 뜬다", b.b, -5f, 0.2f)
        val x0 = r.look.x
        r.sec(1.0)
        assertTrue("쫓아온다: $x0 → ${r.look.x}", r.look.x > x0 + 4f || abs(r.look.x - 15f) < 4f)
        r.sec(3.0)
        r.drop(15f, -4f)
        r.until("먹는다", 6.0) { r.state.full == 1 }
        assertEquals(listOf("먹음"), r.roles.takeLast(1))
        r.rest()
    }

    @Test
    fun `먹을 것이 아니면 바라보기만 하고 그냥 놓으면 떨어져 선다`() {
        val r = Rig()
        r.place("책", -25f)
        r.rest()
        r.carry("책", 20f, -14f)
        r.sec(1.0)
        near("안 쫓는다", r.look.x, r.mascot.playHome)
        assertEquals("보는 쪽", 1, r.mascot.facing)
        r.acts.clear()
        r.drop(20f, -14f)
        r.until("선다", 2.0) { r.look.things.getValue("책").b >= PlayStage.FLOOR }
        r.until("놓임", 2.0) { "놓임" in r.acts }
        r.rest()
    }

    @Test
    fun `먹을 것을 바닥에 놓으면 걸어가 먹는다`() {
        val r = Rig()
        r.place("사과", -25f)
        r.rest()
        r.carry("사과", 25f, -10f, frames = 4)
        r.drop(25f, -10f)
        r.until("먹는다", 15.0) { r.state.full == 1 }
        assertTrue("걷기" in r.roles)
        r.rest()
    }

    @Test
    fun `던지면 뛰어가 먹고 마당 안에 선다`() {
        val r = Rig()
        r.place("사과", -20f)
        r.rest()
        val b = r.look.things.getValue("사과")
        r.down(b.cx, b.cy)
        for (i in 1..5) { r.frame(); r.move(b.cx + i * 14f, b.cy - i * 5f) }
        r.acts.clear()
        r.up(b.cx + 5 * 14f, b.cy - 25f)
        r.frame()
        r.until("던져짐", 1.0) { "던져짐" in r.acts }
        assertTrue("뛰기" in r.roles || r.look.role == "뛰기")
        r.until("먹는다", 15.0) { r.state.full == 1 }
        r.rest()
    }

    @Test
    fun `머리 위에 들고 있으면 조르다 토라진다`() {
        val r = Rig()
        r.place("사과", -25f)
        r.rest()
        r.carry("사과", 0f, -14f)
        r.until("올려다본다", 3.0) { r.look.role == "올려다봄" }
        r.until("조른다", 5.0) { r.look.role == "조름" }
        r.until("토라진다", 15.0) { r.look.role == "토라짐" && r.look.shown }
        assertEquals("토라짐", r.state.memory.last().result)
        r.drop(0f, -4f)
        r.until("주면 잠깐 거절하고 먹는다", 12.0) { r.state.full == 1 }
        assertTrue("거절" in r.roles)
        r.rest()
        // 내리면 바로 그만둔다
        r.place("하드", -25f)
        r.carry("하드", r.look.x, -14f)
        r.until("올려다본다", 4.0) { r.look.role == "올려다봄" }
        for (i in 1..5) { r.move(r.look.x + 28f, 3f); r.frame() }
        r.until("그만둔다", 2.0) { r.look.act.isEmpty() }
        r.drop(28f, 3f)
    }

    @Test
    fun `물건을 다른 물건 위에 놓으면 물건끼리`() {
        val r = Rig()
        r.place("덤불", -25f)
        r.place("사과", 12f)
        r.rest()
        val b = r.look.things.getValue("덤불")
        r.carry("사과", b.cx, b.cy + 1f)
        r.drop(b.cx, b.cy + 1f)
        r.until("숨어서 먹는다", 15.0) { r.state.full == 1 }
        assertTrue("물건끼리" in r.acts)
        assertTrue(r.look.gone)
        r.rest()
    }

    @Test
    fun `손가락을 빼앗기면 들고 있던 물건은 그 자리에서 떨어져 선다`() {
        val r = Rig()
        r.place("책", -25f)
        r.rest()
        r.carry("책", -22f, -20f)
        r.stage.touch(MotionEvent.ACTION_CANCEL, 0f, 0f, r.now)
        r.sec(1.5)
        val b = r.look.things.getValue("책")
        near("바닥", b.b, PlayStage.FLOOR, 0.05f)
        near("그 자리", b.cx, -22f)
    }

    @Test
    fun `한 번에 셋까지다`() {
        val r = Rig()
        for ((i, n) in listOf("책", "꽃", "돌", "바구니").withIndex()) r.place(n, -25f + i * 9)
        r.sec(1.0)
        assertEquals(setOf("꽃", "돌", "바구니"), r.look.things.keys)
    }

    // ================================================================ 캐릭터를 끌기
    @Test
    fun `캐릭터를 잡으면 장면을 접고 쥔 것을 내려놓는다`() {
        val r = Rig()
        r.place("책")
        r.tap("책")
        r.until("쥔다") { r.look.role == "쥐고 놂" && r.look.shown }
        r.carryBody(5f, -20f)
        assertTrue(r.look.act.isEmpty() && !r.look.hold)
        assertEquals("", r.state.held)
        assertEquals("끌림", r.mascot.motion())
        r.sec(1.0)
        near("책은 바닥", r.look.things.getValue("책").b, PlayStage.FLOOR, 0.05f)
        r.drop(5f, -20f)
        r.sec(3.0)
        near("원래대로 떨어져 돌아온다", r.look.y, PlayStage.FLOOR)
    }

    @Test
    fun `물건 위에 놓으면 올라탄다`() {
        for ((name, role) in listOf("그루터기" to "앉음", "구름" to "탐", "바구니" to "점프")) {
            clean()
            val r = Rig()
            r.place(name, -22f)
            r.rest()
            val b = r.look.things.getValue(name)
            r.carryBody(b.cx, PlayStage.FLOOR - 6f)
            r.drop(b.cx, PlayStage.FLOOR - 6f)
            r.until("$name → $role", 3.0) { r.look.act == "올라탐" && r.look.role == role }
            r.rest()
        }
    }

    @Test
    fun `뜨는 것이 있으면 높이서 놓아도 천천히 내려온다`() {
        val r = Rig()
        r.wear("날개")
        r.carryBody(4f, -26f)
        val high = r.look.y
        r.drop(4f, -26f)
        r.until("떠다닌다", 1.0) { r.look.role == "뜸" }
        assertTrue(high < PlayStage.FLOOR - 17f)
        r.until("내려앉는다", 12.0) { r.look.role == "내려앉음" }
        r.rest()
        near("바닥", r.look.y, PlayStage.FLOOR)
        // 우산을 쥐면 끌려도 안 놓는다
        clean()
        val s = Rig()
        s.place("우산")
        s.tap("우산")
        s.until("쥔다") { s.state.held == "우산" && s.look.shown }
        s.carryBody(4f, -26f)
        assertEquals("우산", s.state.held)
        s.drop(4f, -26f)
        s.until("천천히", 1.0) { s.look.role == "쥐고 놂" && s.look.act == "떨어뜨림" }
        s.rest()
    }

    @Test
    fun `맨몸이면 높이서 놓거나 던져도 원래대로다`() {
        val r = Rig()
        r.carryBody(4f, -26f)
        r.drop(4f, -26f)
        assertFalse(r.look.hold)
        r.until("착지", 4.0) { r.look.y >= PlayStage.FLOOR - 0.01f }
        r.sec(4.0)
        r.mascot.dragStart()
        r.mascot.dragTo(r.px(0f), r.py(-10f))
        r.mascot.dragEnd(900f, -900f)
        r.frame()
        assertEquals("날아감", r.mascot.motion())
    }

    @Test
    fun `오른쪽 끝에 놓으면 옷장이 나오고 왼쪽 끝에 놓으면 물건이 차례로 나온다`() {
        val r = Rig()
        r.carryBody(33f, 2f)
        r.drop(33f, 2f)
        assertTrue(r.look.closet.on)
        r.until("비켜 선다", 4.0) { r.look.x + 6.5f <= r.look.shut.l + 0.1f }
        r.until("내려간다", 12.0) { !r.look.closet.seen }
        r.rest()
        val turn = PlayRules.inTurn(r.stage.play)
        for (name in turn.take(2)) {
            r.sec(2.0)
            r.carryBody(-34f, 2f)
            r.drop(-34f, 2f)
            assertTrue("$name: ${r.look.things.keys}", name in r.look.things)
            r.rest()
        }
        assertEquals(turn[1], store.note(PlayStore.LEFT_TURN, ""))
    }

    @Test
    fun `옷장의 옷은 끌어다 줘도 입고 서랍 속 물건은 꺼내 들 수 있다`() {
        val r = Rig()
        r.carryBody(33f, 2f)
        r.drop(33f, 2f)
        openCloset(r)
        val o = r.look.opened!!
        val i = r.stage.play.outfits.keys.indexOf("우비")
        r.drag(o.slots[i].cx, o.slots[i].cy, 0f, -20f)
        assertEquals("우비", r.look.hands)
        r.drop(0f, -20f)
        r.sec(0.5)
        assertEquals("빈 데 놓으면 옷장으로 돌아간다", "", r.state.outfit)
        assertTrue("우비" !in r.look.things)
        r.drag(o.slots[i].cx, o.slots[i].cy, r.look.x, 0f)
        r.drop(r.look.x, 0f)
        r.until("입는다", 6.0) { r.state.outfit == "우비" }
        r.until("끝", 6.0) { r.look.act.isEmpty() }
        r.tapAt(o.drawer!!.cx, o.drawer!!.cy)
        val (name, box) = r.look.goods[1]                  // 0 은 먹을 것이라 놓자마자 먹는다
        r.drag(box.cx, box.cy, -28f, -16f)
        assertEquals(name, r.look.hands)
        r.drop(-28f, -16f)
        r.sec(1.0)
        assertTrue(name in r.look.things)
    }

    @Test
    fun `폭이 넓은 기기에서도 옷장과 물건이 마당 안에 선다`() {
        for (w in listOf(720f, 1080f, 2208f)) {
            clean()
            val r = Rig(w = w)
            r.carryBody(33f, 2f)
            r.drop(33f, 2f)
            openCloset(r)
            r.sec(3.0)
            val o = r.look.opened!!
            val f = PlayStage.fieldOf(r.cx, r.cy, r.u, r.w, r.h).box
            assertTrue("$w: ${o.box} ⊄ $f", o.box.l >= f.l && o.box.r <= f.r + 0.01f && o.box.t >= f.t)
            assertTrue("캐릭터도 안", r.look.x - 6.5f >= f.l - 0.01f)
        }
    }

    @Test
    fun `아무렇게나 만져도 안 갇히고 평소 그림이 안 낀다`() {
        for (hands in Hands.values()) for (seed in 1..6) {
            clean()
            val r = Rig(hands, Fixed(0.3))
            val rnd = kotlin.random.Random(seed)
            fun spot(): Pair<Float, Float> {
                val all = r.look.things.values.toList()
                return when (rnd.nextInt(4)) {
                    0 -> r.look.x to r.look.y - 9f
                    1 -> if (all.isEmpty()) 0f to 0f else all[rnd.nextInt(all.size)].let { it.cx to it.cy }
                    2 -> r.look.shut.let { it.cx to it.cy }
                    else -> rnd.nextFloat() * 80f - 40f to rnd.nextFloat() * 50f - 44f
                }
            }
            val names = r.stage.play.items.keys.toList()
            repeat(150) {
                r.dice.u = rnd.nextDouble()
                if (hands != Hands.WEAR && rnd.nextInt(3) == 0) r.stage.place(names[rnd.nextInt(names.size)], rnd.nextFloat() * 60f - 30f)
                if (hands == Hands.WEAR && rnd.nextInt(20) == 0) r.wear(r.stage.play.outfits.keys.random(rnd), 5.0)
                val (x, y) = spot()
                val (tx, ty) = spot()
                when (rnd.nextInt(5)) {
                    0, 1 -> r.tapAt(x, y)
                    2 -> if (hands == Hands.TAP) r.tapAt(x, y) else {
                        r.drag(x, y, tx, ty, 1 + rnd.nextInt(12))
                        if (rnd.nextInt(6) == 0) { r.stage.touch(MotionEvent.ACTION_CANCEL, 0f, 0f, r.now); r.up(tx, ty) } else r.drop(tx, ty)
                    }
                    3 -> { r.down(x, y); r.sec(rnd.nextDouble() * 2); r.up(x, y) }
                    else -> if (rnd.nextInt(12) == 0) { r.stage.hidden(); r.away(100.0); r.stage.shown() } else r.sec(rnd.nextDouble() * 4)
                }
                r.frame(1 + rnd.nextInt(20))
                val l = r.look
                val why = "$hands $seed · $it · ${r.text()}"
                assertTrue(why, l.y.isFinite() && l.x.isFinite() && abs(l.x) < 60f && l.y <= PlayStage.FLOOR + 0.01f)
                assertTrue(why, l.things.size <= 4 && l.things.values.all { b -> b.cx.isFinite() && b.b <= PlayStage.FLOOR + 14f })
                assertEquals(why, 0, r.bare)
            }
            r.stage.play.items.keys.size
            r.dice.u = 0.99
            r.until("$hands $seed · 놓아준다", 90.0) { !r.look.hold && r.look.act.isEmpty() && !r.mascot.playBusy() }
            assertFalse(r.state.rain)
            r.stage.detach()
        }
    }

    // ================================================================ 비
    @Test
    fun `탈 것을 잡고 흔들면 비가 오고 젖고 캐릭터를 흔들면 마른다`() {
        val r = Rig()
        r.place("양털 구름", -20f)
        r.rest()
        r.carry("양털 구름", -10f, -16f)
        var x = -10f
        for (i in 0 until 40) { x = if (i / 2 % 2 == 0) 8f else -14f; r.frame(2); r.move(x, -16f) }
        r.until("비구름이 된다", 3.0) { "비구름" in r.look.things }
        r.drop(x, -16f)
        r.until("비가 온다", 6.0) { r.state.rain && r.look.raining }
        assertTrue("허겁지겁" in r.roles)
        assertTrue(r.state.wet > 30)
        r.sec(2.0)
        near("구름이 따라온다", r.look.things.getValue("비구름").cx, r.look.x, 11f)
        assertTrue("떠 있다", r.look.things.getValue("비구름").b < PlayStage.FLOOR - 13f)
        r.until("그친다", 15.0) { !r.state.rain }
        r.rest()
        assertTrue("아직 젖었다", r.state.wet > 0)
        r.carryBody(0f, -10f)
        for (i in 0 until 40) { r.frame(2); r.move(if (i / 2 % 2 == 0) 14f else -14f, -10f); if (r.state.wet == 0.0) break }
        assertEquals("마른다", 0.0, r.state.wet, 0.0)
        assertTrue("물이 튄다", r.look.bits > 0)
    }

    @Test
    fun `비가 오면 숨을 곳으로 뛰고 가리는 것을 쥐었으면 쓴다`() {
        val r = Rig()
        r.place("덤불", -25f)
        r.rest()
        r.place("비구름", 5f)
        assertFalse("그냥 떠 있으면 비가 안 온다", r.state.rain)
        r.tap("비구름")
        r.until("비", 8.0) { r.look.role == "허겁지겁" && r.state.rain }
        r.until("숨는다", 10.0) { r.look.gone }
        r.until("그치면 나온다", 20.0) { !r.state.rain && !r.look.gone }
        r.rest()
        clean()
        val s = Rig()
        s.place("우산", -14f)
        s.tap("우산")
        s.until("쥔다") { s.state.held == "우산" && s.look.act.isEmpty() }
        s.place("비구름", 14f)
        s.carry("비구름", s.look.x, -18f)
        s.drop(s.look.x, -18f)
        s.until("가린다", 8.0) { s.look.role == "가림" }
        assertEquals("안 젖는다", 0.0, s.state.wet, 0.0)
        s.rest()
    }

    @Test
    fun `비구름을 자라는 것 위에 놓으면 자란다`() {
        val r = Rig()
        r.place("새싹", -25f)
        r.rest()
        r.place("비구름", 10f)
        val b = r.look.things.getValue("새싹")
        r.carry("비구름", b.cx, -8f)
        r.drop(b.cx, -8f)
        r.until("자란다", 8.0) { "꽃" in r.look.things }
        assertFalse("새싹" in r.look.things)
    }

    @Test
    fun `비가 오는 채로 숨기면 다 그친다`() {
        val r = Rig()
        r.place("비구름", 5f)
        r.carry("비구름", r.look.x, -18f)
        r.drop(r.look.x, -18f)
        r.until("비", 8.0) { r.look.raining }
        r.stage.hidden()
        assertFalse(r.state.rain || r.look.raining)
        assertEquals(0.0, r.state.wet, 0.0)
    }

    companion object {
        private var packed: File? = null
        private const val NAME = "시험떡"
        private const val GONE_STAGE = "놀이가 없으면 무대도 없다"
        private const val TRAIL_CLAUDI = "e9a62cbae2c3d038"
        private const val TRAIL_PLAIN = "e690636dd259d6a9"
    }
}
