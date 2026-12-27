package com.kyijgnes.cooldown.play

import com.kyijgnes.cooldown.play.Yard.Body
import com.kyijgnes.cooldown.play.Yard.Box
import com.kyijgnes.cooldown.play.Yard.Cloth
import com.kyijgnes.cooldown.play.Yard.ClosetState
import com.kyijgnes.cooldown.play.Yard.Dot
import com.kyijgnes.cooldown.play.Yard.Field
import com.kyijgnes.cooldown.play.Yard.Hit
import com.kyijgnes.cooldown.play.Yard.PX
import com.kyijgnes.cooldown.play.Yard.Part
import com.kyijgnes.cooldown.play.Yard.Span
import com.kyijgnes.cooldown.play.Yard.Stood
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import kotlin.math.abs
import kotlin.math.sin

/**
 * 놀이터의 자리 셈. PC `pc/tests/test_things.py` 의 Tk 없는 사례를 옮겼다: PC 숫자를 그대로 쓰고 [px] 로 칸이 되게 한다.
 * 안드로이드 없이 돈다 (Robolectric 을 안 쓴다).
 */
class YardTest {
    private fun px(v: Number) = v.toFloat() * PX
    private fun box(l: Number, t: Number, r: Number, b: Number) = Box(px(l), px(t), px(r), px(b))
    private fun field(floor: Number, left: Number, right: Number, b: Box = SCREEN) = Field(px(floor), px(left), px(right), b)

    private val SCREEN = box(0, 0, 1920, 1080)
    private val FIELD = field(1032, 1000, 1460)
    private val WHO = box(1300, 986, 1340, 1032)

    /** 폭 1080px 폰의 놀이터: 73칸 폭, 바닥 위로 50칸. */
    private val STAGE = Field(50f, 0f, 73f, Box(0f, 0f, 73f, 53f))

    private fun near(want: Float, got: Float, by: Float = 0.01f) = assertEquals(want, got, by)
    private fun same(want: Box, got: Box) {
        near(want.l, got.l); near(want.t, got.t); near(want.r, got.r); near(want.b, got.b)
    }

    /** 바닥에 설 때까지 걸린 초. 그동안 위·옆으로 안 나간다. */
    private fun go(b: Body, f: Field = FIELD): Float {
        for (i in 1..200) {
            if (Yard.stepBody(b, DT, f.floor)) return i * DT
            assertTrue("위로 나감 ${b.box.t}", b.box.t >= f.box.t - PX)
            assertTrue("옆으로 나감 ${b.x}", b.x in f.box.l..f.box.r)
        }
        throw AssertionError("안 멎음")
    }

    // ---------------------------------------------------------------- 마당과 자리
    @Test
    fun `오른쪽 끝은 옷장 몫으로 비운다`() {
        val s = Yard.yard(FIELD, px(30), px(38))
        assertTrue(s.hi + px(15) + Yard.CLOSET_GAP <= Yard.closetBox(FIELD, px(38), px(44)).l + 0.001f)
        near(px(1015), Yard.yard(FIELD, px(30)).lo)
        near(px(1445), Yard.yard(FIELD, px(30)).hi)
        val tiny = Yard.yard(field(0, 0, 40), px(30), px(38))
        near(tiny.lo, tiny.hi, 0f)
    }

    @Test
    fun `다른 물건을 비켜 가장 가까운 빈자리에 선다`() {
        val all = Span(0f, px(200))
        near(px(100), Yard.clearX(px(100), px(20), all, emptyList()))
        val x = Yard.clearX(px(100), px(20), all, listOf(Stood(px(104), px(20))))
        assertTrue(abs(x - px(104)) >= px(20) && abs(x - px(100)) < px(20))
        near(px(10), Yard.clearX(px(5), px(20), Span(px(10), px(12)), listOf(Stood(px(10), px(20)))))   // 자리가 없으면 끝만 맞춘다
    }

