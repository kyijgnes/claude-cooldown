package com.kyijgnes.cooldown.play

import com.kyijgnes.cooldown.play.PlayWords.BACK
import com.kyijgnes.cooldown.play.PlayWords.BITE
import com.kyijgnes.cooldown.play.PlayWords.COVER
import com.kyijgnes.cooldown.play.PlayWords.DRIFT
import com.kyijgnes.cooldown.play.PlayWords.DROP
import com.kyijgnes.cooldown.play.PlayWords.DRY
import com.kyijgnes.cooldown.play.PlayWords.DUE
import com.kyijgnes.cooldown.play.PlayWords.EATEN
import com.kyijgnes.cooldown.play.PlayWords.FETCH
import com.kyijgnes.cooldown.play.PlayWords.FLING
import com.kyijgnes.cooldown.play.PlayWords.FLOAT
import com.kyijgnes.cooldown.play.PlayWords.FLOOR
import com.kyijgnes.cooldown.play.PlayWords.FOOD
import com.kyijgnes.cooldown.play.PlayWords.GIVE
import com.kyijgnes.cooldown.play.PlayWords.GLIDE
import com.kyijgnes.cooldown.play.PlayWords.GONE
import com.kyijgnes.cooldown.play.PlayWords.GROW
import com.kyijgnes.cooldown.play.PlayWords.HEAVY
import com.kyijgnes.cooldown.play.PlayWords.HIDE
import com.kyijgnes.cooldown.play.PlayWords.HIGH
import com.kyijgnes.cooldown.play.PlayWords.HOLD
import com.kyijgnes.cooldown.play.PlayWords.INSIDE
import com.kyijgnes.cooldown.play.PlayWords.IN_BAR
import com.kyijgnes.cooldown.play.PlayWords.LAY
import com.kyijgnes.cooldown.play.PlayWords.LIFT
import com.kyijgnes.cooldown.play.PlayWords.LOVES_WET
import com.kyijgnes.cooldown.play.PlayWords.MIX
import com.kyijgnes.cooldown.play.PlayWords.MOUNT
import com.kyijgnes.cooldown.play.PlayWords.OVERHEAD
import com.kyijgnes.cooldown.play.PlayWords.PACE
import com.kyijgnes.cooldown.play.PlayWords.PRESS
import com.kyijgnes.cooldown.play.PlayWords.PUT
import com.kyijgnes.cooldown.play.PlayWords.RAIN
import com.kyijgnes.cooldown.play.PlayWords.RIDE
import com.kyijgnes.cooldown.play.PlayWords.SAME
import com.kyijgnes.cooldown.play.PlayWords.SECS
import com.kyijgnes.cooldown.play.PlayWords.SHAKE
import com.kyijgnes.cooldown.play.PlayWords.SHY
import com.kyijgnes.cooldown.play.PlayWords.SIT
import com.kyijgnes.cooldown.play.PlayWords.STAY
import com.kyijgnes.cooldown.play.PlayWords.STRIP
import com.kyijgnes.cooldown.play.PlayWords.SWAP
import com.kyijgnes.cooldown.play.PlayWords.TAKE
import com.kyijgnes.cooldown.play.PlayWords.THINK
import com.kyijgnes.cooldown.play.PlayWords.THROWN
import com.kyijgnes.cooldown.play.PlayWords.TO
import com.kyijgnes.cooldown.play.PlayWords.TO_CLOSET
import com.kyijgnes.cooldown.play.PlayWords.Tune
import com.kyijgnes.cooldown.play.PlayWords.VANISH
import com.kyijgnes.cooldown.play.PlayWords.WEAR
import com.kyijgnes.cooldown.play.PlayWords.WETS
import java.math.BigDecimal
import java.math.RoundingMode
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.random.Random

/** 기억 한 줄: 무엇을 했고 어떻게 끝났나. */
data class Memo(val kind: String, val item: String, val at: Double, val result: String)

