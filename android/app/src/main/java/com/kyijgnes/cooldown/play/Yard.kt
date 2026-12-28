package com.kyijgnes.cooldown.play

import com.kyijgnes.cooldown.sense.ShakeTurns
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * 폰 놀이터의 **자리 셈**: 마당 · 물건의 몸 · 던지기 · 닿음 · 옷장 자리와 오르내림 · 비가 내리는 자리 · 튀는 물방울.
 * PC `pc/windows/skins/things.py` 의 「Tk 없는 셈」과 `Closet` 의 자리, `rain.py`·`stage.py` 의 숫자를 옮긴 것이다.
 *
 * - 길이는 전부 **칸**(도트 한 칸, `Mascot` 과 같음)이고 y 는 아래로 자란다. PC px 하나가 [PX] 칸이다
 *   (PC 바 캐릭터 키 46px = 폰 `BUDDY_H` 13칸). 원점은 부르는 쪽이 정한다.
 * - 때는 ms(`Long`), 흐른 시간은 초(`Float`). 시계도 난수도 밖에서 받는다.
 * - ★ 안드로이드도, 놀이 자료·규칙도, 캐릭터도 모른다. 숫자만 받는다.
 */
object Yard {
    /** PC px 하나의 길이(칸). */
    const val PX = 13f / 46f

    // ---------------------------------------------------------------- 숫자 (PC 값 × PX, 폰에서 고칠 곳은 여기 하나)
    const val THINGS_MAX = 3               // 한 번에 살아 있는 물건 (홈은 하나, 꺼낸 옷은 안 셈)
    const val FADE_SEC = 0.6f              // 옅게 나타나고 사라지는 시간
    const val SLOP = 4 * PX                // 이만큼 넘게 움직여야 끈 것
    const val GRAVITY = 2600 * PX          // 칸/초²
    const val THROW_SPEED = 1100 * PX      // 이보다 빠르게 놓으면 던진 것 (칸/초)
    const val RISE_OVER = 24 * PX          // 바닥 아래에서 놓았을 때 바닥보다 더 떠오르는 높이
    const val NEAR = 10 * PX               // 캐릭터 네모에서 이만큼 밖까지 준 것으로 친다
    const val HEAD_SIDE = 26 * PX          // 머리 위로 치는 옆 여유와 높이
    const val HEAD_UP = 110 * PX
    const val HEAD_MS = 800L
    const val SHAKE_AT = 9f                // 흔든 것으로 치는 방향 바뀜 (`Mascot` 의 어질과 같은 문턱)
    const val SHAKE_COOL = 1.5f            // 초에 이만큼 식는다

    const val WALK = 75 * PX               // 칸/초
    const val RUN = 185 * PX
    const val HURRY = 150 * PX
    const val SOAR = 70 * PX
    const val REACH = 8 * PX               // 물건에 이만큼 가까우면 닿은 것
    const val CHASE_FAR = 40 * PX
    const val CHASE_NEAR = 12 * PX
    const val LIFT_UP = 46 * PX            // 받쳐 들어 떠오르는 높이 · 떠다니는 높이
    const val DRIFT_UP = 70 * PX
    const val EDGE = 24 * PX               // 마당 양 끝에서 이만큼 안에 놓으면 끝에 놓은 것
    const val CLOUD_UP = 26 * PX           // 비구름이 캐릭터 머리 위로 뜨는 높이