    @Test
    fun `옷장이 자리를 차지해도 물건이 안 겹친다`() {
        val w = px(18)
        val span = Yard.yard(STAGE, w, px(38))
        val stood = ArrayList<Stood>()
        repeat(3) { stood += Stood(Yard.clearX(73f - it * 2, w, span, stood), w) }
        val xs = stood.map { it.x }.sorted()
        assertTrue(xs.zipWithNext().all { (a, b) -> b - a >= w - PX })
        assertTrue(xs.last() + w / 2 + Yard.CLOSET_GAP <= Yard.closetBox(STAGE, px(38), px(44)).l + 0.001f)
    }

    @Test
    fun `저절로 생기는 자리는 캐릭터 왼쪽이고 홈에서는 바로 옆이다`() {
        for (r in listOf(0f, 0.5f, 1f)) {
            val x = Yard.spawnX(STAGE, 36.5f, 13f, 6f, r)
            assertTrue(x in 6f..23.5f)
        }
        near(6f, Yard.spawnX(STAGE, 8f, 13f, 6f, 1f))                       // 왼쪽에 자리가 없으면 왼쪽 끝
        val who = Box(30f, 37f, 40f, 50f)
        val left = Yard.besideX(STAGE, who, 6f)
        assertTrue(left + 3 <= who.l && who.cx - left <= who.w * 1.5f)
        val edge = Box(1f, 37f, 11f, 50f)
        val right = Yard.besideX(STAGE, edge, 6f)
        assertTrue(right - 3 >= edge.r && right - edge.cx <= edge.w * 1.5f)
    }

    // ---------------------------------------------------------------- 몸
    @Test
    fun `알려 준 때에 알려 준 자리로 떨어진다`() {
        val speeds = listOf(0 to 0, -3000 to -900, 4000 to -2000, 900 to 300, -4000 to 4000, 0 to -4000)
        for ((vx, vy) in speeds) for (y in listOf(40, 700, 1060)) {      // 화면 위 · 가운데 · 바닥 아래
            val b = Body(px(1200), px(y), px(24), px(26))
            val sec = Yard.launch(b, FIELD, px(vx), px(vy)) { Yard.clamp(it, px(1015), px(1380)) }
            val land = b.land
            assertTrue(land in px(1015)..px(1380))
            near(sec, go(b), 2 * DT)
            near(land, b.x, 0f); near(FIELD.floor, b.y, 0f); near(0f, b.vx, 0f); near(0f, b.vy, 0f)
        }
    }

    @Test
    fun `그냥 놓으면 똑바로 떨어진다`() {
        val b = Body(px(1200), px(700), px(24), px(26))
        Yard.launch(b, FIELD) { it }
        near(0f, b.vx, 0f)
        go(b)
        near(px(1200), b.x, 0f)
    }

    @Test
    fun `바닥 아래에서 놓으면 바닥 위로 올라와 선다`() {
        val top = field(48, 300, 760)
        val b = Body(px(500), px(800), px(24), px(26))
        Yard.launch(b, top) { it }
        go(b, top)
        near(top.floor, b.y, 0f)
    }

    @Test
    fun `손 빠르기는 놓기 직전만 본다`() {
        val trail = listOf(Dot(0, 0f, 0f), Dot(950, 0f, 0f), Dot(1000, px(100), px(-50)))
        val v = Yard.handSpeed(trail, 1000)
        near(px(2000), v.first, 0.1f); near(px(-1000), v.second, 0.1f)
        assertTrue(Yard.thrown(v))
        assertEquals("멈췄다 놓음", 0f to 0f, Yard.handSpeed(trail, 2000))
        assertEquals(0f to 0f, Yard.handSpeed(listOf(Dot(1000, 5f, 5f)), 1000))
        val late = trail.map { Dot(it.ms + 900_000_000L, it.x, it.y) }      // 켠 지 열흘 된 폰의 시계
        near(px(2000), Yard.handSpeed(late, 900_001_000L).first, 0.1f)
    }

    @Test
    fun `꺼낸 옷은 정한 시간 안에 제자리로 돌아간다`() {
        near(0f, Yard.homeward(0f), 0f)
        assertTrue(Yard.homeward(Yard.HOME_SEC / 2) > 0.5f)
        near(1f, Yard.homeward(1f), 0f)
    }