data class State(
    val outfit: String = "",               // 차림 이름 (`PlayStore` 에 남는다)
    val stage: String = "",                // 차림 단계: 빈 값 · 1 · 2 …(파먹는 중) · 먹음(다 파먹음)
    val wet: Double = 0.0,                 // 젖음이 몇 초 남았나
    val full: Int = 0,                     // 배부름 0~3
    val held: String = "",                 // 쥔 물건
    val spot: String = IN_BAR,             // 자리 (`SPOTS`)
    val mood: String = "보통",             // 기분 (`MOODS`)
    val memory: List<Memo> = emptyList(),  // 최근 여덟, 오래된 것부터
    val yard: List<String> = emptyList(),  // 마당에 나와 있는 물건 이름들
    val rain: Boolean = false,             // 비가 오는 중인가
    val digest: Double = 0.0,              // 배부름이 1 내려가기까지 지난 초
)

/** 한 일 하나. `at` 은 지금 시각(초, 뒤로 안 가는 시계). */
data class Act(
    val kind: String,
    val item: String = "",                 // 물건 이름. `흔듦`·`떨어뜨림`·`날림`·`누름` 에서 비면 캐릭터
    val spot: String = "",                 // 물건이 있는 자리
    val at: Double = 0.0,
    val other: String = "",                // `물건끼리` 의 아래쪽 물건
    val sec: Double = 0.0,                 // `때 됨`: 차림을 입은 지 몇 초 (`due` 가 채운다)
    val far: Boolean = false,              // `줌`: 물건이 떨어져 있다. 걸어가는 걸음이 앞에 붙는다
    val chain: Boolean = false,            // 앞 장면의 `then` 으로 이어진 것
)

data class Step(
    val role: String,                      // 구실(`ROLE_MOTION`·팩이 정한 이름) 또는 원래 동작 이름
    val sec: Double = 2.0,
    val path: String = STAY,
    val pace: Double = 1.0,                // 그림 넘기는 빠르기 0.5~1.6
    val face: String = "",                 // "물건 쪽" 이면 물건을 보고 선다. 빈 값이면 방향을 안 바꾼다(움직이는 길은 가는 쪽)
    val fx: String = "",                   // 덧그림 (`FXS`)
    val layer: String = "",                // 물건 순서 (`LAYERS`)
    val tap: Boolean = false,              // 누르면 다음 걸음
    val loop: Boolean = false,             // 새 한 일이 오거나 (tap 이면) 누를 때까지 되풀이
    val text: String = "",                 // 도는 동안 오르는 글자
    val last: String = "",                 // 걸음 끝에 한 번 오르는 글자
    val target: String = "",               // 길이 가리키는 물건
    val item: String = "",                 // 그림을 고를 때 쓰는 물건 (그 물건만의 그림)
    val outfit: String = "",               // 이 걸음에서 입고 있는 차림
    val stage: String = "",
    val hide: String = "",                 // 그림 안에 이미 있어서 걸음 동안 감출 마당 물건
)

/**
 * 물건 바꿈. 없앰 · 돌려놓음(제자리로) · 바꿈(`to` 로) · 쥠(거두고 손에) · 내려놓음(발치에 다시 섬)
 * · 가져옴(손 높이로 들고 있다가 장면이 끝나면 발치에 놓임) · 옷장으로.
 */
data class ThingOp(val op: String, val item: String, val to: String = "", val fx: String = "")

/** 장면이 바꾸는 상태. 안 바꾸는 칸은 null 이다. */
data class Changes(
    val outfit: String? = null, val stage: String? = null, val wet: Double? = null, val full: Int? = null,
    val held: String? = null, val rain: Boolean? = null,
)

data class Scene(
    val steps: List<Step>,
    val changes: Changes = Changes(),
    val things: List<ThingOp> = emptyList(),
    val at: Int = 0,                       // 몇 번째 걸음이 시작될 때 바꾸나 (PC `when`)
    val then: Act? = null,
    val native: Boolean = false,           // 원래 반응 그대로
    val result: String = "",               // 기억에 남는 결과. 비면 안 남긴다
)

/** 물건이 저절로 생기는 때의 기억. */
data class Spawn(
    val at: Double = 0.0,                  // 다음에 생길 때
    val bonus: Int = 0,                    // 준 뒤 빨리 더 나온 횟수
    val last: String = "",                 // 마지막에 생긴 물건
)

/** 주사위. PC 와 폰의 난수는 같은 씨로도 값이 달라서, 규칙은 이것만 묻고 시험은 값을 정해 준다. */
interface Dice {
    fun uniform(a: Double, b: Double): Double
    fun chance(): Double
    fun pick(n: Int): Int