    const val CLOSET_GAP = 16 * PX         // 옷장 왼쪽에 비워 두는 폭
    const val CLOSET_SLIDE = 0.5f          // 다 올라오는 데 걸리는 초
    const val CLOSET_WAIT_MS = 8_000L      // 닫힌 채 안 누르면
    const val CLOSET_OPEN_MS = 10_000L     // 열린 채 마지막으로 만진 때부터
    const val CLOSET_BYE_MS = 900L         // 손으로 닫으면 이만큼 뒤 내려간다
    const val CLOSE_R = 9 * PX             // 닫기 × 동그라미의 반지름
    const val DRAWER_POP = -520 * PX       // 서랍 속 물건을 톡 했을 때 튀어나오는 빠르기
    const val HOME_SEC = 0.22f             // 꺼낸 옷이 옷장으로 돌아가는 시간
    const val CLOTH_KEY = 32f              // 자리가 안 적힌 옷의 높이 (PC px)
    const val CLOSET_KEY = 44f             // 팩에 그림이 없을 때의 닫힌 장 (PC px)
    const val CLOSET_W = 38f
    private const val PLAIN_PAD = 20f      // 네모 장: 테두리 몫과 옷 한 벌 몫 (PC px)
    private const val PLAIN_CELL = 46f
    private const val OPEN_ROOM = 1f       // 열린 장과 놀이터 가장자리 사이 (칸)

    fun clamp(v: Float, lo: Float, hi: Float) = min(hi, max(lo, v))

    // ================================================================ 마당

    /** 네모 (왼쪽 · 위 · 오른쪽 · 아래). */
    data class Box(val l: Float, val t: Float, val r: Float, val b: Float) {
        val w get() = r - l
        val h get() = b - t
        val cx get() = (l + r) / 2
        val cy get() = (t + b) / 2
        fun has(x: Float, y: Float) = x in l..r && y in t..b
        fun move(dx: Float, dy: Float) = Box(l + dx, t + dy, r + dx, b + dy)
    }

    /** 놀이 마당. `floor` 바닥선, `left`·`right` 양 끝, `box` 그릴 수 있는 네모(놀이터나 화면 전체). */
    data class Field(val floor: Float, val left: Float, val right: Float, val box: Box)

    /** 설 수 있는 가로 범위. */
    data class Span(val lo: Float, val hi: Float) {
        operator fun contains(x: Float) = x in lo..hi
    }

    /** 폭 `w` 인 것의 발 가운데가 설 수 있는 양 끝. `closetW` 를 주면 오른쪽 끝은 옷장 몫으로 비운다. */
    fun yard(field: Field, w: Float, closetW: Float = 0f): Span {
        val lo = field.left + w / 2
        val hi = field.right - (if (closetW > 0) closetW + CLOSET_GAP else 0f) - w / 2
        return if (hi >= lo) Span(lo, hi) else Span((lo + hi) / 2, (lo + hi) / 2)
    }

    /** 마당에 서 있는 것 하나 (발 가운데와 폭). */
    class Stood(val x: Float, val w: Float)

    /** 다른 것과 안 겹치는 가장 가까운 자리. 자리가 없으면 끝만 맞춘다. */
    fun clearX(x: Float, w: Float, span: Span, others: List<Stood>): Float {
        val at = clamp(x, span.lo, span.hi)
        fun hit(v: Float) = others.any { abs(v - it.x) < (w + it.w) / 2 - PX }
        if (!hit(at)) return at
        return others.flatMap { val d = (w + it.w) / 2 + 2 * PX; listOf(it.x - d, it.x + d) }
            .filter { it in span && !hit(it) }
            .minByOrNull { abs(it - at) } ?: at
    }

    /** 캐릭터 화면에서 저절로 생기는 물건의 자리: 왼쪽 끝과 캐릭터 집 사이. `r` 은 0~1 난수, `key` 는 물건 키. */
    fun spawnX(field: Field, home: Float, tall: Float, key: Float, r: Float): Float {
        val lo = field.left + key
        return lo + (max(lo, home - tall) - lo) * r
    }

    /** 홈 배경화면에서 생기는 물건의 자리: 캐릭터 바로 왼쪽, 화면 밖이면 오른쪽. */
    fun besideX(field: Field, who: Box, w: Float): Float {
        val gap = who.w / 2 + w / 2 + 2 * PX
        val span = yard(field, w)
        val left = who.cx - gap
        return if (left in span) left else clamp(who.cx + gap, span.lo, span.hi)
    }