    // ---------------------------------------------------------------- 판정
    @Test
    fun `캐릭터에 닿음과 머리 위`() {
        assertTrue(Yard.touch(box(1335, 1000, 1360, 1030), WHO, Yard.NEAR))
        assertFalse(Yard.touch(box(1200, 1000, 1225, 1030), WHO, Yard.NEAR))
        assertTrue(Yard.overHead(box(1310, 930, 1334, 956), WHO))
        assertFalse("몸에 겹침은 준 것", Yard.overHead(box(1310, 990, 1334, 1016), WHO))
        assertFalse("너무 높음", Yard.overHead(box(1310, 800, 1334, 826), WHO))
        assertFalse(Yard.overHead(box(1100, 930, 1124, 956), WHO))
    }

    @Test
    fun `작은 물건도 손끝 크기만큼 넓게 눌리고 가까운 것이 이긴다`() {
        val a = Box(10f, 45f, 15f, 50f)
        val b = Box(17f, 45f, 22f, 50f)
        assertEquals(0, Yard.pressed(listOf(a, b), 8.6f, 47f, 9.7f))
        assertNull(Yard.pressed(listOf(a, b), 5f, 47f, 9.7f))
        assertEquals("둘 다 닿으면 가까운 것", 1, Yard.pressed(listOf(a, b), 16.5f, 47f, 9.7f))
        assertEquals("큰 것은 제 크기대로", 0, Yard.pressed(listOf(Box(0f, 0f, 40f, 40f)), 39f, 1f, 9.7f))
    }

    @Test
    fun `캐릭터를 놓은 자리의 물건`() {
        val boxes = listOf(box(1200, 1008, 1224, 1032), box(1316, 1008, 1340, 1032))
        assertEquals(1, Yard.under(boxes, WHO))
        assertNull(Yard.under(boxes, WHO.move(px(200), 0f)))
    }

    @Test
    fun `머리 위에 들면 한 번만 알리고 벗어났다 오면 다시 센다`() {
        val h = Yard.HeadHold()
        fun hold(from: Long, sec: Int, over: Boolean) = (0..sec * 25).count { h.tick(over, from + it * 40L) }
        assertEquals(1, hold(5_000_000_000L, 2, true))
        assertEquals(0, hold(5_000_002_100L, 1, false))
        assertEquals(1, hold(5_000_003_200L, 2, true))
        assertFalse("0.8초가 안 됨", Yard.HeadHold().let { it.tick(true, 0); it.tick(true, 700) })
    }

    @Test
    fun `물건을 세게 흔들어야 흔든 것이고 한 번만 알린다`() {
        fun shake(amp: Float, hz: Float) = Yard.ItemShake().let { s ->
            (0 until 240).count { s.feed(amp * sin(2 * Math.PI * hz * it / 60).toFloat(), 0f, it * 1000L / 60) }
        }
        assertEquals(1, shake(15f, 3.5f))
        assertEquals("잔떨림", 0, shake(3f, 5f))
        assertEquals("천천히 옮김", 0, shake(20f, 0.5f))
        val s = Yard.ItemShake()                                           // 두 번 휘두르고 한참 쉬기를 되풀이
        assertEquals(0, (0 until 1200).count {
            s.feed(if (it % 200 < 40) 15f * sin(2 * Math.PI * 3 * it / 60).toFloat() else 0f, 0f, it * 1000L / 60)
        })
    }

    // ---------------------------------------------------------------- 옷장 자리
    @Test
    fun `옷은 장 안에 안 겹치게 걸리고 누른 옷이 골라진다`() {
        val slots = Yard.rack(List(7) { 0.8f }, 218f, 150f, px = 1f)
        assertEquals(7, slots.size)
        slots.forEachIndexed { i, s ->
            assertTrue(s.l >= 0 && s.t >= 0 && s.r <= 218 && s.b <= 150)
            assertTrue(slots.drop(i + 1).none { Yard.touch(s, it) })
            assertEquals(i, Yard.pickSlot(slots, s.cx, s.cy, 4f))
        }
        assertNull(Yard.pickSlot(slots, 1f, 1f, 4f))
        same(Box(30f, 50f, 70f, 90f), Yard.rack(listOf(1f), 218f, 150f, listOf(floatArrayOf(50f, 90f, 40f)), 1f)[0])
        assertTrue(Yard.rack(emptyList(), 218f, 150f).isEmpty())
    }