    companion object {
        fun of(r: Random): Dice = object : Dice {
            override fun uniform(a: Double, b: Double) = a + (b - a) * r.nextDouble()
            override fun chance() = r.nextDouble()
            override fun pick(n: Int) = r.nextInt(n)
        }
    }
}

/**
 * 놀이 규칙: 무엇을 하면 무슨 장면이 나오나. PC `pc/cooldown_play.py` 를 손으로 옮긴 것이다(안드로이드 없음).
 *
 * ★ 함수 이름과 차례를 PC 와 같게 둔다. PC 를 고치면 `pc/tests/play_cases.py` 를 다시 돌리고 여기를 같이 고친다.
 *   같은 사례 파일(`play_cases.json`)을 PC 와 폰이 함께 본다.
 *
 * 고르는 차례: ① 팩이 따로 적은 조합 → ② 성질 기본 규칙 → ③ 받침 반응. 셋째는 늘 답이 있어서 빈 장면이 없다.
 *
 * 무대가 지킬 것
 * - 걸음을 차례로 튼다. `Scene.at` 번째 걸음이 **시작될 때** `things` 를 옮기고 `settle` 로 상태를 바꾼다.
 *   그 전에 접힌 장면은 아무것도 바꾸지 않는다.
 * - 끝까지 튼 장면에 `then` 이 있으면 그것을 다음 한 일로 다시 묻는다.
 * - `native` 면 원래 하던 반응을 그대로 한다. 걸음은 참고로만 들어 있다.
 * - `State.spot`·`yard`·`mood` 는 물을 때마다 채운다. 나머지는 `settle`·`fade`·`grab` 이 돌려준 것을 쥔다.
 * - `놓임` 은 사용자가 놓았거나 저절로 생겼을 때만 알린다(장면이 내려놓은 것까지 알리면 같은 장면이 되풀이된다).
 */
object PlayRules {

    /** 상태 + 한 일 → 장면. 같은 입력(주사위까지)이면 같은 답이다. */
    fun decide(state: State, act: Act, play: Play, dice: Dice): Scene {
        val s = if (state.outfit.isNotEmpty() && state.outfit !in play.outfits) state.copy(outfit = "", stage = "") else state
        val scene = combo(s, act, play, rest = false)
            ?: rule(s, act, play, dice)
            ?: combo(s, act, play, rest = true)
            ?: shy(s, act)
        return finish(s, act, scene)
    }

    private fun secs(role: String) = SECS[role] ?: 2.0

    private fun step(role: String, sec: Double? = null, path: String = STAY) = Step(role, sec ?: secs(role), path)

    private fun walk(item: String, role: String = "걷기", pace: Double = 1.0) =
        Step(role, secs(role), TO, pace = pace, target = item)

    private fun look(item: String) = step("쳐다봄").copy(face = if (item.isNotEmpty()) TO else "", target = item)

    private fun scene(vararg steps: Step, changes: Changes = Changes(), things: List<ThingOp> = emptyList(),
                      at: Int = 0, then: Act? = null, native: Boolean = false, result: String = "") =
        Scene(steps.toList(), changes, things, at, then, native, result)