    // ================================================================ 물건의 몸

    /** (x, y) 는 발 가운데, `land` 는 떨어질 x. */
    class Body(var x: Float, var y: Float, var w: Float, var h: Float) {
        var vx = 0f
        var vy = 0f
        var land = x

        val box get() = Box(x - w / 2, y - h, x + w / 2, y)

        fun stand(x: Float, y: Float) {
            this.x = x; this.y = y; land = x
            vx = 0f; vy = 0f
        }
    }

    /**
     * 손에서 놓였다. 그대로 두면 떨어질 x 를 `spot` 으로 마당 안 빈자리에 맞추고 거기로 가는 포물선을 정한다.
     * 위로는 안 나가고, 바닥 아래에서 놓으면 바닥 위로 떠오른다. 걸리는 초를 낸다.
     */
    fun launch(b: Body, field: Field, vx: Float = 0f, vy: Float = 0f, spot: (Float) -> Float): Float {
        val room = max(0f, b.y - b.h - field.box.t)
        var up = max(vy, -sqrt(2 * GRAVITY * room))
        if (b.y > field.floor) {
            val over = clamp(field.floor - b.h - field.box.t, 0f, RISE_OVER)
            up = min(up, -sqrt(2 * GRAVITY * (b.y - field.floor + over)))
        }
        val sec = (-up + sqrt(max(0f, up * up + 2 * GRAVITY * (field.floor - b.y)))) / GRAVITY
        b.land = spot(b.x + vx * sec)
        b.vx = (b.land - b.x) / max(sec, 0.04f)
        b.vy = up
        return sec
    }

    /** 몸을 `dt` 초 움직인다. 바닥에 닿아 섰으면 참. */
    fun stepBody(b: Body, dt: Float, floor: Float): Boolean {
        b.x += b.vx * dt
        b.y += b.vy * dt + GRAVITY * dt * dt / 2
        b.vy += GRAVITY * dt
        if (b.vy <= 0 || b.y < floor) return false
        b.stand(b.land, floor)
        return true
    }

    /** 꺼낸 옷이 옷장으로 돌아가는 길: 떠난 지 `sec` 초일 때 간 몫 (0~1, 끝에서 느려짐). */
    fun homeward(sec: Float): Float {
        val p = clamp(sec / HOME_SEC, 0f, 1f)
        return 1 - (1 - p) * (1 - p)
    }

    // ================================================================ 손

    /** 손끝이 지나간 점. */
    class Dot(val ms: Long, val x: Float, val y: Float)

    /** 놓기 직전 0.12초 동안 손이 움직인 빠르기 (칸/초). 멈췄다 놓았으면 0. */
    fun handSpeed(trail: List<Dot>, now: Long): Pair<Float, Float> {
        val pts = trail.filter { now - it.ms <= 120 }
        if (pts.size < 2 || pts.last().ms - pts.first().ms < 15) return 0f to 0f
        val dt = (pts.last().ms - pts.first().ms) / 1000f
        return (pts.last().x - pts.first().x) / dt to (pts.last().y - pts.first().y) / dt
    }

    fun thrown(v: Pair<Float, Float>) = hypot(v.first, v.second) >= THROW_SPEED

    /** 두 네모가 겹치나 (`pad` 만큼 넉넉히). */
    fun touch(a: Box, b: Box, pad: Float = 0f) =
        a.l < b.r + pad && a.r > b.l - pad && a.t < b.b + pad && a.b > b.t - pad

    /** 물건 네모가 캐릭터 네모의 머리 위에 떠 있나. */
    fun overHead(item: Box, who: Box) =
        item.cx in who.l - HEAD_SIDE..who.r + HEAD_SIDE && item.b in who.t - HEAD_UP..who.t + 4 * PX