    @Test
    fun `열린 장은 화면 안에 있고 자리가 있으면 캐릭터를 안 가린다`() {
        val shut = Yard.closetBox(FIELD, px(38), px(44))
        same(box(1422, 988, 1460, 1032), shut)
        same(box(1422, 882, 1640, 1032), Yard.openBox(shut, px(218), px(150), SCREEN))
        val edge = Yard.closetBox(field(1032, 1460, 1920), px(38), px(44))
        val who = box(1840, 986, 1880, 1032)
        val open = Yard.openBox(edge, px(218), px(150), SCREEN, who)
        near(px(1920), open.r)
        assertTrue(open.b <= who.t && !Yard.touch(open, who))
        val top = Yard.closetBox(field(48, 300, 760), px(38), px(44))
        near(0f, Yard.openBox(top, px(218), px(150), SCREEN).t)
    }

    /** 팩에 든 것과 같은 꼴의 열린 장: 741×510 그림, 아래쪽 서랍, 칸 여섯. */
    private fun shape(pulledH: Float = 510f) = Yard.OpenShape(741f, 510f, 150f, floatArrayOf(57f, 408f, 564f, 63f),
        List(6) { floatArrayOf(124f + 86 * it, 444f, 54f) }, pulledH)

    private val clothes = listOf(Cloth(0.8f, floatArrayOf(155f, 282f, 165f)), Cloth(1f, floatArrayOf(339f, 282f, 165f)))

    @Test
    fun `열린 장은 놀이터 높이와 폭을 안 넘고 자리도 같이 준다`() {
        val shut = Yard.closetBox(STAGE, px(38), px(44))
        val full = Yard.openCloset(STAGE, shut, shape(), clothes)
        near(px(150), full.box.h)
        near(73f, full.box.r); near(50f, full.box.b)
        val stages = listOf(
            Field(32f, 0f, 73f, Box(0f, 0f, 73f, 35f)),                     // 낮은 놀이터 (폭이 넓은 기기)
            Field(50f, 0f, 50f, Box(0f, 0f, 50f, 53f)),                     // 좁은 놀이터
        )
        for (f in stages) for (sh in listOf(shape(), shape(600f))) {
            val o = Yard.openCloset(f, Yard.closetBox(f, px(38), px(44)), sh, clothes)
            assertTrue(o.box.h < px(150))
            for (b in listOf(o.box) + o.slots + o.drawer!! + o.goods(List(6) { 1f })) {
                assertTrue("$b", b.l >= f.box.l && b.r <= f.box.r && b.t >= f.box.t && b.b <= f.floor + 0.01f)
            }
            near(741f / 510f, o.box.w / o.box.h)
            val k = o.box.h / 510f
            near(o.box.l + 155 * k, o.slots[0].cx); near(o.box.t + 282 * k, o.slots[0].b); near(165 * k, o.slots[0].h)
            near(o.box.t + 408 * k, o.drawer!!.t)
        }
    }

    @Test
    fun `열린 장에서 누른 것`() {
        val o = Yard.openCloset(STAGE, Yard.closetBox(STAGE, px(38), px(44)), shape(), clothes)
        for (i in 0..1) assertEquals(Hit(Part.CLOTH, i), o.at(o.slots[i].cx, o.slots[i].cy))
        assertEquals(Hit(Part.CLOSE), o.at(o.closeMark().cx, o.closeMark().cy))
        assertEquals("문", Hit(Part.CLOSE), o.at(o.box.l + 0.5f, o.box.b - 0.5f))
        assertNull(o.at(o.box.l - 1, o.box.cy))
        val d = o.drawer!!
        assertEquals(Hit(Part.DRAWER), o.at(d.cx, d.cy))
        val goods = o.goods(List(6) { 1f })
        assertEquals(6, goods.size)
        assertEquals(Hit(Part.GOOD, 4), o.at(goods[4].cx, goods[4].cy, goods))
        assertEquals("물건이 빠진 칸은 서랍", Hit(Part.DRAWER), o.at(goods[4].cx, goods[4].cy, goods.take(3)))
        assertEquals("다 빼도 서랍은 서랍", Hit(Part.DRAWER), o.at(d.cx, d.cy, emptyList()))
    }

