package com.kyijgnes.cooldown.play

import android.content.Context
import android.content.res.Resources
import android.graphics.Canvas
import android.view.MotionEvent
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.MascotSprite
import kotlin.concurrent.thread
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sign
import kotlin.math.sin

/**
 * 폰의 놀이 무대: 손가락이 물건·옷장·캐릭터에 한 일을 규칙(`PlayRules`)에 묻고, 받은 장면을 걸음마다 튼다.
 * PC `pc/windows/skins/stage.py`(무대)와 `things.py` 의 `Things`(물건의 상태)를 폰에 맞게 옮긴 것이다.
 *
 * 부르는 차례 (프레임마다): `field` → `tick(지금)` → `mascot.step` → `drawBack` → `mascot.draw` → `drawFront`.
 * 손가락은 `touch` 에 먼저 주고, 거짓이면 캐릭터 몫이다. 보이면 `shown`, 숨거나 잠기면 `hidden`.
 *
 * - 좌표는 **칸**이고 원점은 `mascot.step` 에 준 몸 한가운데다. 바닥은 [FLOOR]. 마당은 [fieldOf] 가 만든다.
 * - `tick`·`touch` 의 ms 는 뒤로 안 가는 같은 시계(`SystemClock.uptimeMillis`), `clock` 은 벽시계다(벗는 때 · 홈의 생기는 때).
 * - 자리 낱말: 사용자가 물건을 건드리기 전은 「바 안」, 건드린 뒤는 「바닥」([out]). 마당이 비고 6초면 「바 안」으로 돌아간다.
 * - ★ 1모션: 다음 그림이 아직 안 펼쳐졌으면 지금 그림으로 기다린다. 걸음 사이에 평소 그림이 안 낀다.
 * - ★ 원래 반응이 늘 이긴다: 장면을 접고(`stop`) 캐릭터를 놓아준다. 이기는 차례는 설계 8.4.
 * - 놀이 자료가 없는 캐릭터에는 무대가 없다. 만들고 바꾸는 것은 [sync] 하나로 한다.
 */