    /** 손끝에 눌린 물건의 번째. 네모를 사방으로 넓혀 한 변을 `least`(48dp 를 칸으로) 이상으로 보고, 여럿이면 가까운 것. */
    fun pressed(boxes: List<Box>, x: Float, y: Float, least: Float): Int? =
        boxes.indices.filter { i ->
            val b = boxes[i]
            abs(x - b.cx) <= max(b.w, least) / 2 && abs(y - b.cy) <= max(b.h, least) / 2
        }.minByOrNull { hypot(boxes[it].cx - x, boxes[it].cy - y) }

    /** 캐릭터를 놓은 네모와 겹치는 물건의 번째 (「올라탐」). 양옆은 몸 폭의 1/3 까지만 보고, 여럿이면 가까운 것. */
    fun under(boxes: List<Box>, who: Box): Int? {
        val body = Box(who.cx - who.w / 3, who.t, who.cx + who.w / 3, who.b)
        return boxes.indices.filter { touch(boxes[it], body) }.minByOrNull { abs(boxes[it].cx - who.cx) }
    }

    /** 물건을 잡고 흔들었나. 방향 바뀜은 [ShakeTurns] 가 세고 여기는 쌓고 식힌다. 집을 때마다 새로 만든다. */
    class ItemShake {
        private val turns = ShakeTurns()
        private var energy = 0f
        private var last = -1L
        private var told = false

        /** 손끝 자리 하나. 흔든 것이 된 순간에만 참 (한 번 집는 동안 한 번). */
        fun feed(x: Float, y: Float, ms: Long): Boolean {
            if (last >= 0) energy = max(0f, energy - SHAKE_COOL * (ms - last) / 1000f)
            last = ms
            energy += turns.feed(x, y, ms)
            if (told || energy < SHAKE_AT) return false
            told = true
            return true
        }
    }

    /** 물건을 머리 위에 들고 있나. 집을 때마다 새로 만든다. */
    class HeadHold {
        private var since = -1L
        private var told = false

        /** 틱마다. [HEAD_MS] 동안 들고 있던 순간에만 참. 머리 위를 벗어났다 오면 다시 센다. */
        fun tick(over: Boolean, ms: Long): Boolean {
            if (!over) {
                since = -1L; told = false
                return false
            }
            if (since < 0) since = ms
            if (told || ms - since < HEAD_MS) return false
            told = true
            return true
        }
    }

    // ================================================================ 옷장

    /** 닫힌 옷장이 다 올라왔을 때의 네모: 마당 오른쪽 끝에 붙어 바닥선 위에 선다. */
    fun closetBox(field: Field, w: Float, h: Float): Box {
        val right = max(field.right, field.left + w)
        return Box(right - w, field.floor - h, right, field.floor)
    }

    /** 마당 오른쪽 끝에서 옷장이 차지하는 폭 ([yard] 에 넘긴다). `open` 은 열린 장의 네모. */
    fun closetRoom(field: Field, shutW: Float, open: Box? = null): Float =
        if (open != null && open.b >= field.floor - 2 * PX) max(shutW, field.right - open.l) else shutW

    /**
     * 열린 옷장의 네모. 닫힌 자리에서 오른쪽으로 펴고, 놀이터를 넘으면 안으로 당긴다.
     * 그래서 캐릭터를 가리게 되면 캐릭터 머리 위로 올린다 (위에 자리가 있을 때만).
     */
    fun openBox(shut: Box, w: Float, h: Float, screen: Box, who: Box? = null): Box {
        val x = clamp(shut.l, screen.l, max(screen.l, screen.r - w))
        val y = clamp(shut.b, min(screen.b, screen.t + h), screen.b)
        val box = Box(x, y - h, x + w, y)
        if (who == null || !touch(box, who)) return box
        val up = who.t - 2 * PX
        return if (up - h >= screen.t) Box(x, up - h, x + w, up) else box
    }