    /** 성질 기본 규칙 (PC 설계 3.2 의 표). 맞는 줄이 없으면 null. */
    private fun rule(s: State, a: Act, play: Play, dice: Dice): Scene? {
        val p = play.props(a.item)
        val worn = play.worn(s.outfit)
        val held = play.props(s.held)
        when (a.kind) {
            GIVE, MOUNT -> return give(s, a, play, p, dice)
            PUT -> {
                if (FOOD in p && s.spot != IN_BAR) return scene(walk(a.item), then = then(a, GIVE))  // 이미 놀고 있다: 걸어가서 먹는다
                return scene(look(a.item))
            }
            OVERHEAD -> if (FOOD in p) {
                val first = secs("올려다봄")
                return scene(step("올려다봄"), step("조름", Tune.TEASE - first), step("토라짐"), at = 2, result = "토라짐")
            }
            HIGH -> if (FOOD in p) {
                if (FLOAT in worn) {           // 날아올라 가져온다
                    return scene(step("뜸", 3.0, TO).copy(target = a.item, pace = 0.6),
                        step("뜸", 2.0, LIFT).copy(target = a.item, pace = 0.6),
                        step("뜸", 3.0, GLIDE).copy(pace = 0.6, layer = "손"),
                        things = listOf(ThingOp(FETCH, a.item)), at = 2, result = "가져옴")
                }
                return scene(walk(a.item), step("올려다봄").copy(loop = true, target = a.item))
            }
            THROWN -> {
                if (FOOD in p) return scene(walk(a.item, "뛰기", pace = 1.3), then = then(a, GIVE))
                return scene(look(a.item))
            }
            DROP, FLING -> {
                if (FLOAT in held) return scene(step("쥐고 놂", 4.0, GLIDE).copy(item = s.held), result = "내려옴")
                if (FLOAT in worn) {
                    return scene(step("뜸", null, DRIFT).copy(pace = 0.6), step("내려앉음", null, GLIDE), result = "떠다님")
                }
                return scene(step(if (a.kind == DROP) "허우적" else "날아감"), native = true)
            }
            PRESS -> if (a.item.isEmpty()) {
                if (s.spot == INSIDE) return scene(step("나옴"))
                val n = play.eaten(s.outfit, s.stage)
                val all = play.bites(s.outfit).size
                if (n < all) {                 // 누를 때마다 한 입. 다 파먹으면 얼굴이 나온 채로 남는다
                    val bite = step(BITE).copy(stage = s.stage, text = "냠")
                    if (n + 1 == all) {
                        return scene(bite.copy(last = "♥"), step("다음 서기", 1.6).copy(stage = EATEN),
                            changes = Changes(stage = EATEN), result = BITE)
                    }
                    return scene(bite, changes = Changes(stage = "${n + 1}"), result = BITE)
                }
                return scene(step("놀람"), native = true)
            }
            SHAKE -> {
                if (a.item.isEmpty()) {
                    val wet = s.wet > 0
                    return scene(step("끌림").copy(fx = if (wet) "물 튐" else ""),
                        changes = if (wet) Changes(wet = 0.0) else Changes(), native = !wet, result = if (wet) "마름" else "")
                }
                val to = rainOf(play, a.item)
                if (RIDE in p && to.isNotEmpty()) {
                    return scene(look(a.item), things = listOf(ThingOp(SWAP, a.item, to)),
                        then = Act(RAIN, to, at = a.at, chain = true), result = "바뀜")
                }
                return null
            }
            MIX -> return mix(s, a, play, dice)
            RAIN -> return rain(s, play, held, worn)
            DRY -> return scene(if (s.spot == INSIDE) step("나옴") else step("쳐다봄"), changes = Changes(rain = false))
            STRIP -> if (s.outfit.isNotEmpty()) {
                val own = if (play.pictured("벗음", s.outfit)) s.outfit else ""   // 그 차림만의 벗는 그림
                return scene(step("벗음").copy(outfit = own), changes = Changes(outfit = "", stage = ""),
                    things = listOf(ThingOp(TO_CLOSET, play.outfits.getValue(s.outfit).item)), result = "벗음")
            }
        }
        return null
    }

    private fun then(a: Act, kind: String) = Act(kind, a.item, FLOOR, a.at, chain = true)