    @Test
    fun `서랍 속 물건은 넓어도 옆 물건에 안 닿는다`() {
        val o = Yard.openCloset(STAGE, Yard.closetBox(STAGE, px(38), px(44)), shape(), clothes)
        val wide = o.goods(List(6) { 3f })
        assertTrue(wide.zipWithNext().all { (a, b) -> a.r < b.l })
        near(3f, wide[0].w / wide[0].h)
        assertEquals("칸보다 많으면 남는 것은 뺀다", 6, o.goods(List(9) { 1f }).size)
    }

    @Test
    fun `네모 장은 옷 수에 맞고 옷이 안에 든다`() {
        for (n in listOf(1, 3, 4, 7, 8)) {
            val s = Yard.plainShape(n)
            near(if (n <= 4) 66f else 112f, s.h, 0f)
            val o = Yard.openCloset(STAGE, Yard.closetBox(STAGE, px(38), px(44)), s, List(n) { Cloth(0.75f) })
            assertEquals(n, o.slots.size)
            near(px(s.h), o.box.h)
            for (b in o.slots) assertTrue(b.l >= o.box.l + px(8) && b.t >= o.box.t + px(8) && b.r <= o.box.r - px(8) && b.b <= o.box.b - px(8))
            assertEquals(Hit(Part.CLOTH, n - 1), o.at(o.slots[n - 1].cx, o.slots[n - 1].cy))
            assertNull(o.drawer)
        }
        assertEquals("걸 옷이 없어도 장은 있다", 66f, Yard.plainShape(0).h)
    }

    @Test
    fun `옷장이 차지하는 폭은 열리면 넓어지고 머리 위로 올라가면 닫힌 폭이다`() {
        near(px(38), Yard.closetRoom(FIELD, px(38)))
        near(px(218), Yard.closetRoom(FIELD, px(38), box(1242, 882, 1460, 1032)))
        near(px(38), Yard.closetRoom(FIELD, px(38), box(1242, 800, 1460, 950)))
    }

    // ---------------------------------------------------------------- 옷장 오르내림
    private class Clock(var ms: Long = 0L)

    /** `sec` 초를 흘린다. 스스로 들어간 틱이 있었으면 참. */
    private fun run(st: ClosetState, at: Clock, sec: Double, busy: Boolean = false, each: () -> Unit = {}): Boolean {
        var left = false
        repeat(Math.round(sec / DT).toInt()) {
            at.ms += 40
            left = st.step(at.ms, DT, busy) || left
            each()
        }
        return left
    }

    @Test
    fun `옷장은 올라와 기다리다 스스로 내려간다`() {
        for (boot in listOf(0L, 5_000_000_000L)) {                          // 켠 지 오래된 시계에서도 같다
            val st = ClosetState()
            val at = Clock(boot)
            st.show()
            st.press(at.ms)
            assertFalse("덜 올라왔다", st.open)
            assertFalse(run(st, at, 0.52))
            near(1f, st.p, 0f)
            assertFalse(run(st, at, 7.2))
            assertTrue(st.on)
            assertTrue(run(st, at, 0.5))
            assertFalse(st.on)
            assertTrue("내려가는 동안은 보인다", st.seen)
            run(st, at, 0.6)
            assertEquals(0f, st.p); assertFalse(st.seen)
        }
    }

    @Test
    fun `열린 장은 마지막으로 만진 때부터 세고 옷을 든 동안은 기다린다`() {
        val st = ClosetState()
        val at = Clock()
        st.show()
        run(st, at, 1.0)
        st.press(at.ms)
        assertTrue(st.open)
        assertFalse(run(st, at, 9.5))
        assertFalse(run(st, at, 20.0, busy = true))
        assertTrue(st.open)
        repeat(4) { assertFalse(run(st, at, 8.0)); st.touched(at.ms) }
        assertTrue(st.open)
        assertTrue(run(st, at, 10.5))
        assertFalse(st.open)
    }