    /** 열린 옷장에 걸 옷. `ratio` 폭 ÷ 높이, `spot` 열린 장 그림 안의 [가운데 x, 바닥 y, 높이](그림 px, 없으면 고르게). */
    class Cloth(val ratio: Float, val spot: FloatArray? = null)

    /** 열린 옷장 그림의 숫자 (전부 그림 px, `key` 만 PC px). `drawer` = [x, y, 폭, 높이], `cells` = [가운데 x, 바닥 y, 높이]. */
    class OpenShape(
        val w: Float, val h: Float, val key: Float,
        val drawer: FloatArray? = null, val cells: List<FloatArray> = emptyList(), val pulledH: Float = h,
    )

    /** 팩에 옷장 그림이 없을 때 그리는 네모 장의 모양. 옷 수에 맞춰 네 벌씩 줄을 짓는다. */
    fun plainShape(clothes: Int): OpenShape {
        val rows = plainRows(clothes)
        val per = ceil(max(1, clothes) / rows.toFloat())
        val h = PLAIN_PAD + rows * PLAIN_CELL
        return OpenShape(PLAIN_PAD + per * PLAIN_CELL, h, h)
    }

    fun plainRows(clothes: Int) = max(1, (clothes + 3) / 4)

    /**
     * 열린 장(w×h) 안에 옷을 거는 칸. 자리가 적힌 옷은 그대로(`spots`), 나머지는 네 벌씩 줄을 지어 고르게.
     * `px` 는 PC px 하나의 길이 (장을 줄여 그리면 여백도 같이 준다).
     */
    fun rack(ratios: List<Float>, w: Float, h: Float, spots: List<FloatArray?> = emptyList(), px: Float = PX): List<Box> {
        val n = ratios.size
        val rows = plainRows(n)
        val per = max(1, (n + rows - 1) / rows)
        val pad = 10 * px
        val cellH = (h - pad * 2) / rows
        return ratios.mapIndexed { i, ratio ->
            val spot = spots.getOrNull(i)
            if (spot != null) return@mapIndexed standing(spot[0], spot[1], spot[2] * ratio, spot[2])
            val row = i / per
            val cellW = (w - pad * 2) / min(per, n - row * per)
            var tall = min(CLOTH_KEY * px, cellH - 8 * px)
            var wide = tall * ratio
            if (wide > cellW - 6 * px) {
                tall *= (cellW - 6 * px) / wide
                wide = cellW - 6 * px
            }
            standing(pad + cellW * (i % per + 0.5f), pad + cellH * (row + 1) - 4 * px, wide, tall)
        }
    }

    private fun standing(cx: Float, bottom: Float, w: Float, h: Float) = Box(cx - w / 2, bottom - h, cx + w / 2, bottom)

    /** 누른 자리의 칸. 여럿에 걸치면 가운데가 가까운 것. */
    fun pickSlot(slots: List<Box>, x: Float, y: Float, pad: Float = 4 * PX): Int? =
        slots.indices.filter { i ->
            val s = slots[i]
            x in s.l - pad..s.r + pad && y in s.t - pad..s.b + pad
        }.minByOrNull { hypot(slots[it].cx - x, slots[it].cy - y) }

    enum class Part { CLOSE, CLOTH, GOOD, DRAWER }

    /** 열린 옷장에서 누른 것. `i` 는 몇째 옷·몇째 물건. */
    data class Hit(val part: Part, val i: Int = 0)