    private fun give(s: State, a: Act, play: Play, p: Set<String>, dice: Dice): Scene? {
        val item = a.item
        val gone = listOf(ThingOp(GONE, item))
        if (FOOD in p && (s.outfit.isEmpty() || play.pictured("먹음", s.outfit, item))) {
            if (s.full >= Tune.FULL_MAX) return refuse(item)
            val first = manners(s, a)
            val own = play.pictured("먹음", s.outfit, item)      // 제 그림에는 물건이 이미 그려져 있다
            val eat = step("먹음").copy(item = item, text = "냠", last = "♥", layer = if (own) "숨김" else "손")
            return Scene(first + eat, Changes(full = s.full + 1), gone, at = first.size, result = "먹음")
        }
        val new = if (WEAR in p) play.outfitOf(item) else ""
        if (new.isNotEmpty() && new != s.outfit) {
            val ops = if (s.outfit.isNotEmpty()) gone + ThingOp(TO_CLOSET, play.outfits.getValue(s.outfit).item) else gone
            return scene(step("입음").copy(outfit = new), changes = Changes(outfit = new, stage = ""), things = ops, result = "입음")
        }
        if (RIDE in p) {
            return scene(step("탐", null, LIFT).copy(tap = true, pace = 0.6, item = item,
                layer = if (play.drawn("탐", s.outfit, item)) "숨김" else "뒤"),
                step("내림").copy(item = item, layer = "숨김"),    // 내려앉을 때 구름은 안 보인다
                things = listOf(ThingOp(GONE, item)), at = 1, result = "탐")
        }
        if (HIDE in p) {
            val walk = if (a.kind == MOUNT) emptyList() else listOf(walk(item))
            return Scene(walk + hidden(item, dice) + step("나옴").copy(item = item), at = walk.size, result = "숨음")
        }
        if (SIT in p) {
            return scene(step("앉음").copy(tap = true, item = item, target = item,
                layer = if (play.drawn("앉음", s.outfit, item)) "숨김" else "뒤"), result = "앉음")
        }
        if (HEAVY in p) {
            return scene(step("버둥").copy(tap = true, item = item, layer = "숨김"), step("숨 고름").copy(item = item, layer = "숨김"),
                things = listOf(ThingOp(BACK, item)), at = 1, result = "버둥")
        }
        if (HOLD in p && (s.outfit.isEmpty() || play.pictured("쥐고 놂", s.outfit, item))) {
            val own = play.pictured("쥐고 놂", s.outfit, item)
            val cover = s.rain && COVER in p
            return scene(step(if (cover) "가림" else "쥐고 놂").copy(item = item, layer = if (own) "숨김" else "손", loop = cover, tap = !cover),
                changes = Changes(held = item), things = listOf(ThingOp(TAKE, item)), result = "쥠")
        }
        if (THINK in p) {
            return scene(step("생각").copy(item = item), step("깨달음").copy(item = item), things = gone, result = "생각")
        }
        if (WETS in p) return rain(s, play, play.props(s.held), play.worn(s.outfit))   // 비구름을 머리 위에 놓았다: 비를 맞는다
        return null
    }

    private fun refuse(item: String) = scene(step("거절"), things = listOf(ThingOp(BACK, item)), result = "거절")

    /** 먹기 앞에 붙는 걸음: 약 올렸으면 잠깐 토라지고, 같은 것이 세 번째면 갸웃한다. */
    private fun manners(s: State, a: Act): List<Step> = when {
        sulking(s, a.at) -> listOf(step("거절", 0.8))
        sameFood(s, a.item, a.at) >= 2 -> listOf(step("갸웃"))
        else -> emptyList()
    }

    private fun hidden(item: String, dice: Dice) =
        Step("숨음", BigDecimal(dice.uniform(8.0, 14.0)).setScale(1, RoundingMode.HALF_EVEN).toDouble(), VANISH,
            tap = true, target = item, layer = "앞")

    private fun mix(s: State, a: Act, play: Play, dice: Dice): Scene? {
        for ((x, y) in listOf(a.item to a.other, a.other to a.item)) {   // 어느 쪽을 어느 쪽에 놓아도 같다
            val px = play.props(x)
            val py = play.props(y)
            if (WETS in px && GROW in py) {
                return scene(look(y), things = listOf(ThingOp(SWAP, y, play.items.getValue(y).wetTo, "반짝")), result = "자람")
            }
            if (FOOD in px && HIDE in py) {
                if (s.full >= Tune.FULL_MAX) return refuse(x)
                val nap = hidden(y, dice).copy(sec = 3.4, text = "냠")
                return scene(walk(y), nap, step("나옴").copy(item = y, last = "♥"), changes = Changes(full = s.full + 1),
                    things = listOf(ThingOp(GONE, x)), at = 1, result = "먹음")
            }
        }
        return null
    }