class PlayStage(
    private val mascot: Mascot, val play: Play, private val store: PlayStore, private val hands: Hands,
    private val dice: Dice = Dice.of(kotlin.random.Random.Default), private val clock: () -> Long = System::currentTimeMillis,
) {
    /** 손가락 종류: 전부(캐릭터 화면) · 톡만(홈 배경화면) · 차림만(첫 화면: 물건과 옷장이 안 나온다). */
    enum class Hands { ALL, TAP, WEAR }

    // ================================================================ 물건
    private enum class Mode { STAND, FLY, HAND, PIN, FLOAT, HOME }

    /** 마당의 물건 하나. `cloth` 는 옷장에서 꺼내 든 옷(놓으면 옷장으로 돌아간다). */
    private class Thing(var item: Item, x: Float, y: Float, val cloth: Boolean = false) {
        val body = Yard.Body(x, y, 0f, 0f)
        var mode = Mode.STAND
        var alpha = 0f
        var leaving = false                   // 옅어지며 사라지는 중
        var fresh = false                     // 막 생겼다: 다 나타나면 「놓임」
        var hidden = false                    // 장면 그림 안에 이미 있다
        var aloft = false                     // 떨어지지 않는 것 (비구름)
        var thrown = false
        var clear = false                     // 던져져서 캐릭터 네모를 한 번 벗어났다
        var behind = false                    // 캐릭터가 걸터앉거나 타고 있다
        var shift = 0f
        var from = 0f to 0f                   // 옷장으로 돌아가기 시작한 자리
        var since = 0f
        var touched = 0L
        val name get() = item.name

        init { dress(item) }

        fun dress(it: Item) {
            item = it
            body.h = it.height * PX
            body.w = body.h * it.image.w / it.image.h
        }
    }

    /** 트는 중인 장면 하나. */
    private class Run(val act: Act, val scene: Scene, val clips: List<Buddy.Clip?>) {
        var i = 0
        var on = false                        // 지금 걸음의 그림이 나왔나
        var t = 0f
        var sec = 0f
        var wait = 0f
        var applied = false
        val later = ArrayList<String>()       // 걸음 끝에 없앨 물건 (손에 든 채 먹는 것)
        var pinned = ""                       // 이 걸음 동안 붙든 물건
        var hidden = ""
        var bring = ""                        // 장면이 끝나면 발치에 놓을 것
        var x0 = 0f
        var way = 1
        val step get() = scene.steps[i]
    }

    /** 손가락이 누르고 있는 것. */
    private class Grip(val x: Float, val y: Float, var t: Thing? = null, val slot: Yard.Hit? = null) {
        var drag = false
        val trail = ArrayList<Yard.Dot>()
        val shake = Yard.ItemShake()
        val head = Yard.HeadHold()
    }

    private val things = ArrayList<Thing>()
    private var grip: Grip? = null
    private var run: Run? = null
    private var waiting: Pair<Act, Long>? = null
    private var state = State()
    private var field = Yard.Field(FLOOR, -20f, 20f, Yard.Box(-20f, -20f, 20f, 20f))
    private var on = false                    // 보이는 중
    private var hold = false                  // 캐릭터를 쥐고 있다
    private var out = false                   // 「바닥」 (사용자가 물건을 건드린 뒤)
    private var reacting = false              // 쥔 채로 원래 반응을 보이는 중
    private var leaving = false               // 제자리로 돌아가는 중
    private var x = 0f
    private var y = FLOOR
    private var idle = 0f
    private var gone = false                  // 물건 속에 숨어 있다
    private val quiet = HashSet<String>()     // 다음 「놓임」을 흘려들을 물건
    private var stood: Pair<Any, Buddy.Clip?>? = null
    private var now = 0L
    private var last = -1L
    private var wear = 0.0                    // 차림을 입고 보인 초 (「때 됨」)
    private var stamp = -1L
    private var had = false
    private var mem = Spawn()
    private var offHead = 0f
    private var beat = 0f
    private var drip = 0f
    private val bits = Yard.Bits { dice.chance().toFloat() }

    /** 그림 창고. 색은 부르는 쪽이 `art.ink` 로 준다. */
    val art = PlayArt(PlayArt.Ink(-0x1, -0x222223, -0x777778, -0xddddde, -0x1a9a9b))

    /** 물건을 누르는 판정의 최소 크기 (px, 48dp). */
    var finger = 48f * Resources.getSystem().displayMetrics.density

    init {
        mascot.onPlayTap = ::tapped
        mascot.onPlayHold = ::held
        mascot.onPlayGrab = ::grabbed
        mascot.onPlayPut = ::put
        mascot.onPlayShake = ::shaken
    }

    // ================================================================ 자리
    private val foot get() = if (hold) x to y else mascot.bodyAt().let { it[0] to FLOOR + it[1] }

    /** 몸의 폭 (큰 모자는 빼고). 그림마다 흔들리지 않게 서기 그림으로 잰다. */
    private val bodyW: Float get() = play.rest(state.outfit, state.stage)?.let { TALL * it.w / it.h } ?: TALL

    /** 물건을 받을 수 있을 때의 캐릭터 네모. */
    private fun who(): Yard.Box? {
        if (!mascot.playFree()) return null
        val (fx, fy) = foot
        return Yard.Box(fx - bodyW / 2, fy - TALL, fx + bodyW / 2, fy)
    }

    /** 캐릭터가 설 수 있는 가로 범위. 열린 옷장이 자리를 다 먹으면 왼쪽 끝에 선다. */
    private fun span(): Yard.Span {
        val w = bodyW
        val room = if (closet.on && hands == Hands.ALL) Yard.closetRoom(field, shut.w, opened?.box) else 0f
        val edge = field.left + w / 2
        return if (field.right - room - Yard.CLOSET_GAP - w < field.left) Yard.Span(edge, edge) else Yard.yard(field, w, room)
    }

    /** 물건이 설 수 있는 범위. 오른쪽 끝은 옷장 몫이고, 새로 떨어지는 것은 열린 옷장도 비킨다. */
    private fun yard(w: Float, falling: Boolean = false): Yard.Span {
        if (!racks || hands != Hands.ALL) return Yard.yard(field, w)
        val room = Yard.closetRoom(field, shut.w, if (falling) opened?.box else null)
        return if (field.right - room - w < field.left) Yard.Span(field.left + w / 2, field.left + w / 2) else Yard.yard(field, w, room)
    }

    private fun thing(name: String): Thing? = if (name.isEmpty()) null else things.lastOrNull { it.name == name && !it.leaving }

    /** 마당에 있는 물건 이름 (사라지는 것과 옷장에서 든 옷은 뺀다). */
    private fun names() = things.filter { !it.cloth && !it.leaving }.map { it.name }

    /** 물을 때마다 채우는 칸: 자리 · 기분 · 마당. */
    private fun asked(): State {
        val s = span()
        val spot = when {
            gone -> PlayWords.INSIDE
            !out -> PlayWords.IN_BAR
            foot.second < FLOOR - 30 * PX -> PlayWords.AIR
            foot.first >= s.hi - 4 * PX -> PlayWords.RIGHT_END
            foot.first <= s.lo + 4 * PX -> PlayWords.LEFT_END
            else -> PlayWords.FLOOR
        }
        val mood = mascot.mood.takeIf { it in PlayWords.MOODS } ?: "보통"
        return state.copy(spot = spot, mood = mood, yard = names().filter { it != state.held })
    }

    // ================================================================ 보임 · 숨음
    /** 마당을 알려 준다. 크기가 바뀌면 다시 부른다. */
    fun field(f: Yard.Field) {
        if (f == field) return
        field = f
        if (opened != null) openCloset()
    }

    /** 보이기 시작했다 (`mascot.rest()` 뒤에 부른다). */
    fun shown() {
        if (on) return
        on = true
        last = -1L
        load()
        val wall = clock() / 1000.0
        if (hands == Hands.TAP) {
            mem = store.spawn()?.takeIf { it.at - wall <= PlayWords.Tune.SPAWN_EVERY.second } ?: PlayRules.nextSpawn(null, wall, dice)
            store.setSpawn(mem)
        } else mem = mem.copy(at = -1.0)      // 첫 틱에 정한다
    }

    /** 숨거나 잠겼다: 장면을 접고 물건을 거두고 놀이 그림을 놓는다. 차림은 그대로다. */
    fun hidden() {
        if (!on) return
        fold()
        on = false
        state = State(outfit = state.outfit, stage = state.stage)
        mascot.buddy?.letGo()
        art.clear()
    }

    /** 이 무대를 떼어 낸다 (캐릭터가 바뀌었을 때). */
    fun detach() {
        hidden()
        mascot.onPlayTap = null
        mascot.onPlayHold = null
        mascot.onPlayGrab = null
        mascot.onPlayPut = null
        mascot.onPlayShake = null
    }

    /** 적어 둔 차림을 읽는다 (다른 화면이 바꿨을 수 있다). */
    private fun load() {
        stamp = store.stamp()
        val o = store.outfit().takeIf { it in play.outfits } ?: ""
        val s = store.stage().takeIf { o.isNotEmpty() && play.eaten(o, it) > 0 } ?: ""
        if (o != state.outfit) wear = 0.0
        if (o == state.outfit && s == state.stage) return
        state = state.copy(outfit = o, stage = s)
        stood = null
    }

    /** 놀이를 바로 접는다: 물건을 거두고 캐릭터를 놓아준다. */
    private fun fold() {
        stop()
        release()
        waiting = null
        out = false
        grip = null
        things.clear()
        closeCloset()
        quiet.clear()
        bits.clear()
        dropRain()
        had = false
        state = state.copy(held = "", rain = false)
    }

    private fun take() {
        if (hold) return
        val (fx, fy) = foot
        x = fx; y = fy
        hold = true
        idle = 0f
        stood = null
        mascot.playHold(true)
        mascot.playAt(x, y)
    }

    private fun release() {
        leaving = false
        reacting = false
        stood = null
        if (!hold) return
        hold = false
        mascot.playHold(false)
    }

    // ================================================================ 한 틱
    /** 프레임마다 맨 먼저. */
    fun tick(ms: Long) {
        if (!on) return
        val dt = if (last < 0) 0f else ((ms - last) / 1000f).coerceIn(0f, 0.2f)
        now = ms
        last = ms
        if (mem.at < 0) mem = mem.copy(at = ms / 1000.0 + PlayWords.Phone.SCREEN_FIRST)
        if (store.stamp() != stamp) load()
        if (mascot.playOff()) {
            if (things.isNotEmpty() || hold || run != null || closet.seen || out || waiting != null) fold()
            return
        }
        if (hold && run?.on == true && mascot.playBusy()) {   // 쓸기 · 두 번 톡 · 먹기: 원래 반응이 이긴다
            stop()
            reacting = true
        }
        state = PlayRules.fade(state, dt.toDouble())
        tickThings(dt)
        tickCloset(dt)
        val t = grip?.takeIf { it.drag }?.t
        if (t != null && !t.cloth) {
            t.touched = now
            if (!hold && can() && run == null) take()
        }
        cloud(dt)
        dues(dt)
        waiting?.let { (act, end) ->
            if (now >= end) waiting = null
            else if (!hold && can()) {
                waiting = null
                start(act)
            }
        }
        stroll()
        tidy()
        if (hold) act(dt)
        else {
            if (waiting == null && mascot.playFree()) shove(mascot.playHome, dt)     // 손에서 놓여 혼자 걸어 돌아올 때도
            if (out && names().isEmpty()) {
                idle += dt
                if (idle >= PlayWords.Tune.PLAY_LEAVE) out = false
            }
        }
        inHand()
        if (hold) mascot.playAt(x, y)
        mascot.playHide(gone)
        spray(dt)
    }

    /** 쥐고 있는 캐릭터의 한 틱. */
    private fun act(dt: Float) {
        if (reacting) {
            if (mascot.playBusy()) {
                ground(dt)
                return
            }
            reacting = false                      // 원래 반응이 끝났다: 이 틱부터 바로 이어 간다
            stood = null
        }
        if (run != null) go(dt) else stand(dt)
    }

    // ================================================================ 한 일
    private fun ms(sec: Double) = (sec * 1000).toLong()
    private fun seconds() = now / 1000.0

    private fun ask(act: Act) {
        if (can() && (run == null || soft())) start(act)
        else if (waiting == null || act.kind != PlayWords.PUT || waiting?.first?.kind == PlayWords.PUT) waiting = act to now + WAIT_MS
    }

    private fun can() = on && mascot.playFree() && !reacting && (run != null || !mascot.playBusy())

    /** 새 일이 오면 바로 넘어가도 되는 걸음인가. */
    private fun soft(): Boolean {
        val r = run ?: return true
        if (!r.on) return r.i == 0
        return r.step.role in SOFT || r.step.loop || r.step.tap
    }

    /** 장면을 고르고 시작한다. 원래 반응이면 아무것도 안 하고 거짓. */
    private fun start(asked: Act): Boolean {
        var act = asked
        val t = thing(act.item)
        if (act.kind == PlayWords.GIVE && t != null && !t.cloth && !act.chain) {
            act = act.copy(far = abs(t.body.x - foot.first) > (bodyW + t.body.w) / 2 + Yard.NEAR)
        }
        if (act.item.isNotEmpty() && t == null && act.kind != PlayWords.RAIN && act.kind != PlayWords.DRY && opened == null) return false
        if (t?.mode == Mode.HAND && act.kind in FREE) return false      // 그사이 다시 집었다
        val scene = PlayRules.decide(asked(), act, play, dice)
        if (scene.native) return false
        stop(keep = true)                          // 다음 그림이 펼쳐질 때까지 지금 그림이 돈다
        take()
        leaving = false
        reacting = false
        idle = 0f
        run = Run(act, scene, scene.steps.map { play.stepClip(it) })
        mascot.buddy?.warm(*run!!.clips.take(2).toTypedArray())
        return true
    }

    /** 트는 장면을 접는다. 이미 바뀐 것은 그대로 두고 붙든 것만 놓는다. */
    private fun stop(keep: Boolean = false) {
        val r = run ?: return
        run = null
        leave(r)
        bring(r)
        stood = null
        if (!keep) mascot.playShow(null)
    }

    /** 걸음 하나가 끝났다: 붙들고 감춘 것을 되돌린다. */
    private fun leave(r: Run) {
        for (n in r.later) thing(n)?.let { drop(it) }
        r.later.clear()
        if (r.pinned.isNotEmpty() && r.pinned != state.held && r.pinned != r.bring) thing(r.pinned)?.let { back(it) }
        thing(r.hidden)?.hidden = false
        r.pinned = ""
        r.hidden = ""
        if (gone) thing(r.step.target.ifEmpty { r.step.item })?.shift = 0f
        gone = false
    }

    private fun bring(r: Run) {
        thing(r.bring)?.let { back(it) }
        r.bring = ""
    }

    private fun next() {
        val r = run ?: return
        if (r.step.last.isNotEmpty()) bits.say(r.step.last, bodyW, TALL)
        val more = r.scene.steps.getOrNull(r.i + 1)
        val still = if (more != null && more.layer == "숨김" && more.item == r.hidden) r.hidden else ""
        if (still.isNotEmpty()) r.hidden = ""     // 다음 걸음에서도 감춘다: 사이에 잠깐 비치지 않게
        leave(r)
        if (more == null) {
            finish()
            return
        }
        r.i++
        r.on = false
        r.t = 0f
        r.wait = 0f
        r.hidden = still
    }

    private fun finish() {
        val r = run ?: return
        run = null
        leave(r)
        if (!r.applied && r.scene.at >= r.scene.steps.size) apply(r)
        bring(r)
        idle = 0f
        stood = null
        waiting?.let { (act, end) ->
            waiting = null
            if (now < end && start(act)) return
        }
        r.scene.then?.let { start(it.copy(at = seconds())) }
    }

    /** 장면이 바꾸는 것을 마당과 상태에 옮긴다. */
    private fun apply(r: Run) {
        r.applied = true
        for (op in r.scene.things) change(op, r)
        val old = state
        state = PlayRules.settle(state, r.act, r.scene)
        if (state.outfit != old.outfit) {
            wear = 0.0
            val (a, b) = PlayWords.Tune.STRIP_AFTER
            store.setOutfit(state.outfit, dice.uniform(a, b), clock())
            if (state.stage.isNotEmpty()) store.setStage(state.stage)
        } else if (state.stage != old.stage) store.setStage(state.stage)
        else return
        stamp = store.stamp()
        mascot.wear(state.outfit, state.stage)
    }

    private fun change(op: ThingOp, r: Run) {
        val t = thing(op.item)
        when (op.op) {
            PlayWords.GONE -> {
                gave()
                if (t == null) return
                if (r.step.layer == "손" && r.step.item == op.item && !t.cloth) r.later += op.item
                else remove(t, fade = r.step.layer != "숨김" && !t.cloth)
            }
            PlayWords.BACK, PlayWords.LAY -> if (t != null) {
                t.hidden = false
                back(t)
            }
            PlayWords.SWAP -> {
                val to = play.items[op.to] ?: return
                t?.dress(to) ?: return
                t.touched = now
                if (op.fx == "반짝") t.alpha = 0.15f
            }
            PlayWords.FETCH -> if (t != null) r.bring = op.item
        }
    }

    // ================================================================ 걸음
    private fun go(dt: Float) {
        val r = run ?: return
        if (!r.on) {
            r.wait += dt
            val clip = r.clips[r.i]
            if (clip != null && !mascot.playShow(clip, r.step.pace.toFloat()) && r.wait < PIC_WAIT) {
                ground(dt)
                return
            }
            enter(r)
        }
        val st = r.step
        r.t += dt
        if (st.text.isNotEmpty() && (r.t / TEXT_SEC).toInt() != ((r.t - dt) / TEXT_SEC).toInt()) bits.say(st.text, bodyW, TALL)
        if (r.act.kind == PlayWords.OVERHEAD && !r.applied && headLeft(r.act.item, dt)) {
            stop()
            return
        }
        val done = move(r, st, dt)
        if (done == null) stop()                  // 갈 곳이 사라졌다
        else if (done || st.path != PlayWords.TO && st.path != PlayWords.GLIDE && r.t >= r.sec) {
            if (!st.loop || done) next()
            else {
                r.t = 0f
                if (st.target.isNotEmpty() && thing(st.target) == null) next()
            }
        }
    }

    private fun enter(r: Run) {
        val st = r.step
        if (r.i == r.scene.at && !r.applied) apply(r)
        r.on = true
        r.t = 0f
        r.x0 = x
        r.way = mascot.facing
        mascot.buddy?.warm(r.clips.getOrNull(r.i + 1))
        val cycle = (r.clips[r.i]?.total ?: 0) / 1000f / st.pace.toFloat()
        r.sec = if (cycle > 0) max(1, (st.sec / cycle).roundToInt()) * cycle else st.sec.toFloat()
        if (st.face == PlayWords.TO) thing(st.target.ifEmpty { st.item })?.let { lookAt(it.body.x) }
        val t = thing(st.item.ifEmpty { st.target.ifEmpty { r.act.item } })
        if (t != null && st.layer == "숨김") {
            t.hidden = true
            r.hidden = t.name
        } else if (t != null && (st.layer == "손" || st.layer == "뒤")) r.pinned = t.name
        if (r.bring.isNotEmpty()) r.pinned = r.bring
        thing(st.hide)?.let {
            it.hidden = true
            r.hidden = it.name
        }
        gone = st.path == PlayWords.VANISH
        if (st.fx == "물 튐") bits.splash(bodyW, TALL)
        if (st.text.isNotEmpty()) bits.say(st.text, bodyW, TALL)
    }

    /** 걸음의 길대로 한 틱 움직인다. 길이 끝났으면 참, 갈 곳이 없어졌으면 null. */
    private fun move(r: Run, st: Step, dt: Float): Boolean? {
        val t = thing(st.target)
        val s = span()
        val pace = st.pace.toFloat()
        when (st.path) {
            PlayWords.TO -> {
                if (t == null || r.t > TO_MAX) return null
                val goal = if (t.mode == Mode.FLY) t.body.land else t.body.x
                val speed = when (st.role) { "뛰기" -> Yard.RUN; "허겁지겁" -> Yard.HURRY; "뜸" -> Yard.SOAR; else -> Yard.WALK } * pace
                val near = toward(goal, speed, dt, Yard.REACH)
                if (st.role == "뜸") float(dt, 30 * PX) else ground(dt)
                return near && t.mode != Mode.FLY
            }
            PlayWords.LIFT -> {
                y = max(FLOOR - Yard.LIFT_UP, y - (if (t != null) 160 * PX else Yard.SOAR) * dt)
                x = Yard.clamp(r.x0 + 14 * PX * sin(r.t * 1.2f), s.lo, s.hi)
            }
            PlayWords.PACE, PlayWords.AWAY -> {
                val speed = if (st.role == "허겁지겁") Yard.HURRY else Yard.WALK * pace
                if (st.path == PlayWords.AWAY && t != null) r.way = if (x >= t.body.x) 1 else -1
                x += r.way * speed * dt
                if (st.path == PlayWords.PACE && abs(x - r.x0) > 60 * PX && (x - r.x0) * r.way > 0) r.way = -r.way
                if (x !in s) {
                    x = Yard.clamp(x, s.lo, s.hi)
                    if (st.path == PlayWords.PACE) r.way = -r.way
                }
                mascot.playAt(x, y, r.way)
                ground(dt)
            }
            PlayWords.GLIDE -> {
                x += (Yard.clamp(r.x0, s.lo, s.hi) - x) * min(1f, dt * 2) + sin(r.t * 2.2f) * 20 * PX * dt
                y = min(FLOOR, y + 90 * PX * dt)
                return y >= FLOOR
            }
            PlayWords.DRIFT -> {
                float(dt, Yard.DRIFT_UP)
                x = Yard.clamp(x + sin(r.t * 1.3f) * 40 * PX * dt, s.lo, s.hi)
            }
            PlayWords.VANISH -> {
                if (t != null) {
                    x = t.body.x
                    t.shift = if (r.t % 3f < 0.8f) SHIVER[(r.t * 8).toInt() % 4] * PX else 0f
                }
                ground(dt)
            }
            else -> {
                val seat = thing(r.pinned)
                if (seat != null && st.layer == "뒤") {        // 걸터앉는다
                    x += (seat.body.x - x) * min(1f, dt * 10)
                    ground(dt, seat.body.h * 0.55f)
                } else ground(dt)
            }
        }
        return false
    }

    /** `to` 쪽으로 간다. `near` 안에 들면 참. */
    private fun toward(to: Float, speed: Float, dt: Float, near: Float): Boolean {
        val s = span()
        val goal = Yard.clamp(to, s.lo, s.hi)
        val d = goal - x
        if (abs(d) <= near) return true
        x += sign(d) * min(abs(d), speed * dt)
        mascot.playAt(x, y, if (d > 0) 1 else -1)
        return abs(goal - x) <= near
    }

    private fun ground(dt: Float, seat: Float = 0f) {
        val to = FLOOR - seat
        y = if (y < to) min(to, y + 1100 * PX * dt) else max(to, y - 700 * PX * dt)
    }

    private fun float(dt: Float, high: Float) {
        y += (FLOOR - high - y) * min(1f, dt * 1.8f)
    }

    private fun lookAt(at: Float) {
        if (abs(at - x) > 4 * PX) mascot.playAt(x, y, if (at > x) 1 else -1)
    }

    private fun headLeft(name: String, dt: Float): Boolean {
        val t = thing(name)
        val who = who()
        offHead = if (t != null && t.mode == Mode.HAND && who != null && Yard.overHead(t.body.box, who)) 0f else offHead + dt
        return offHead > LOST_HEAD
    }

    // ================================================================ 서 있기
    /** 장면이 없다: 손에 든 물건을 바라보거나 쫓고, 할 일이 없으면 제자리로 간다. */
    private fun stand(dt: Float) {
        waiting?.let { (act, end) ->
            if (can()) {
                waiting = null
                if (now < end && start(act)) return
            }
        }
        if (leaving) {
            home(dt)
            return
        }
        ground(dt)
        val s = span()
        if (closet.on && x > s.hi + PX) {         // 옷장이 설 자리를 비켜 준다
            pose("비킴", "걷기")
            toward(s.hi, Yard.WALK, dt, 0f)
            return
        }
        if (toCloset) {
            pose("비킴", "걷기")
            if (toward(closetX(), Yard.WALK, dt, PX)) showCloset()
            return
        }
        val t = grip?.takeIf { it.drag }?.t
        if (t != null && !t.cloth) {
            watch(t, dt)
            return
        }
        if (!out && !closet.on) {                 // 놀고 있던 것이 아니다: 바로 놓아준다
            if (y >= FLOOR) leaving = true
            return
        }
        if (aside(dt)) return
        if (state.rain && start(Act(PlayWords.RAIN, at = seconds(), chain = true))) return
        idle = if (closet.on) 0f else idle + dt
        val mood = if (mascot.mood == "잠" && state.held.isEmpty()) "잠" else ""
        pose(listOf("서", state.held, state.outfit, state.stage, mood), mood)
        if (idle >= PlayWords.Tune.PLAY_LEAVE) {
            thing(state.held)?.let {
                it.hidden = false
                back(it)
            }
            state = state.copy(held = "")
            leaving = true
        }
    }

    /** 손가락이 든 물건을 본다. 먹을 것이면 쫓는다. */
    private fun watch(t: Thing, dt: Float) {
        idle = 0f
        val s = span()
        val d = abs(t.body.x - x)
        val chasing = stood?.first == "쫓음"
        val eager = PlayWords.FOOD in t.item.props && state.full < PlayWords.Tune.FULL_MAX
        if (eager && d > (if (chasing) Yard.CHASE_NEAR else Yard.CHASE_FAR) && abs(Yard.clamp(t.body.x, s.lo, s.hi) - x) > 2 * PX) {
            val fast = d > 170 * PX
            pose("쫓음", if (fast) "뛰기" else "걷기")
            toward(t.body.x, if (fast) Yard.RUN else Yard.WALK * 1.3f, dt, 2 * PX)
        } else {
            lookAt(t.body.x)
            pose("봄" to t.name, "쳐다봄")
        }
    }

    /** 제자리로 돌아가 캐릭터를 놓아준다. */
    private fun home(dt: Float) {
        ground(dt)
        val to = mascot.playHome
        val pushing = shove(to, dt)
        if (abs(to - x) > PX) {
            val far = abs(to - x) > HOP_NEAR || stood?.first == "뛰어 옴"
            pose(if (far) "뛰어 옴" else "걸어 옴", if (far) "뛰기" else "걷기")
            toward(to, if (far) Yard.RUN else Yard.WALK, dt, 0f)
            if (abs(to - x) > PX && x in span()) return
        }
        if (y < FLOOR || pushing) return
        mascot.playAt(x, y)
        release()
        idle = PlayWords.Tune.PLAY_LEAVE.toFloat()
    }

    /** 돌아갈 자리에 선 물건은 가는 쪽으로 밀어 놓는다. 안 그러면 캐릭터 뒤에 가려 안 보인다. 아직 미는 중이면 참. */
    private fun shove(home: Float, dt: Float): Boolean {
        var busy = false
        for (t in things) {
            if (t.mode != Mode.STAND || t.leaving || grip?.t === t) continue
            val gap = (bodyW + t.body.w) / 2
            if (abs(t.body.x - home) >= gap - PX) continue
            val rows = stoods(t) + Yard.Stood(home, bodyW)
            val side = if (t.body.x < foot.first) -1 else 1
            val to = Yard.clearX(home + side * gap, t.body.w, yard(t.body.w), rows)
            if (abs(to - home) < gap - PX) continue    // 밀 자리가 없다
            val step = Yard.HURRY * dt
            t.body.x += (to - t.body.x).coerceIn(-step, step)
            busy = true
        }
        return busy
    }

    /** 앞에 선 물건과 겹치면 옆으로 비켜 선다 (앉았다 일어난 뒤 등). */
    private fun aside(dt: Float): Boolean {
        val w = bodyW
        val rows = stoods()
        val moving = stood?.first == "비킴"
        if (closet.on || rows.none { abs(x - it.x) < (w + it.w) / 2 - (if (moving) 0f else w * 0.3f) }) return false
        val spot = Yard.clearX(x, w, span(), rows)
        if (abs(spot - x) < PX) return false       // 비킬 자리가 없다
        pose("비킴", "걷기")
        toward(spot, Yard.WALK, dt, 0f)
        return true
    }

    /** 서 있는 그림. 까닭(`key`)이 그대로면 다시 고르지 않는다. */
    private fun pose(key: Any, role: String) {
        if (stood?.first != key) {
            stood = key to if (role.isEmpty()) play.stand(state) else play.clip(role, state.outfit, stage = state.stage)
        }
        val clip = stood?.second ?: return
        if (mascot.buddy?.playing !== clip) mascot.playShow(clip)
    }

    // ================================================================ 물건 다루기
    private fun stoods(but: Thing? = null) =
        things.filter { it !== but && it.mode == Mode.STAND && !it.leaving }.map { Yard.Stood(it.body.x, it.body.w) }

    /** 마당에 물건 하나를 옅게 낸다. 자리가 차 있으면 가장 오래된 것이 사라진다. */
    private fun spawn(item: Item, at: Float): Thing {
        thing(item.name)?.let { drop(it) }
        makeRoom()
        val t = Thing(item, at, FLOOR)
        t.body.stand(Yard.clearX(at, t.body.w, yard(t.body.w), stoods()), FLOOR)
        t.fresh = true
        t.touched = now
        things += t
        had = true
        warm(item)
        return t
    }

    private fun makeRoom() {
        val live = things.filter { !it.cloth && !it.leaving }
        val most = if (hands == Hands.TAP) 1 else Yard.THINGS_MAX
        live.filter { it.mode != Mode.HAND && it.mode != Mode.PIN }.take(max(0, live.size - most + 1)).forEach { remove(it) }
    }

    private fun drop(t: Thing) {
        things.remove(t)
        if (grip?.t === t) grip = null
    }

    private fun remove(t: Thing, fade: Boolean = true) {
        if (grip?.t === t) grip = null
        t.fresh = false
        if (fade && !t.hidden) t.leaving = true else drop(t)
    }

    /** 물건을 놓아준다: 있던 자리에서 떨어져 선다. 뒤따르는 「놓임」은 흘려듣는다. */
    private fun back(t: Thing) {
        if (grip?.t === t) grip = null
        quiet += t.name
        t.touched = now
        t.hidden = false
        if (t.cloth) homeward(t) else fall(t)
    }

    private fun homeward(t: Thing) {
        t.mode = Mode.HOME
        t.from = t.body.x to t.body.y
        t.since = 0f
    }

    /** `aside` 면 캐릭터가 선 자리도 비킨다. */
    private fun fall(t: Thing, vx: Float = 0f, vy: Float = 0f, aside: Boolean = false) {
        t.mode = Mode.FLY
        t.behind = false
        t.thrown = false
        t.clear = false
        val rows = stoods(t) + if (aside) listOf(Yard.Stood(foot.first, bodyW + 6 * PX)) else emptyList()
        Yard.launch(t.body, field, vx, vy) { Yard.clearX(it, t.body.w, yard(t.body.w, falling = true), rows) }
    }

    private fun tickThings(dt: Float) {
        for (t in things.toList()) {
            if (t !in things) continue
            if (t.leaving) {
                t.alpha -= dt / Yard.FADE_SEC
                if (t.alpha <= 0f) drop(t)
                continue
            }
            t.alpha = min(1f, t.alpha + dt / Yard.FADE_SEC)
            if (t.fresh && t.alpha >= 1f) {
                t.fresh = false
                if (t.mode == Mode.STAND) laid(t)
                if (t !in things) continue
            }
            when (t.mode) {
                Mode.STAND -> {
                    val s = yard(t.body.w)
                    t.body.y = FLOOR
                    if (t.body.x !in s) t.body.x = Yard.clearX(t.body.x, t.body.w, s, stoods(t))
                }
                Mode.FLY -> fly(t, dt)
                Mode.HOME -> {
                    t.since += dt
                    val i = play.outfits.values.indexOfFirst { it.item == t.name }
                    val to = opened?.slots?.getOrNull(i)
                    val p = Yard.homeward(t.since)
                    if (to == null) t.leaving = true
                    else t.body.stand(t.from.first + (to.cx - t.from.first) * p, t.from.second + (to.b - t.from.second) * p)
                    if (p >= 1f) drop(t)
                }
                Mode.HAND -> {
                    val over = who()?.let { Yard.overHead(t.body.box, it) } == true
                    val g = grip
                    if (g != null && !t.cloth && g.head.tick(over, now) && !state.rain) tell(PlayWords.OVERHEAD, t, PlayWords.AIR)
                }
                else -> Unit
            }
        }
    }

    private fun fly(t: Thing, dt: Float) {
        val landed = Yard.stepBody(t.body, dt, FLOOR)
        val who = who()
        if (t.thrown && who != null) {            // 던진 것이 캐릭터에 닿으면 받은 것
            if (!Yard.touch(t.body.box, who)) t.clear = true
            else if (t.clear) {
                if (landed) t.mode = Mode.STAND else fall(t)
                quiet += t.name
                val r = run
                if (r != null && r.act.kind == PlayWords.THROWN && r.act.item == t.name && r.scene.then != null) finish()   // 쫓아가 받았다
                else tell(PlayWords.GIVE, t, if (landed) PlayWords.FLOOR else PlayWords.AIR)
                return
            }
        }
        if (landed) {
            t.mode = Mode.STAND
            if (!t.thrown) laid(t)
            t.thrown = false
        }
    }

    /** 바닥에 섰다. 장면이 내려놓은 것이면 흘려듣는다. */
    private fun laid(t: Thing) {
        if (quiet.remove(t.name)) return
        val r = run
        val mine = r != null && (t.name == r.act.item || t.name == r.act.other) && r.act.kind != PlayWords.OVERHEAD && r.act.kind != PlayWords.SHAKE
        if (mine && !soft()) return              // 장면이 쓰는 중인 물건이다
        tell(PlayWords.PUT, t, PlayWords.FLOOR)
    }

    private fun tell(kind: String, t: Thing, spot: String, other: String = "") {
        idle = 0f
        t.touched = now
        ask(Act(kind, t.name, spot, seconds(), other = other))
    }

    /** 손에 든 물건을 캐릭터 손 자리에 둔다. */
    private fun inHand() {
        val (fx, fy) = foot
        val r = run
        thing(state.held)?.let { t ->
            pin(t, fx + mascot.facing * bodyW * 0.36f, fy - TALL * 0.22f)
            t.hidden = drawnIn(mascot.buddy?.playing, state.held)
        }
        if (r == null || !hold || r.pinned.isEmpty() || r.pinned == state.held) return
        val t = thing(r.pinned) ?: return
        if (r.step.layer == "뒤") {
            if (r.step.path == PlayWords.LIFT) pin(t, fx, fy + t.body.h * 0.6f) else pin(t, t.body.x, FLOOR)
            t.behind = true
        } else pin(t, fx + mascot.facing * bodyW * 0.32f, fy - TALL * 0.24f)
    }

    private fun pin(t: Thing, px: Float, py: Float) {
        if (grip?.t === t) grip = null
        t.mode = Mode.PIN
        t.behind = false
        t.body.stand(px, py)
    }

    /** 그 그림에 쥔 물건이 이미 그려져 있나. */
    private fun drawnIn(clip: Buddy.Clip?, item: String): Boolean {
        if (clip == null) return false
        val from = play.outfits[state.outfit]?.roles
        return listOf("쥐고 놂", "가림").any { r ->
            if (from != null) clip in from[r].orEmpty() else clip in play.items[item]?.roles?.get(r).orEmpty() || clip in play.roles[r].orEmpty()
        }
    }

    // ================================================================ 저절로 되는 것
    /** 벗을 때(벽시계)와 「때 됨」(보인 시간). */
    private fun dues(dt: Float) {
        val calm = if (hold) run == null && !reacting else !mascot.playBusy()
        if (state.outfit.isEmpty() || !calm) return
        if (grip?.drag == true) store.touched(clock())
        if (waiting == null && opened == null && can() && store.stripDue(clock())) {
            start(Act(PlayWords.STRIP, at = seconds()))
            return
        }
        val before = wear
        wear += dt
        PlayRules.due(asked(), play, before, wear, seconds())?.let { ask(it) }
    }

    private fun spawnClock() = if (hands == Hands.TAP) clock() / 1000.0 else now / 1000.0

    private fun gave() = plan(gave = true)

    /** 다음에 생길 때를 정한다. 캐릭터 화면은 늘 3초 뒤다. */
    private fun plan(gave: Boolean = false) {
        mem = PlayRules.nextSpawn(mem, spawnClock(), dice, gave)
        if (hands == Hands.TAP) store.setSpawn(mem) else mem = mem.copy(at = spawnClock() + PlayWords.Phone.SCREEN_NEXT)
    }

    /** 오래 안 건드린 물건을 거두고, 때가 되면 하나 낸다. */
    private fun tidy() {
        if (hands == Hands.WEAR) return
        val r = run
        for (t in things.toList()) {
            if (t.cloth || t.leaving) continue
            val using = r != null && (t.name == r.act.item || t.name == r.step.target || t.name == r.pinned) && !r.step.loop
            if (using || t.mode == Mode.HAND) t.touched = now
            else if (now - t.touched >= ms(PlayWords.Tune.SPAWN_STAY)) {
                if (t.name == state.held) state = state.copy(held = "")
                remove(t)
            }
        }
        val names = names()
        if (names.isNotEmpty()) had = true
        else if (had) {                           // 마당이 비었다
            had = false
            if (hands == Hands.ALL || mem.at <= spawnClock()) plan()
        }
        val busy = run != null || reacting || leaving || waiting != null || grip != null || closet.seen || toCloset || !can()
        val s = asked().let { if (hands == Hands.ALL && !gone) it.copy(spot = PlayWords.IN_BAR, yard = names) else it.copy(yard = names) }
        if (!busy && PlayRules.maySpawn(mem, spawnClock(), s)) appear(s)
    }

    private fun appear(s: State) {
        var name = ""
        for (i in 0 until 6) {                    // 홈에는 비가 안 온다
            name = PlayRules.pickSpawn(play, s, mem, dice)
            if (hands != Hands.TAP || PlayWords.WETS !in play.props(name)) break
            name = ""
        }
        val item = play.items[name]
        if (item == null) {
            plan()
            return
        }
        val who = who() ?: return
        val key = item.height * PX
        val at = if (hands == Hands.TAP) Yard.besideX(field, who, key * item.image.w / item.image.h)
        else Yard.spawnX(field, mascot.playHome, TALL, key, dice.chance().toFloat())
        spawn(item, at)
        out = false                               // 저절로 생긴 것은 쳐다보기만 한다. 건드리면 그때부터 논다
        plan()
        mem = mem.copy(last = name)
        if (hands == Hands.TAP) store.setSpawn(mem)
    }

    /** 그 물건으로 곧 틀 그림들을 미리 펼친다. */
    private fun warm(item: Item) {
        val b = mascot.buddy ?: return
        b.warm(play.clip("쳐다봄", state.outfit, item.name, state.stage, peek = true), play.clip("걷기", state.outfit, stage = state.stage, peek = true))
        if (state.outfit.isEmpty()) item.roles.values.take(2).forEach { b.warm(it.firstOrNull()) }
    }

    // ================================================================ 옷장
    private val racks = play.outfits.isNotEmpty()
    private val closet = Yard.ClosetState()
    private var shut = Yard.Box(0f, 0f, 0f, 0f)
    private var opened: Yard.OpenCloset? = null
    private var pulled = false                    // 서랍이 열렸다
    private var goods = listOf<Pair<Item, Yard.Box>>()
    private var toCloset = false                  // 옷장을 꺼내러 가는 중
    private var strolls = mascot.strolls
    private var nudged = 0f                       // 홈: 톡 한 옷장이 들썩이는 남은 초
    private val cloths = play.outfits.values.map { play.items.getValue(it.item) }

    private fun closetX() = Yard.yard(field, bodyW, shutSize().first).hi

    private fun shutSize(): Pair<Float, Float> {
        val w = play.wardrobe ?: return Yard.CLOSET_W * PX to Yard.CLOSET_KEY * PX
        val h = w.height * PX
        return h * w.shut.w / w.shut.h to h
    }

    /** 거닐기 시작할 때 가끔 옷장을 꺼낸다 (10분에 한 번까지). */
    private fun stroll() {
        val began = mascot.strolls != strolls
        strolls = mascot.strolls
        if (!began || !racks || hands == Hands.WEAR || out || hold || waiting != null || closet.seen || !can()) return
        if (hands == Hands.TAP && things.isNotEmpty()) return        // 홈은 자리가 좁다. 캐릭터 화면에는 늘 물건이 있다
        val gap = clock() - store.note(CLOSET_AT, 0L)
        if (gap in 0 until ms(PlayWords.Tune.WARDROBE_GAP) || dice.chance() >= PlayWords.Tune.WARDROBE_P) return
        if (hands == Hands.TAP) showCloset()
        else {
            take()
            toCloset = true
        }
    }

    /** 닫힌 옷장을 올린다. 홈에서는 캐릭터 바로 옆이다 (아이콘에 덜 가리게). */
    private fun showCloset() {
        toCloset = false
        val (w, h) = shutSize()
        var f = field
        if (hands == Hands.TAP) {
            val gap = foot.first + bodyW / 2 + Yard.CLOSET_GAP
            f = if (gap + w <= field.right) field.copy(right = gap + w) else field.copy(right = foot.first - bodyW / 2 - Yard.CLOSET_GAP)
        }
        shut = Yard.closetBox(f, w, h)
        store.setNote(CLOSET_AT, clock())
        closet.show()
        stood = null
        val high = h * mascot.playSpot()[2]
        play.wardrobe?.let { wd ->
            val u = mascot.playSpot()[2]
            thread(isDaemon = true) {
                art.warm(PlayArt.Kind.CLOSET, wd.shut.file, high)
                if (hands == Hands.ALL) art.warm(PlayArt.Kind.CLOSET, wd.open.file, wd.openHeight * PX * u)
            }
        }
    }

    private fun openCloset() {
        val w = play.wardrobe
        val shape = if (w == null) Yard.plainShape(cloths.size) else Yard.OpenShape(w.open.w.toFloat(), w.open.h.toFloat(),
            w.openHeight.toFloat(), w.drawer?.press, w.drawer?.cells.orEmpty(), w.drawer?.image?.h?.toFloat() ?: w.open.h.toFloat())
        shut = shutSize().let { Yard.closetBox(field, it.first, it.second) }
        opened = Yard.openCloset(field, shut, shape,
            cloths.map { Yard.Cloth(it.image.w / it.image.h.toFloat(), w?.spots?.get(it.name)) }, who())
        if (pulled) goods = lay(goods.map { it.first })
    }

    private fun lay(items: List<Item>) = items.zip(opened!!.goods(items.map { it.image.w / it.image.h.toFloat() }))

    private fun closeCloset() {
        closet.hide()
        closet.step(now, 10f)
        opened = null
        pulled = false
        goods = emptyList()
        toCloset = false
        art.drop(PlayArt.Kind.CLOSET)
    }

    private fun tickCloset(dt: Float) {
        if (!closet.seen) return
        val busy = nudged >= NUDGE_SEC || grip?.let { it.slot != null || it.t?.cloth == true } == true
        nudged = max(0f, nudged - dt)
        closet.step(now, dt, busy)
        if (!closet.open) {
            opened = null
            pulled = false
            goods = emptyList()
        }
        if (!closet.seen) art.drop(PlayArt.Kind.CLOSET)
    }

    /** 닫힌 옷장을 눌렀다. 홈에서는 누를 때마다 다음 옷이 발치로 나오고, 입은 옷 차례면 벗는다. */
    private fun pressShut() {
        store.touched(clock())
        if (closet.p < 0.6f) return
        if (hands == Hands.ALL) {
            closet.press(now)
            if (closet.open) {
                openCloset()
                if (hold) mascot.playAt(x, y, 1)
                else if (can()) take()
            }
            return
        }
        nudged = NUDGE_SEC
        val name = after(PlayStore.CLOSET_TURN, cloths.map { it.name }, 1).firstOrNull() ?: return
        if (name == play.outfits[state.outfit]?.item) {
            ask(Act(PlayWords.STRIP, at = seconds()))
            return
        }
        val who = who() ?: return
        val item = play.items.getValue(name)
        spawn(item, Yard.besideX(field, who, item.height * PX * item.image.w / item.image.h))
        out = true
    }

    /** 적어 둔 이름 다음부터 `n` 개. 마당에 이미 있는 것은 건너뛴다. */
    private fun after(note: String, names: List<String>, n: Int): List<String> {
        val at = names.indexOf(store.note(note, "")) + 1
        val got = (names.drop(at) + names.take(at)).filter { thing(it) == null }.take(n)
        got.lastOrNull()?.let { store.setNote(note, it) }
        return got
    }

    private fun pressOpen(hit: Yard.Hit, gx: Float, gy: Float) {
        closet.touched(now)
        store.touched(clock())
        when (hit.part) {
            Yard.Part.CLOTH, Yard.Part.GOOD -> grip = Grip(gx, gy, slot = hit)
            Yard.Part.DRAWER -> {
                pulled = !pulled
                goods = if (!pulled) emptyList()
                else lay(after(PlayStore.DRAWER_TURN, PlayRules.inTurn(play, wear = false), min(DRAWER_N, play.wardrobe!!.drawer!!.cells.size))
                    .map { play.items.getValue(it) })
            }
            Yard.Part.CLOSE -> closet.press(now)
        }
    }

    /** 옷장에서 옷이나 서랍 속 물건을 꺼내 든다. 입고 있는 옷 자리면 꺼낼 것이 없다. */
    private fun takeOut(hit: Yard.Hit): Thing? {
        val box: Yard.Box
        val item: Item
        val cloth = hit.part == Yard.Part.CLOTH
        if (cloth) {
            item = cloths[hit.i]
            box = opened?.slots?.getOrNull(hit.i) ?: return null
            if (item.name == play.outfits[state.outfit]?.item) return null
        } else {
            val got = goods.getOrNull(hit.i) ?: return null
            item = got.first
            box = got.second
            goods = goods - got
            thing(item.name)?.let { drop(it) }
            makeRoom()
        }
        val t = Thing(item, box.cx, box.b, cloth)
        t.alpha = 1f
        t.touched = now
        things += t
        if (!cloth) {
            had = true
            out = true
            warm(item)
        }
        return t
    }

    // ================================================================ 손가락: 물건과 옷장
    /**
     * 손가락 하나 (`MotionEvent` 의 동작과 px). 물건이나 옷장이 받았으면 참이고, 그 손가락은 뗄 때까지 무대 것이다.
     * 「톡만」이면 누르는 순간 바로 한다(홈 화면에서는 떼기가 안 올 수 있다).
     */
    fun touch(action: Int, px: Float, py: Float, ms: Long): Boolean {
        val (cx, cy, u) = mascot.playSpot().let { Triple(it[0], it[1], it[2]) }
        if (!on || hands == Hands.WEAR || u <= 0f) return false
        now = max(now, ms)
        val gx = (px - cx) / u
        val gy = (py - cy) / u
        val g = grip
        return when (action) {
            MotionEvent.ACTION_DOWN -> down(gx, gy, finger / u, mascot.hits(cx, cy, u, px, py))
            MotionEvent.ACTION_MOVE -> {
                if (g != null) drag(g, gx, gy, ms)
                g != null || owns
            }
            MotionEvent.ACTION_UP -> {
                if (g != null) up(g, ms)
                (g != null || owns).also { grip = null; owns = false }
            }
            MotionEvent.ACTION_CANCEL -> {
                g?.t?.takeIf { g.drag }?.let { back(it) }
                (g != null || owns).also { grip = null; owns = false }
            }
            else -> g != null || owns
        }
    }

    private var owns = false                      // 이번 손가락은 무대가 받았다

    private fun down(gx: Float, gy: Float, least: Float, onBody: Boolean): Boolean {
        grip = null
        owns = false
        if (mascot.playOff()) return false
        val able = things.filter { !it.cloth && !it.leaving && !it.hidden && it.mode != Mode.PIN && it.mode != Mode.HOME }
        // 캐릭터 몸 위를 눌렀으면 물건은 그려진 만큼만 본다: 곁에 선 물건이 캐릭터 톡을 가로채지 않게
        val i = Yard.pressed(able.map { it.body.box }, gx, gy, if (onBody) 0f else least)
        val c = opened
        if (i != null) {
            if (hands == Hands.TAP) tapThing(able[i]) else grip = Grip(gx, gy, able[i])
        } else if (c != null && closet.open && c.at(gx, gy, if (pulled) goods.map { it.second } else null) != null) {
            pressOpen(c.at(gx, gy, if (pulled) goods.map { it.second } else null)!!, gx, gy)
        } else if (!onBody && opened == null && closet.on && Yard.pressed(listOf(shut), gx, gy, least) != null) pressShut()
        else return false
        owns = true
        return true
    }

    private fun tapThing(t: Thing) {
        out = true
        store.touched(clock())
        tell(PlayWords.GIVE, t, if (t.mode == Mode.FLY || t.mode == Mode.FLOAT) PlayWords.AIR else PlayWords.FLOOR)
        if (t.mode == Mode.FLY) quiet += t.name
    }

    private fun drag(g: Grip, gx: Float, gy: Float, ms: Long) {
        val first = !g.drag
        if (first) {
            if (hypot(gx - g.x, gy - g.y) <= Yard.SLOP) return
            val t = g.t ?: takeOut(g.slot!!) ?: return
            g.t = t
            g.drag = true
            t.mode = Mode.HAND
            t.behind = false
            t.fresh = false
            t.thrown = false
            t.alpha = 1f
        }
        val t = g.t ?: return
        val b = field.box
        t.body.stand(Yard.clamp(gx, b.l, b.r), Yard.clamp(gy - FINGER_GAP, b.t + t.body.h, b.b))
        g.trail.removeAll { ms - it.ms > 300 }
        g.trail += Yard.Dot(ms, gx, gy)
        if (first) grabbedThing(t)
        if (grip === g && g.shake.feed(gx, gy, ms) && !t.cloth) tell(PlayWords.SHAKE, t, PlayWords.AIR)
    }

    private fun grabbedThing(t: Thing) {
        idle = 0f
        store.touched(clock())
        if (t.cloth) return
        out = true
        t.touched = now
        quiet -= t.name
        if (waiting?.first?.item == t.name) waiting = null
        warm(t.item)
        val r = run
        if (r != null && (r.pinned == t.name || soft() && r.act.kind != PlayWords.RAIN)) stop()
    }

    private fun up(g: Grip, ms: Long) {
        grip = null
        if (!g.drag) {
            val slot = g.slot
            if (slot == null) g.t?.takeIf { it in things && !it.leaving }?.let { tapThing(it) }
            else if (slot.part == Yard.Part.GOOD) takeOut(slot)?.let {      // 서랍 속 물건을 톡: 밖으로 튀어나온다
                grabbedThing(it)
                fall(it, 0f, Yard.DRAWER_POP, aside = true)
            } else {
                val name = cloths[slot.i].name
                if (name == play.outfits[state.outfit]?.item) ask(Act(PlayWords.STRIP, at = seconds()))
                else ask(Act(PlayWords.GIVE, name, PlayWords.RIGHT_END, seconds()))
            }
            return
        }
        val t = g.t ?: return
        if (t !in things) return
        val who = who()
        val near = who != null && Yard.touch(t.body.box, who, Yard.NEAR)
        if (t.cloth) {
            homeward(t)                            // 캐릭터가 입으면 장면이 없앤다
            if (near) tell(PlayWords.GIVE, t, PlayWords.AIR)
            return
        }
        if (t.aloft) {
            letFloat(t, who, near)
            return
        }
        val v = Yard.handSpeed(g.trail, ms)
        if (Yard.thrown(v)) {
            fall(t, v.first, v.second)
            t.thrown = true
            tell(PlayWords.THROWN, t, PlayWords.AIR)
            return
        }
        val other = things.firstOrNull { it !== t && it.mode == Mode.STAND && !it.cloth && !it.leaving && Yard.touch(it.body.box, t.body.box, -3 * PX) }
        fall(t)
        if (near || other != null) quiet += t.name
        if (near) tell(PlayWords.GIVE, t, PlayWords.AIR)
        else if (other != null) tell(PlayWords.MIX, t, PlayWords.AIR, other.name)
    }

    // ================================================================ 캐릭터에게 한 일
    private fun tapped(): Boolean {
        if (!on) return false
        idle = 0f
        store.touched(clock())
        val r = run
        if (!reacting && r != null && r.on && r.step.tap) {
            next()
            return true
        }
        if (!reacting && start(Act(PlayWords.PRESS, at = seconds()))) return true
        stop()
        leaving = false
        toCloset = false
        if (hold) {
            mascot.playShow(null)
            reacting = true
        }
        return false
    }

    private fun held() {
        if (!on || state.outfit.isEmpty() || hands == Hands.TAP) return
        mascot.cancel()                            // 이 누르기는 여기서 끝: 떼도 안 튕긴다
        reacting = false
        val act = Act(PlayWords.STRIP, at = seconds())
        if (mascot.playFree() && start(act)) go(0f)        // 이 프레임부터 바로: 서 있는 그림이 사이에 안 낀다
        else ask(act)
    }

    private fun grabbed() {
        if (!on) return
        store.touched(clock())
        stop()
        waiting = null
        toCloset = false
        release()
        idle = 0f
        val (s, ops) = PlayRules.grab(state, play)
        state = s
        for (op in ops) thing(op.item)?.let { back(it) }
    }

    private fun shaken() {
        if (!on) return
        val act = Act(PlayWords.SHAKE, at = seconds())
        val scene = PlayRules.decide(asked(), act, play, dice)
        if (scene.native) return
        state = PlayRules.settle(state, act, scene)
        bits.splash(bodyW, TALL)
    }

    /** 끌던 캐릭터를 놓았다. 놀이가 받았으면 참, 아니면 원래대로 떨어지거나 날아간다. */
    private fun put(px: Float, py: Float, vx: Float, vy: Float): Boolean {
        if (!on || hands != Hands.ALL) return false
        if (vx != 0f || vy != 0f) return start(Act(PlayWords.FLING, at = seconds()))
        val high = py < FLOOR - HIGH
        val s = Yard.yard(field, bodyW)
        if (play.tryout && !high && px <= s.lo + Yard.EDGE) {
            turnUp(px)
            return false
        }
        val rows = things.filter { it.mode == Mode.STAND && !it.cloth && !it.leaving }
        Yard.under(rows.map { it.body.box }, Yard.Box(px - bodyW / 2, py - TALL, px + bodyW / 2, min(FLOOR, py + Yard.NEAR)))?.let {
            out = true
            if (start(Act(PlayWords.MOUNT, rows[it].name, PlayWords.FLOOR, seconds()))) return true
        }
        if (racks && !high && px >= s.hi - Yard.EDGE) {
            if (!closet.on) showCloset()
            take()
            mascot.playShow(null)
            return true
        }
        return high && start(Act(PlayWords.DROP, at = seconds()))
    }

    /** 왼쪽 끝에 놓았다: 아직 안 나온 물건을 차례로 하나 낸다. 놓은 자리는 비워 둔다. */
    private fun turnUp(at: Float) {
        val item = after(PlayStore.LEFT_TURN, PlayRules.inTurn(play), 1).firstOrNull()?.let { play.items[it] } ?: return
        val w = item.height * PX * item.image.w / item.image.h
        spawn(item, Yard.clearX(at, w, yard(w), stoods() + Yard.Stood(at, bodyW + 6 * PX)))
    }

    // ================================================================ 비
    private val rain = Yard.Rain { dice.pick(it) }
    private var cloudT = 0f
    private var pouring = false

    /** 비구름은 떨어지지 않고 떠 있고, 비가 오는 동안 캐릭터를 따라온다. */
    private fun cloud(dt: Float) {
        val clouds = things.filter { PlayWords.WETS in it.item.props && !it.leaving && !it.cloth }
        val top = FLOOR - TALL - Yard.CLOUD_UP
        for (t in clouds) if (!t.aloft) {
            t.aloft = true
            t.fresh = false
            if (t.mode == Mode.HAND) continue
            t.mode = Mode.FLOAT
            t.body.stand(t.body.x, min(t.body.y, top))
            if (!state.rain && run?.scene?.then?.kind != PlayWords.RAIN) tell(PlayWords.PUT, t, PlayWords.AIR)
        }
        if (!state.rain) {
            cloudT = 0f
            return
        }
        val t = clouds.firstOrNull()
        if (t != null && t.mode == Mode.FLOAT) {
            cloudT += dt
            val k = min(1f, dt * 4)
            t.body.stand(t.body.x + (foot.first - t.body.x) * k, t.body.y + (top - t.body.y) * k)
            t.touched = now
            if (cloudT < CLOUD_SEC) return
            remove(t)
            gave()
        } else if (t != null) {
            cloudT = 0f
            return
        }
        if (can() && soft()) start(Act(PlayWords.DRY, at = seconds()))     // 구름이 갔다: 그친다
        state = state.copy(rain = false)
    }

    /** 뜨는 것을 손에서 놓았다. */
    private fun letFloat(t: Thing, who: Yard.Box?, near: Boolean) {
        t.mode = Mode.FLOAT
        val low = things.firstOrNull { it !== t && it.mode == Mode.STAND && !it.cloth && !it.leaving &&
            abs(it.body.x - t.body.x) <= (it.body.w + t.body.w) / 2 && t.body.y <= it.body.y }
        val raining = state.rain || run?.scene?.then?.kind == PlayWords.RAIN
        when {
            low != null -> tell(PlayWords.MIX, t, PlayWords.AIR, low.name)
            raining -> Unit
            near || who != null && Yard.overHead(t.body.box, who) -> tell(PlayWords.GIVE, t, PlayWords.AIR)
            else -> tell(PlayWords.PUT, t, PlayWords.AIR)
        }
    }

    private fun pour(dt: Float) {
        val rows = play.rain ?: return
        val had = rain.seen
        pouring = rain.tick(dt, state.rain, rows.lines.size, rows.pools.size, foot.first)
        if (had && !rain.seen) art.drop(PlayArt.Kind.RAIN)
    }

    private fun drawRain(c: Canvas, ox: Float, oy: Float, u: Float) {
        val rows = play.rain ?: return
        if (!rain.seen) return
        val floor = oy + FLOOR * u
        rows.pools.getOrNull(rain.pool)?.let {
            art.pool(c, reel(it.reel), ox + rain.poolX * u, floor, it.height * PX * u * rain.poolSize, rain.ms, rain.alpha)
        }
        if (!pouring) return
        val (fx, fy) = foot
        val t = things.firstOrNull { PlayWords.WETS in it.item.props && !it.leaving }
        val cloud = t?.body?.x ?: fx
        val at = if (abs(cloud - fx) > Yard.RAIN_LOW) cloud else fx         // 구름을 멀리 들고 있다: 비는 구름을 따라간다
        val head = t?.let { it.body.y - 4 * PX } ?: (FLOOR - TALL - Yard.CLOUD_UP)
        val shape = Yard.rainShape(at, cloud, head, FLOOR)
        for (i in shape.indices) shape[i] = (if (i % 2 == 0) ox else oy) + shape[i] * u
        val r = run
        val cover = if (r != null && r.on && r.step.role == "가림")
            PlayArt.rect(Yard.Box(fx - bodyW * 0.42f, fy - TALL * 0.72f, fx + bodyW * 0.42f, FLOOR), ox, oy, u) else null
        fun pick(it: RainArt.Tile) = reel(if (art.ink.dark) it.dark else it.light)
        val line = rows.lines[rain.kind]
        val k = PX * u * Yard.RAIN_FINE
        pouring = art.rain(c, pick(line), line.height * k, rows.drops?.let { pick(it) }, (rows.drops?.height ?: 1) * k,
            shape, ox + field.left * u, rain.ms, cover)
    }

    private fun reel(it: Buddy.Clip) = PlayArt.Reel(it.file, it.w, it.h, it.cols, it.ms)

    private fun dropRain() {
        rain.clear()
        pouring = false
        cloudT = 0f
    }

    // ================================================================ 그리기
    /** 젖은 물방울 · 반짝 · 오르는 글자. */
    private fun spray(dt: Float) {
        pour(dt)
        bits.step(dt)
        val r = run?.takeIf { it.on }
        if (!gone && (r?.step?.fx == "물방울" || state.wet > 0 && hold)) {
            drip += dt
            if (drip >= Yard.DRIP_SEC) {
                drip = 0f
                if (!(state.rain && pouring)) bits.drip(bodyW, TALL, state.rain)      // 빗줄기 그림이 있으면 그것이 내린다
            }
        }
        beat += dt
        if (r?.step?.fx == "반짝" && beat >= SPARK_SEC) {
            beat = 0f
            bits.sparkle(bodyW, TALL)
        }
    }

    /** 캐릭터를 옷장보다 앞에 그릴 때인가: 입고 벗는 장면이 도는 동안. */
    private fun dressing() = run?.let { it.on && (it.step.role == "입음" || it.step.role == "벗음") } == true

    private fun inFront(t: Thing) = when (t.mode) {
        Mode.HAND, Mode.HOME, Mode.FLY -> true
        Mode.PIN -> !t.behind
        else -> opened != null || gone && t.name == run?.step?.target
    }

    /** 캐릭터 뒤: 비 · 닫힌 옷장 · 바닥의 물건. */
    fun drawBack(c: Canvas) {
        val (ox, oy, u) = mascot.playSpot().let { Triple(it[0], it[1], it[2]) }
        if (!on || u <= 0f) return
        drawRain(c, ox, oy, u)
        if (closet.seen && opened == null) {
            val up = if (nudged > 0) sin(nudged / NUDGE_SEC * Math.PI.toFloat()) * 0.08f * shut.h else 0f
            art.closetShut(c, play.wardrobe?.shut?.file, PlayArt.rect(Yard.Box(shut.l, shut.t - up, shut.r, shut.b), ox, oy, u), closet.p)
        }
        if (dressing()) drawOpen(c, ox, oy, u)
        for (t in things) if (!inFront(t)) drawThing(c, t, ox, oy, u)
        if (hold && !gone && y < FLOOR - 2 * PX) art.shadow(c, ox + x * u, oy + FLOOR * u, bodyW * u, (FLOOR - y) * u)
    }

    /** 캐릭터 앞: 열린 옷장 · 손에 든 물건 · 물방울과 글자. 옷장이 앞인 까닭은 누름도 옷장이 먼저 받기 때문이다. */
    fun drawFront(c: Canvas) {
        val (ox, oy, u) = mascot.playSpot().let { Triple(it[0], it[1], it[2]) }
        if (!on || u <= 0f) return
        if (!dressing()) drawOpen(c, ox, oy, u)
        for (t in things) if (inFront(t) && t.mode != Mode.HAND) drawThing(c, t, ox, oy, u)
        for (t in things) if (t.mode == Mode.HAND) drawThing(c, t, ox, oy, u)
        val (fx, fy) = foot
        if (bits.all.isNotEmpty()) art.bits(c, bits.all, ox + fx * u, oy + fy * u, u)
    }

    private fun drawThing(c: Canvas, t: Thing, ox: Float, oy: Float, u: Float) {
        if (t.hidden) return
        val high = FLOOR - t.body.y
        if (high > PX && t.mode != Mode.PIN && t.mode != Mode.HOME && !t.cloth) {
            art.shadow(c, ox + t.body.x * u, oy + FLOOR * u, t.body.w * u, high * u, t.alpha)
        }
        art.thing(c, t.item.image.file, PlayArt.rect(t.body.box.move(t.shift, 0f), ox, oy, u), t.alpha)
    }

    private fun drawOpen(c: Canvas, ox: Float, oy: Float, u: Float) {
        val o = opened ?: return
        val w = play.wardrobe
        fun at(b: Yard.Box) = PlayArt.rect(b, ox, oy, u)
        val worn = play.outfits[state.outfit]?.item
        val hung = cloths.mapIndexed { i, it -> PlayArt.Hung(it.image.file, at(o.slots[i]), it.name == worn || things.any { t -> t.cloth && t.name == it.name }) }
        val inside = goods.map { PlayArt.Hung(it.first.image.file, at(it.second)) }
        val lit = grip?.slot?.let { if (it.part == Yard.Part.CLOTH) hung.getOrNull(it.i) else inside.getOrNull(it.i) }?.takeIf { grip?.drag == false }
        art.closetOpen(c, if (pulled) w?.drawer?.image?.file else w?.open?.file, at(if (pulled) o.pulledBox else o.box), hung, inside, at(o.closeMark()), lit)
    }

    // ================================================================ 시험이 보는 창
    /** 시험이 물건 하나를 바로 세운다. */
    internal fun place(name: String, at: Float) { spawn(play.items.getValue(name), at) }

    /** 지금 무대의 모습 (화면에는 안 쓴다). */
    class Look(
        val role: String, val step: Int, val shown: Boolean, val act: String, val state: State, val out: Boolean, val hold: Boolean,
        val gone: Boolean, val x: Float, val y: Float, val things: Map<String, Yard.Box>, val closet: Yard.ClosetState,
        val opened: Yard.OpenCloset?, val goods: List<Pair<String, Yard.Box>>, val shut: Yard.Box, val raining: Boolean, val bits: Int,
        val next: Spawn, val hands: String, val target: String,
    )

    fun look(): Look = foot.let { (fx, fy) ->
        Look(run?.step?.role ?: "", run?.i ?: -1, run?.on == true, run?.act?.kind ?: "", asked(), out, hold, gone, fx, fy,
            things.filter { !it.leaving }.associate { it.name to it.body.box }, closet, opened, goods.map { it.first.name to it.second }, shut,
            rain.seen, bits.all.size, mem, things.firstOrNull { it.mode == Mode.HAND }?.name ?: "", run?.act?.item ?: "")
    }

    companion object {
        private const val PX = Yard.PX
        /** 바닥선 (칸, 몸 한가운데 기준). */
        val FLOOR = MascotSprite.ROWS / 2f
        private const val TALL = 13f                   // 캐릭터 키 (칸, `Mascot.BUDDY_H`)
        private const val FINGER_GAP = 1f              // 든 물건은 손끝보다 이만큼 위
        private const val WAIT_MS = 8_000L             // 지금 못 받는 일은 이만큼 기다렸다 한다
        private const val PIC_WAIT = 5f                // 그림이 안 펼쳐져도 이만큼 뒤에는 넘어간다
        private const val TO_MAX = 15f
        private const val TEXT_SEC = 0.45f
        private const val SPARK_SEC = 0.27f
        private const val LOST_HEAD = 0.6f
        private const val HOP_NEAR = 80 * PX           // 이보다 멀면 뛰어 돌아간다
        private const val HIGH = 60 * PX               // 바닥에서 이만큼 위에서 놓으면 떨어뜨린 것
        private const val CLOUD_SEC = 12f              // 손에서 떠난 비구름이 비를 뿌리는 시간
        private const val DRAWER_N = 6
        private const val NUDGE_SEC = 0.25f
        private const val CLOSET_AT = "옷장 나온 때"
        private val SHIVER = floatArrayOf(0f, 1f, 0f, -1f)
        private val SOFT = setOf("쳐다봄", "갸웃", "걷기", "뛰기", "올려다봄", "조름")
        private val FREE = setOf(PlayWords.GIVE, PlayWords.PUT, PlayWords.HIGH, PlayWords.THROWN)

        /** 화면(그리는 네모) 하나를 마당으로. (`cx`, `cy`)·`u` 는 `mascot.step` 에 주는 것과 같은 값, `w`·`h` 는 px. */
        fun fieldOf(cx: Float, cy: Float, u: Float, w: Float, h: Float): Yard.Field {
            val box = Yard.Box(-cx / u, -cy / u, (w - cx) / u, (h - cy) / u)
            return Yard.Field(FLOOR, box.l, box.r, box)
        }

        /**
         * 지금 선 캐릭터에 맞는 무대. `BuddyPack.sync` 바로 뒤에 매 프레임 불러도 된다: 캐릭터가 그대로면 `old` 를 돌려준다.
         * 놀이 자료가 없으면(클로디 포함) null 이고 무대가 안 생긴다.
         */
        fun sync(old: PlayStage?, ctx: Context, mascot: Mascot, hands: Hands): PlayStage? {
            val ch = mascot.buddy?.character
            if (old != null && old.play === ch?.play) return old
            old?.detach()
            val play = ch?.play ?: return null
            return PlayStage(mascot, play, PlayStore(ctx, ch.name), hands)
        }

        /** 무대가 없는 곳(위젯)이 그리기 전에: 벗을 때가 지난 차림을 벗겨 적는다. 벗겼으면 참. */
        fun stripOverdue(store: PlayStore, now: Long = System.currentTimeMillis()): Boolean {
            if (!store.stripDue(now)) return false
            store.setOutfit("", now = now)
            return true
        }
    }
}