    /**
     * 열린 옷장의 자리. 여는 순간 한 번 만들어 닫을 때까지 쓴다 (캐릭터가 움직여도 장이 안 흔들린다).
     * 네모는 전부 마당과 같은 좌표다.
     */
    class OpenCloset internal constructor(
        val box: Box, val slots: List<Box>, val drawer: Box?, private val cells: List<Box>, private val gaps: List<Float>,
        /** 서랍이 열린 그림의 네모 (왼쪽 위가 [box] 와 같은 자리). */
        val pulledBox: Box,
    ) {
        /** 서랍을 열 때 물건을 놓을 네모. `ratios` 는 물건마다 폭 ÷ 높이, 칸보다 많으면 남는 것은 뺀다. */
        fun goods(ratios: List<Float>): List<Box> = ratios.zip(cells.indices.toList()) { ratio, i ->
            val c = cells[i]
            val k = min(1f, gaps[i] / (c.h * ratio))     // 옆 물건에 안 닿게
            standing(c.cx, c.b, c.h * ratio * k, c.h * k)
        }

        /** (x, y) 에 있는 것. 장 밖이면 null. `goods` 는 서랍에 남은 물건의 네모, 서랍이 닫혔으면 null. */
        fun at(x: Float, y: Float, goods: List<Box>? = null): Hit? {
            val all = if (goods == null) box else pulledBox
            if (!all.has(x, y)) return null
            val mark = closeMark()
            if (x >= mark.l - 3 * PX && y <= mark.b + 3 * PX) return Hit(Part.CLOSE)
            goods?.let { pickSlot(it, x, y) }?.let { return Hit(Part.GOOD, it) }
            pickSlot(slots, x, y)?.let { return Hit(Part.CLOTH, it) }
            return if (inDrawer(x, y, goods)) Hit(Part.DRAWER) else Hit(Part.CLOSE)
        }

        /** 오른쪽 위 닫기 × 의 네모. */
        fun closeMark() = Box(box.r - CLOSE_R * 2, box.t, box.r, box.t + CLOSE_R * 2)

        private fun inDrawer(x: Float, y: Float, goods: List<Box>?): Boolean {
            val d = drawer ?: return false
            if (goods == null) return d.has(x, y)
            val all = goods + d                          // 열려 있으면 물건이 있는 데까지
            return Box(all.minOf { it.l }, all.minOf { it.t }, all.maxOf { it.r }, pulledBox.b).has(x, y)
        }
    }

    /**
     * 옷장을 연다. 장은 놀이터 높이(바닥 위)와 폭을 안 넘게 줄고, 옷걸이·서랍 자리도 같이 준다.
     * `shape` 는 팩의 그림이나 [plainShape], `who` 는 캐릭터 네모.
     */
    fun openCloset(field: Field, shut: Box, shape: OpenShape, clothes: List<Cloth>, who: Box? = null): OpenCloset {
        val ratio = shape.w / shape.h
        val full = shape.key * PX
        val tall = max(PX, min(full, min((min(field.floor, field.box.b) - field.box.t - OPEN_ROOM) * shape.h / max(shape.h, shape.pulledH),
            (field.box.w - OPEN_ROOM * 2) / ratio)))
        val k = tall / shape.h                           // 그림 px → 칸
        val px = PX * tall / full
        val box = openBox(shut, tall * ratio, tall, field.box, who)
        fun at(v: FloatArray) = FloatArray(v.size) { v[it] * k }
        val slots = rack(clothes.map { it.ratio }, box.w, box.h, clothes.map { c -> c.spot?.let(::at) }, px)
        val cells = shape.cells.map(::at)
        val gaps = cells.map { c ->
            (cells.filter { it[0] != c[0] && abs(it[1] - c[1]) < c[2] }.minOfOrNull { abs(it[0] - c[0]) } ?: 1e6f) - 3 * px
        }
        return OpenCloset(
            box, slots.map { it.move(box.l, box.t) },
            shape.drawer?.let(::at)?.let { Box(it[0], it[1], it[0] + it[2], it[1] + it[3]).move(box.l, box.t) },
            cells.map { standing(it[0], it[1], it[2], it[2]).move(box.l, box.t) }, gaps,
            Box(box.l, box.t, box.r, box.t + shape.pulledH * k),
        )
    }

    /** 옷장이 나오고 들어가는 때. */
    class ClosetState {
        /** 올라온 몫 0~1. */
        var p = 0f
            private set
        var on = false
            private set
        var open = false
            private set
        private var used = -1L                           // 마지막으로 만진 때. -1 이면 다음 틱부터 센다