    private fun rain(s: State, play: Play, held: Set<String>, worn: Set<String>): Scene {
        val on = Changes(rain = true)
        val under = Step("숨음", 4.0, VANISH, tap = true, loop = true, layer = "앞")
        if (s.spot == INSIDE) return scene(under, step("나옴"), changes = on)     // 이미 숨어 있다
        if (COVER in held) return scene(step("가림").copy(item = s.held, loop = true), changes = on)
        if (COVER in worn) return scene(step("가림").copy(loop = true), changes = on)
        if (LOVES_WET in worn) return scene(step("비 반김").copy(loop = true), changes = on)
        val bush = s.yard.firstOrNull { HIDE in play.props(it) } ?: ""
        if (bush.isNotEmpty()) {
            return scene(step("허겁지겁", null, TO).copy(target = bush, fx = "물방울"), under.copy(target = bush),
                step("나옴").copy(item = bush), changes = on)
        }
        return scene(step("허겁지겁", null, PACE).copy(fx = "물방울", loop = true), changes = on.copy(wet = Tune.WET))
    }

    /** 흔들면 되는 비구름. 안 적혔으면 젖게 하는 물건 가운데 첫째. */
    private fun rainOf(play: Play, item: String): String {
        play.items[item]?.shakeTo?.let { if (it.isNotEmpty()) return it }
        return play.items.values.firstOrNull { WETS in it.props && it.name != item }?.name ?: ""
    }

    /** 받침 반응: 처음이면 쳐다봄, 5분 안에 또 하면 갸웃, 세 번째부터 거절. */
    private fun shy(s: State, a: Act): Scene {
        val n = s.memory.count { it.result == "받침" && it.kind == a.kind && it.item == a.item && a.at - it.at <= Tune.FORGET }
        val role = SHY[min(n, 2)]
        val back = if (a.item.isNotEmpty() && (a.kind == GIVE || a.kind == MIX)) listOf(ThingOp(BACK, a.item)) else emptyList()
        return scene(if (role == "쳐다봄") look(a.item) else step(role), things = back, result = "받침")
    }

    /** 약 올려 토라지게 한 지 2분 안이고 그 뒤로 아직 안 줬나. */
    private fun sulking(s: State, now: Double): Boolean {
        val last = s.memory.lastOrNull { it.result == "토라짐" || it.result == "먹음" } ?: return false
        return last.result == "토라짐" && now - last.at <= Tune.GRUDGE
    }

    /** 이 먹을 것을 잇달아 몇 번 먹었나 (다른 것을 먹으면 0 부터). */
    private fun sameFood(s: State, item: String, now: Double): Int =
        s.memory.asReversed().filter { it.result == "먹음" && now - it.at <= Tune.FORGET }.takeWhile { it.item == item }.size

    /**
     * 팩이 따로 적은 조합 가운데 맞는 첫 줄. ★ 차림 조건이 없는 줄은 맨몸일 때만 쓴다
     * (그 줄의 그림은 맨몸 그림이라 차림을 입은 채로는 못 튼다).
     */
    private fun combo(s: State, a: Act, play: Play, rest: Boolean): Scene? {
        for (c in play.combos) {
            if (c.rest != rest || c.kind != a.kind) continue
            if (c.items.isNotEmpty() && a.item !in c.items || c.prop.isNotEmpty() && c.prop !in play.props(a.item)) continue
            if (a.kind == DUE && c.sec != a.sec) continue
            if (!holds(s, c.cond)) continue
            val ops = if (a.item.isNotEmpty() && c.op != SAME) listOf(ThingOp(c.op, a.item, c.to)) else emptyList()
            var before = emptyList<Step>()
            if (c.full > 0 && (a.kind == GIVE || a.kind == MOUNT) && "배부름" !in c.cond) {
                if (s.full >= Tune.FULL_MAX) return refuse(a.item)
                before = manners(s, a)
            }
            val changes = Changes(full = if (c.full != 0) max(0, min(Tune.FULL_MAX, s.full + c.full)) else null,
                wet = c.wet, held = c.held, stage = c.stage)
            val steps = c.steps.map { it.copy(item = it.item.ifEmpty { a.item }, target = it.target.ifEmpty { a.item }) }
            return Scene(before + steps, changes, ops, at = before.size,
                result = if (rest) "받침" else if (c.full > 0) "먹음" else "조합")
        }
        return null
    }