    @Test
    fun `손으로 닫으면 잠깐 보였다 내려가고 그 전에 누르면 다시 열린다`() {
        val st = ClosetState()
        val at = Clock()
        st.show(); run(st, at, 0.6); st.press(at.ms); run(st, at, 1.0)
        st.press(at.ms)
        assertFalse(st.open)
        run(st, at, 0.5)
        assertTrue(st.on)
        st.press(at.ms)
        run(st, at, 3.0)
        assertTrue(st.open)
        st.press(at.ms)
        assertTrue(run(st, at, 1.7))
        assertEquals(0f, st.p)
    }

    // ---------------------------------------------------------------- 비
    @Test
    fun `비는 지난번과 다른 것이 내리고 웅덩이는 시작한 자리에 남아 마른다`() {
        val r = Yard.Rain { 0 }
        assertFalse(r.seen)
        assertFalse("그림이 없으면 안 내린다", r.tick(DT, true, 0, 0, 5f))
        val kinds = ArrayList<Int>()
        repeat(4) {
            assertTrue(r.tick(DT, true, 3, 2, 10f + it))
            kinds += r.kind
            near(0f, r.poolSize, 0f)
            var size = 0f
            repeat(250) { r.tick(DT, true, 3, 2, 40f); assertTrue(r.poolSize >= size); size = r.poolSize }
            near(0.9f, size, 0f); near(10f + it, r.poolX, 0f); near(1f, r.alpha, 0f)
            repeat(50) { assertFalse(r.tick(DT, false, 3, 2, 40f)) }
            near(0.5f, r.alpha, 0.02f); assertTrue(r.seen)
            repeat(60) { r.tick(DT, false, 3, 2, 40f) }
            assertFalse(r.seen)
        }
        assertTrue("$kinds", kinds.zipWithNext().all { (a, b) -> a != b })
        r.tick(DT, true, 3, 2, 0f); r.tick(DT, false, 3, 2, 0f)
        assertFalse("웅덩이가 고이기 전에 그치면 바로 끝", r.seen)
        r.tick(DT, true, 1, 0, 0f)
        assertEquals("하나뿐이면 그것", 0, r.kind)
    }

    @Test
    fun `비는 구름 아래로 퍼지고 구름은 조금만 늦게 따라온다`() {
        val s = Yard.rainShape(30f, 10f, 20f, 50f)
        near(30 - 2 * Yard.RAIN_TOP, s[0]); near(30f, s[2]); near(20f, s[1])
        near(30 + Yard.RAIN_LOW, s[4]); near(50f, s[5]); near(30 - Yard.RAIN_LOW, s[6])
    }

    @Test
    fun `물방울은 튀었다 떨어져 사라지고 글자는 좌우 번갈아 오른다`() {
        val b = Yard.Bits { 0.5f }
        b.splash(10f, 13f)
        assertEquals(9, b.all.size)
        val top = b.all.minOf { it.y }
        b.step(DT)
        assertTrue(b.all.minOf { it.y } < top)
        repeat(14) { b.step(DT) }
        assertTrue(b.all.isEmpty())
        b.say("냠", 10f, 13f); b.say("냠", 10f, 13f)
        assertTrue(b.all[0].x * b.all[1].x < 0)
        val y = b.all[0].y
        b.step(DT)
        assertTrue(b.all[0].y < y)
        b.drip(10f, 13f, true)
        assertTrue("머리 위에서", b.all.last().y < -13f)
        b.clear()
        assertTrue(b.all.isEmpty())
    }

    // ---------------------------------------------------------------- 약속
    @Test
    fun `마당과 그림은 규칙도 자료도 캐릭터도 모른다`() {
        for (name in listOf("Yard", "PlayArt")) {
            val src = File("src/main/java/com/kyijgnes/cooldown/play/$name.kt").readText()
            for (word in listOf("PlayData", "PlayRules", "PlayWords", "PlayStore", "PlayStage", "Mascot(", "wallpaper", "BuddyPack")) {
                assertFalse("$name 이 $word 를 안다", word in src)
            }
            assertFalse("긴 짝대기", '\u2014' in src || '\u2013' in src)
            if (name == "Yard") assertFalse("안드로이드를 안다", "import android" in src)
        }
    }

    private companion object {
        const val DT = 0.04f
    }
}