        /** 화면에 조금이라도 보이나. */
        val seen get() = on || p > 0f

        fun show() {
            if (!on) { on = true; used = -1L }
        }

        fun hide() {
            on = false; open = false
        }

        /** 장을 눌렀다: 닫혀 있으면 열고 열려 있으면 닫는다(곧 내려간다). 덜 올라왔으면 무시. */
        fun press(now: Long) {
            if (!on || p < 0.6f) return
            open = !open
            used = if (open) now else now - CLOSET_WAIT_MS + CLOSET_BYE_MS
        }

        /** 열린 장 안에서 무엇을 만졌다: 내려갈 때를 다시 센다. */
        fun touched(now: Long) {
            if (open) used = now
        }

        /** 시간이 흐른다. 오래 안 눌러 스스로 들어가기 시작한 틱에만 참. `busy`(옷을 꺼내 든 동안) 면 기다린다. */
        fun step(now: Long, dt: Float, busy: Boolean = false): Boolean {
            var left = false
            if (on) {
                if (busy || used == -1L) used = now
                else if (now - used > (if (open) CLOSET_OPEN_MS else CLOSET_WAIT_MS)) {
                    hide()
                    left = true
                }
            }
            p = clamp(p + (if (on) dt else -dt) / CLOSET_SLIDE, 0f, 1f)
            return left
        }
    }

    // ================================================================ 비

    const val RAIN_TOP = 17 * PX           // 구름 바로 아래와 바닥에서 비가 내리는 폭의 절반
    const val RAIN_LOW = 42 * PX
    const val RAIN_FINE = 0.5f             // 비 그림은 원본이 작아 PC 비율대로 키우면 흐릿하다: 반 크기로 쌓아 채운다
    const val POOL_LATE = 1.5f             // 웅덩이: 늦게 생김 · 커짐 · 마름 (초)
    const val POOL_GROW = 6f
    const val POOL_DRY = 4f
    private val POOL_SIZES = floatArrayOf(0.35f, 0.5f, 0.65f, 0.8f, 0.9f)

    /** 비가 보이는 자리(구름 아래로 퍼지는 사다리꼴)의 네 점 [x, y, …]. 구름은 조금 늦게 따라오되 [RAIN_TOP] 안이다. */
    fun rainShape(x: Float, cloud: Float, head: Float, floor: Float): FloatArray {
        val c = clamp(cloud, x - RAIN_TOP, x + RAIN_TOP)
        return floatArrayOf(c - RAIN_TOP, head, c + RAIN_TOP, head, x + RAIN_LOW, floor, x - RAIN_LOW, floor)
    }

    /** 비 한 번의 때와 고른 그림. `roll(n)` 은 0 이상 n 미만의 난수. */
    class Rain(private val roll: (Int) -> Int) {
        /** 지금 내리는 빗줄기와 웅덩이가 몇째인가 (-1 이면 없음). */
        var kind = -1
            private set
        var pool = -1
            private set
        /** 웅덩이가 남는 자리 (비가 시작된 곳). */
        var poolX = 0f
            private set
        private var t = 0f
        private var dry = -1f                            // 그친 지 (-1 이면 내리는 중)
        private var lastKind = -1
        private var lastPool = -1

        /** 그릴 것이 있나. */
        val seen get() = kind >= 0
        val raining get() = kind >= 0 && dry < 0

        /** 장면을 넘길 때 쓰는 때 (비가 그친 뒤에도 웅덩이는 반짝인다). */
        val ms get() = ((t + max(0f, dry)) * 1000).toLong()

        /** 웅덩이의 크기 몫. 아직 안 고였으면 0. */
        val poolSize: Float
            get() = if (pool < 0 || t < POOL_LATE) 0f
            else POOL_SIZES[min(POOL_SIZES.size - 1, ((t - POOL_LATE) / POOL_GROW * POOL_SIZES.size).toInt())]