    private fun holds(s: State, cond: Map<String, Any>): Boolean {
        if ((cond["차림"] == null || cond["차림"] == "") && s.outfit.isNotEmpty()) return false
        for ((key, want) in cond) {
            if (key == "마당") {
                if (want !in s.yard) return false
                continue
            }
            val now: Any = when (key) {
                "차림" -> s.outfit
                "단계" -> s.stage
                "배부름" -> s.full
                "젖음" -> s.wet > 0
                "쥔 것" -> s.held
                "자리" -> s.spot
                "기분" -> s.mood
                "비" -> s.rain
                else -> return false
            }
            if (want == true && now is String) {       // 「차림: true」 = 아무 차림
                if (now.isEmpty()) return false
            } else if (now != want) {
                return false
            }
        }
        return true
    }

    /** 모든 장면에 똑같이 붙는 것: 차림·젖음 덧그림·깸·나옴·걸어가기·쥔 것 내려놓기·이어지는 비. */
    private fun finish(s: State, a: Act, scene: Scene): Scene {
        var changes = scene.changes
        var steps = scene.steps
        val things = scene.things.toMutableList()
        var at = scene.at
        var then = scene.then
        val kind = a.kind
        if (!scene.native) {
            val before = ArrayList<Step>()
            if ((s.mood == "잠" || s.mood == "오류") && !a.chain && (kind == GIVE || kind == MOUNT)) before += step("깸")
            val away = (kind == GIVE || kind == MOUNT || kind == PUT || kind == MIX) && scene.result != "받침"
            if (s.spot == INSIDE && away && steps.all { it.path != VANISH } && (kind != PUT || steps[0].path == TO)) {
                before += step("나옴")         // 숨어 있는데 간식이 놓이면 나와서 먹는다
            }
            if (kind == GIVE && a.far && steps[0].path != TO && steps[0].path != PACE && scene.result != "받침") before += walk(a.item)
            steps = before + steps
            at += before.size
            val took = changes.held
            val accept = (kind == GIVE || kind == MOUNT) && (scene.result in TAKEN ||
                scene.result == "조합" && things.all { it.op != BACK })
            if (s.held.isNotEmpty() && s.held != a.item && (accept || took != null) && took != s.held) {
                things += ThingOp(LAY, s.held)   // 다른 것을 받으면 쥔 것은 발치에
                if (changes.held == null) changes = changes.copy(held = "")
            }
            if (s.rain && then == null && kind != RAIN && kind != DRY && changes.rain != true && !steps.last().loop) {
                then = Act(RAIN, at = a.at, chain = true)   // 아직 비가 온다
            }
        }
        val wet = s.wet > 0 && changes.wet != 0.0
        val out = steps.mapIndexed { i, st ->
            val outfit = st.outfit.ifEmpty { changes.outfit?.takeIf { i >= at } ?: s.outfit }
            st.copy(outfit = outfit, stage = st.stage.ifEmpty { if (outfit == s.outfit) s.stage else "" },
                fx = st.fx.ifEmpty { if (wet && st.path != VANISH && !scene.native) "물방울" else "" })
        }
        return scene.copy(steps = out, changes = changes, things = things, at = at, then = then)
    }

    private val TAKEN = setOf("먹음", "입음", "탐", "숨음", "앉음", "버둥", "쥠", "생각")

    // ---------------------------------------------------------------- 상태가 바뀌는 때

    /** 장면이 바꾸는 상태를 옮기고 기억에 남긴다. `Scene.at` 걸음이 시작될 때 한 번 부른다. */
    fun settle(state: State, act: Act, scene: Scene): State {
        val c = scene.changes
        var new = state.copy(outfit = c.outfit ?: state.outfit, stage = c.stage ?: state.stage, wet = c.wet ?: state.wet,
            full = c.full ?: state.full, held = c.held ?: state.held, rain = c.rain ?: state.rain)
        if ((c.full ?: 0) > state.full) new = new.copy(digest = 0.0)
        if (scene.result.isNotEmpty()) {
            var item = act.item
            if (act.kind == MIX && scene.result == "먹음") {     // 숨을 곳에 넣어 준 먹을 것
                item = scene.things.firstOrNull { it.op == GONE }?.item ?: item
            }
            val keep = state.memory.filter { act.at - it.at <= Tune.FORGET }
            new = new.copy(memory = (keep + Memo(act.kind, item, act.at, scene.result)).takeLast(Tune.MEMORY))
        }
        return new
    }