        val alpha get() = if (dry < 0) 1f else clamp(1 - dry / POOL_DRY, 0f, 1f)

        /** 틱마다. `kinds`·`pools` 는 팩에 든 빗줄기와 웅덩이 수, `x` 는 캐릭터 가운데. 빗줄기를 그릴 때면 참. */
        fun tick(dt: Float, want: Boolean, kinds: Int, pools: Int, x: Float): Boolean {
            if (want) {
                if (!raining) {
                    kind = pick(kinds, lastKind)
                    if (kind < 0) return false
                    pool = pick(pools, lastPool)
                    lastKind = kind; lastPool = pool
                    poolX = x; t = 0f; dry = -1f
                }
                t += dt
                return true
            }
            if (kind >= 0) {
                dry = max(0f, dry) + dt
                if (dry >= POOL_DRY || pool < 0 || t < POOL_LATE) clear()
            }
            return false
        }

        fun clear() {
            kind = -1; pool = -1; t = 0f; dry = -1f
        }

        /** 지난번과 다른 것 하나. 하나뿐이면 그것. */
        private fun pick(n: Int, last: Int): Int = when {
            n <= 0 -> -1
            n == 1 -> 0
            last !in 0 until n -> roll(n)
            else -> roll(n - 1).let { if (it >= last) it + 1 else it }
        }
    }

    // ================================================================ 튀는 것 (물방울 · 글자)

    /** 튀거나 오르는 것 하나. 자리는 캐릭터 발 가운데에서 잰다. `text` 가 비면 물방울. */
    class Bit(val text: String, var x: Float, var y: Float, var vx: Float, var vy: Float, val life: Float, val g: Float) {
        var t = 0f
    }

    /** 캐릭터 둘레의 [Bit] 들. `w`·`h` 는 캐릭터 그림의 폭과 키(칸), `rnd` 는 0~1 난수. */
    class Bits(private val rnd: () -> Float) {
        private val live = ArrayList<Bit>()
        private var side = 1
        val all: List<Bit> get() = live

        private fun add(text: String, x: Float, y: Float, vx: Float, vy: Float, life: Float, g: Float = 0f) {
            live += Bit(text, x, y, vx * PX, vy * PX, life, g * PX)
        }

        private fun between(a: Float, b: Float) = a + (b - a) * rnd()

        /** 물이 사방으로 튄다. */
        fun splash(w: Float, h: Float) {
            for (i in 0 until 9) {
                val a = (PI * (i + 0.5) / 9).toFloat()
                add("", cos(a) * w * 0.35f, -h * 0.55f - sin(a) * h * 0.2f, cos(a) * 110, -sin(a) * 90, 0.5f, 420f)
            }
        }

        /** 물방울 하나: 젖은 몸에서, `rain` 이면 머리 위에서 (팩에 비 그림이 없을 때). 0.22초마다 부른다. */
        fun drip(w: Float, h: Float, rain: Boolean) =
            add("", between(-w / 2, w / 2), if (rain) -h - 14 * PX else -h * 0.7f, 0f, if (rain) 120f else 20f, 0.45f, 260f)

        /** 반짝 하나. */
        fun sparkle(w: Float, h: Float) =
            add(SPARK, between(-w / 2, w / 2), -h * between(0.3f, 1f), 0f, -8f, 0.5f)

        /** 글자가 오른다. 잇달아 올라도 안 겹치게 왼쪽·오른쪽 번갈아. */
        fun say(text: String, w: Float, h: Float) {
            side = -side
            add(text, side * between(w / 5, w / 3), 4 * PX - h, 0f, -20f, 0.8f)
        }

        fun step(dt: Float) {
            for (b in live) {
                b.t += dt
                b.vy += b.g * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
            }
            live.removeAll { it.t >= it.life }
        }

        fun clear() = live.clear()
    }

    const val SPARK = "✦"
    const val DRIP_SEC = 0.22f
}