    /** 때가 `dt` 초 지난 뒤의 상태: 마르고 배가 꺼진다. */
    fun fade(state: State, dt: Double): State {
        if (dt <= 0 || state.wet == 0.0 && state.full == 0) return state
        var full = state.full
        var digest = state.digest + dt
        while (full > 0 && digest >= Tune.FULL_STEP) {
            full--
            digest -= Tune.FULL_STEP
        }
        return state.copy(wet = max(0.0, state.wet - dt), full = full, digest = if (full > 0) digest else 0.0)
    }

    /** 캐릭터를 잡아 끌기 시작했다: 쥔 것을 내려놓는다. 뜨는 것은 쥔 채로 끌려 간다(놓으면 천천히 내려오게). */
    fun grab(state: State, play: Play): Pair<State, List<ThingOp>> {
        if (state.held.isEmpty() || FLOAT in play.props(state.held)) return state to emptyList()
        return state.copy(held = "") to listOf(ThingOp(LAY, state.held))
    }

    /** 차림을 입은 지 `before` 초였다가 `now` 초가 된 사이에 때가 된 일. 없으면 null. */
    fun due(state: State, play: Play, before: Double, now: Double, at: Double = 0.0): Act? {
        if (state.outfit.isEmpty()) return null
        val sec = play.combos.filter { c ->
            c.kind == DUE && c.sec > 0 && holds(state, c.cond) &&
                if (c.every) floor(before / c.sec) < floor(now / c.sec) else before < c.sec && c.sec <= now
        }.maxOfOrNull { it.sec } ?: return null
        return Act(DUE, at = at, sec = sec)
    }

    // ---------------------------------------------------------------- 물건이 저절로 생기는 때

    /** 다음에 생길 때를 정한다. 처음(`mem` 없음), 물건이 사라졌을 때, 줬을 때(`gave`) 부른다. */
    fun nextSpawn(mem: Spawn?, now: Double, dice: Dice, gave: Boolean = false): Spawn {
        if (mem == null) return Spawn(at = now + Tune.SPAWN_FIRST)
        if (gave && mem.bonus < Tune.SPAWN_BONUS) {
            return mem.copy(at = now + dice.uniform(Tune.SPAWN_AFTER_PLAY.first, Tune.SPAWN_AFTER_PLAY.second), bonus = mem.bonus + 1)
        }
        return mem.copy(at = now + dice.uniform(Tune.SPAWN_EVERY.first, Tune.SPAWN_EVERY.second), bonus = 0)
    }

    /** 지금 하나 생겨도 되나. `busy` 는 장면이나 원래 상호작용 중. */
    fun maySpawn(mem: Spawn, now: Double, state: State, fullscreen: Boolean = false, away: Boolean = false,
                 busy: Boolean = false, dino: Boolean = false): Boolean =
        now >= mem.at && !(fullscreen || away || busy || dino || state.yard.isNotEmpty() ||
            state.mood == "오류" || state.spot != IN_BAR)

    /** 생길 물건 이름. 먹을 것 6 : 그 밖 4, 같은 것은 잇달아 안 나온다. 낼 것이 없으면 빈 글자. */
    fun pickSpawn(play: Play, state: State, mem: Spawn, dice: Dice): String {
        val fav = play.favorites(state.outfit).filter { it != mem.last }
        if (fav.isNotEmpty() && dice.chance() < 0.5) return fav[dice.pick(fav.size)]
        val auto = play.items.values.filter { it.auto }
        val pool = auto.filter { it.name != mem.last }.ifEmpty { auto }
        if (pool.isEmpty()) return ""
        val (food, rest) = pool.partition { FOOD in it.props }
        val from = if (dice.chance() < Tune.SPAWN_MIX) food.ifEmpty { rest } else rest.ifEmpty { food }
        return from[dice.pick(from.size)].name
    }

    /** 물건을 차례로 다 만나는 줄: 먹을 것과 그 밖을 번갈아. `wear` 가 거짓이면 입는 것은 뺀다. */
    fun inTurn(play: Play, wear: Boolean = true): List<String> {
        val (food, rest) = play.items.values.filter { wear || WEAR !in it.props }.partition { FOOD in it.props }
        val n = min(food.size, rest.size)
        return (food.zip(rest).flatMap { listOf(it.first, it.second) } + food.drop(n) + rest.drop(n)).map { it.name }
    }
}
