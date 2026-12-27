package com.kyijgnes.cooldown.play

import com.kyijgnes.cooldown.play.PlayWords.BITE
import com.kyijgnes.cooldown.play.PlayWords.EATEN
import com.kyijgnes.cooldown.wallpaper.Buddy
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import kotlin.math.min

/** 한 장짜리 그림 (물건·옷장). */
class Still(val file: File, val w: Int, val h: Int)

class Item(
    val name: String,
    val image: Still,
    val height: Int,                             // PC 바에서의 키 (px). 폰 칸으로는 `Yard.PX` 를 곱한다
    val props: Set<String>,
    val roles: Map<String, List<Buddy.Clip>>,
    val wetTo: String,                           // 젖으면 되는 물건
    val shakeTo: String,                         // 흔들면 되는 물건
    val auto: Boolean,                           // 저절로 생기나
)

/** 한 번 파먹는 것: 누르면 트는 그림들, 그다음 서 있는 그림들. */
class Bite(val tap: List<Buddy.Clip>, val then: List<Buddy.Clip>)

class Outfit(
    val name: String,
    val item: String,                            // 옷장에 걸릴 물건
    val props: Set<String>,                      // 물건의 성질까지 합친 것
    val roles: Map<String, List<Buddy.Clip>>,
    val bites: List<Bite>,
    val ownEat: Boolean,                         // 「먹기」 가 이 차림의 제 그림인가
    val motions: Map<String, List<Buddy.Clip>>,  // 이 차림의 원래 동작 표 (PC 가 빠짐없이 채워 보낸다)
    val stages: Map<String, Map<String, List<Buddy.Clip>>>,   // 파먹던 모습의 원래 동작 표
)

class Combo(
    val kind: String,
    val items: List<String>,                     // 비면 아무 물건
    val prop: String,
    val cond: Map<String, Any>,                  // 상태 조건
    val rest: Boolean,                           // 「그 밖」: 맞는 기본 규칙이 없을 때만
    val sec: Double,
    val every: Boolean,
    val steps: List<Step>,
    val full: Int,
    val wet: Double?,
    val held: String?,
    val stage: String?,
    val op: String,
    val to: String,
)

/** 옷장. 자리 숫자는 열린 옷장 그림의 px 다. */
class Wardrobe(
    val shut: Still, val open: Still,
    val height: Int, val openHeight: Int,        // PC px
    val spots: Map<String, FloatArray>,          // 물건 이름 → [가운데 x, 바닥 y, 높이]
    val drawer: Drawer?,
)

class Drawer(val image: Still, val press: FloatArray, val cells: List<FloatArray>)   // 누르는 곳은 [x, y, w, h]

/** 비 그림. 밝은 바탕용과 어두운 바탕용이 따로 있다. */
class RainArt(val lines: List<Tile>, val drops: Tile?, val pools: List<Pool>) {
    class Tile(val light: Buddy.Clip, val dark: Buddy.Clip, val height: Int)
    class Pool(val reel: Buddy.Clip, val height: Int)
}

/**
 * 캐릭터 하나의 놀이 자료. PC `cooldown_play.Play` 를 옮긴 것이고, 그림 고르기는 PC 가 표로 구워 보낸 것을 찾기만 한다.
 *
 * ★ 차림을 입었으면 그 차림의 표만 본다. 표에 빈 동작이 있어도 그 표 안에서 빌리므로 맨몸 그림이 나올 길이 없다.
 */
class Play(
    val body: Map<String, List<Buddy.Clip>>,     // 맨몸의 원래 동작 표
    val items: Map<String, Item>,                // 적힌 차례대로 (「첫째」 를 고르는 규칙이 있다)
    val roles: Map<String, List<Buddy.Clip>>,
    val outfits: Map<String, Outfit>,
    val combos: List<Combo>,                     // 고르는 차례대로
    val wardrobe: Wardrobe?,
    val rain: RainArt?,
    val tryout: Boolean,                         // 왼쪽 끝에 놓을 때마다 물건이 차례로 나온다
) {
    private val turn = HashMap<String, Int>()

    fun props(name: String): Set<String> = items[name]?.props ?: emptySet()

    fun worn(outfit: String): Set<String> = outfits[outfit]?.props ?: emptySet()

    /** 그 구실에 팩이 적은 그림들. 차림을 입었으면 차림 것만 본다(맨몸 그림이 새지 않게). */
    private fun own(role: String, outfit: String, item: String): List<Buddy.Clip> {
        outfits[outfit]?.let { return it.roles[role] ?: emptyList() }
        val it = items[item]
        for (r in if (role == "가림") listOf(role, "쥐고 놂") else listOf(role)) {   // 쥔 채 비를 가리면 쥔 그림
            it?.roles?.get(r)?.let { got -> if (got.isNotEmpty()) return got }
        }
        return roles[role] ?: emptyList()
    }

    /** 그 구실의 제 그림이 있나 (원래 동작으로 대신하지 않고). */
    fun pictured(role: String, outfit: String = "", item: String = ""): Boolean =
        own(role, outfit, item).isNotEmpty() ||
            (role == "먹음" || role == "제 몸 먹음") && outfits[outfit]?.ownEat == true

    /** 그 구실 그림에 물건까지 그려져 있나: 그 물건에 적힌 그림일 때만 (두루 쓰는 그림에는 물건이 없다). */
    fun drawn(role: String, outfit: String, item: String): Boolean =
        outfit !in outfits && !items[item]?.roles?.get(role).isNullOrEmpty()

    /**
     * 구실 → 틀 그림. 그림이 여럿이면 번갈아 준다. 늘 답이 있다.
     * `peek` 면 차례를 안 넘기고 다음에 나올 것을 알려 준다(미리 펼칠 때).
     */
    fun clip(role: String, outfit: String = "", item: String = "", stage: String = "", peek: Boolean = false): Buddy.Clip? {
        var got = own(role, outfit, item)
        val rows = if (role == BITE) bites(outfit) else emptyList()
        if (rows.isNotEmpty()) got = rows[min(eaten(outfit, stage), rows.size - 1)].tap
        if (got.isNotEmpty()) return inTurn("$role|$outfit|$item|${if (role == BITE) stage else ""}", got, peek)
        return motion(if (role in Buddy.MOTIONS) role else PlayWords.ROLE_MOTION[role] ?: "서기", outfit, stage, peek)
    }

    /** 원래 동작 하나의 그림. 상호작용은 늘 같은 것, 평소 동작은 번갈아. */
    fun motion(name: String, outfit: String = "", stage: String = "", peek: Boolean = false): Buddy.Clip? {
        if (stage == EATEN && outfit in outfits) own("다음 $name", outfit, "").firstOrNull()?.let { return it }
        val got = Buddy.find(layer(outfit, stage), name)
        if (got.isEmpty()) return null
        return if (name in Buddy.STEADY) got[0] else inTurn("|$name|$outfit|$stage", got, peek)
    }

    private fun inTurn(key: String, got: List<Buddy.Clip>, peek: Boolean): Buddy.Clip {
        val n = turn[key] ?: 0
        if (!peek) turn[key] = n + 1
        return got[n % got.size]
    }

    /** 지금 차림(과 단계)의 원래 동작 표. */
    fun layer(outfit: String, stage: String = ""): Map<String, List<Buddy.Clip>> {
        val o = outfits[outfit] ?: return body
        return o.stages[stage] ?: o.motions
    }

    /** 제 몸을 먹는 차림을 누를 때마다 파먹는 차례. */
    fun bites(outfit: String): List<Bite> = outfits[outfit]?.bites ?: emptyList()

    /** 몇 번 파먹었나. 다 파먹었으면 차례 수. */
    fun eaten(outfit: String, stage: String): Int {
        val n = bites(outfit).size
        if (stage == EATEN) return n
        return (1 until n).firstOrNull { "$it" == stage } ?: 0
    }

    /** 차림(과 단계)에 맞는 서기 쉼 그림. 늘 같은 것이다. */
    fun rest(outfit: String = "", stage: String = ""): Buddy.Clip? {
        if (stage == EATEN && outfit in outfits) own("다음 서기", outfit, "").firstOrNull()?.let { return it }
        return Buddy.find(layer(outfit, stage), "서기").firstOrNull()
    }

    /** 장면이 없을 때 서 있는 그림: 쥔 것이 있으면 쥔 그림, 아니면 서기. */
    fun stand(state: State): Buddy.Clip? {
        if (state.held.isNotEmpty() && pictured("쥐고 놂", state.outfit, state.held)) {
            return clip("쥐고 놂", state.outfit, state.held)
        }
        if (state.outfit.isEmpty() && own("서기", "", "").isNotEmpty()) return clip("서기")
        return rest(state.outfit, state.stage)
    }

    fun stepClip(step: Step, peek: Boolean = false): Buddy.Clip? = clip(step.role, step.outfit, step.item, step.stage, peek)

    /** 차림 그림 가운데 가장 큰 「크기」. */
    val tallest: Float by lazy {
        outfits.values.asSequence().flatMap { o ->
            o.roles.values.asSequence().flatten() + o.motions.values.asSequence().flatten() +
                o.bites.asSequence().flatMap { it.tap + it.then }
        }.fold(1f) { a, c -> maxOf(a, c.size) }
    }

    /** 그 물건을 주면 입는 차림 이름. */
    fun outfitOf(item: String): String = outfits.values.firstOrNull { it.item == item }?.name ?: ""

    /** 그 차림이 따로 받는 물건들 (저절로 생길 때 절반은 여기서 고른다). */
    fun favorites(outfit: String): List<String> =
        if (outfit.isEmpty()) emptyList()
        else combos.filter { it.cond["차림"] == outfit }.flatMap { it.items }.distinct()
}

/**
 * 폰팩의 「놀이」 칸 읽기. 모양은 `pc/cooldown_pack_export.py` 머리말이 정본이다.
 *
 * 자료는 PC 가 이미 걸러 보낸다. 여기서는 남이 만든 파일에 대비해 꼴·크기·그림만 다시 본다.
 * - 꼴이 다르거나 그림이 없으면 놀이 전체를 안 쓴다(null). 캐릭터는 놀이만 없이 산다.
 * - 모르는 낱말(더 새 PC 가 보낸 것)은 그 성질·그 조합 줄만 버린다. 모르는 조건을 빼고 맞추면 엉뚱한 때에도 맞는다.
 */
object PlayData {
    const val KEY = "놀이"
    private const val FORMAT = 1
    private const val MAX_ROWS = 2000

    private class Broken(why: String) : Exception(why)

    /**
     * 캐릭터 칸(`동작` 과 `놀이` 가 든 JSON) → 놀이 자료. 놀이가 없거나 깨졌으면 null.
     * `see` 를 주면 그림 칸마다 물어보고 거짓이면 깨진 것으로 본다(가져올 때).
     */
    fun read(json: JSONObject, dir: File, see: ((JSONObject) -> Boolean)? = null): Play? = try {
        json.optJSONObject(KEY)?.takeIf { it.optInt("형식") == FORMAT }
            ?.let { Reader(dir, see).play(it, Buddy.Character.table(json.getJSONObject("동작"), dir)) }
    } catch (e: Exception) {
        null
    }

    private class Reader(val dir: File, val see: ((JSONObject) -> Boolean)?) {

        fun play(o: JSONObject, body: Map<String, List<Buddy.Clip>>): Play {
            val raw = map(o, "물건") { name, v -> item(name, v) }
            if (raw.isEmpty() || body.isEmpty()) throw Broken("물건 없음")
            // 없는 물건으로 바뀌는 줄은 안 바뀌는 물건으로 (PC `_Reader.items` 와 같게)
            val items = raw.mapValues { (name, it) ->
                val wet = it.wetTo.takeIf { to -> to in raw && to != name } ?: ""
                val shake = it.shakeTo.takeIf { to -> to in raw && to != name } ?: ""
                Item(name, it.image, it.height, if (wet.isEmpty()) it.props - PlayWords.GROW else it.props, it.roles,
                    wet, shake, it.auto)
            }
            val outfits = map(o, "차림") { name, v -> outfit(name, v) }.filterValues { it.item in items }
            return Play(body, items, roles(o), outfits, list(o, "조합").mapNotNull { combo(obj(it), items) },
                objOrNull(o, "옷장")?.let { wardrobe(it) }, objOrNull(o, "비")?.let { rain(it) },
                o.optBoolean("왼쪽 끝 시험"))
        }

        // -------------------------------------------------------- 그림
        fun clip(v: Any?): Buddy.Clip {
            val e = obj(v)
            if (see?.invoke(e) == false) throw Broken("그림")
            return Buddy.Clip.read(e, dir)
        }

        fun still(v: Any?): Still {
            val e = obj(v)
            if (see?.invoke(e) == false) throw Broken("그림")
            return Still(Buddy.Clip.file(e, dir), e.getInt("폭"), e.getInt("높이"))
        }

        fun clips(v: Any?): List<Buddy.Clip> = arr(v).map { clip(it) }

        fun table(o: JSONObject, key: String): Map<String, List<Buddy.Clip>> =
            map(o, key) { _, v -> clips(v) }.filterValues { it.isNotEmpty() }

        fun roles(o: JSONObject) = table(o, "구실")

        // -------------------------------------------------------- 칸
        fun item(name: String, v: Any?): Item {
            val o = obj(v)
            return Item(name, still(o.opt("그림")), int(o, "키", 8, 120), props(o), roles(o), str(o, "젖으면"), str(o, "흔들면"),
                o.optBoolean("저절로"))
        }

        fun props(o: JSONObject): Set<String> =
            list(o, "성질").filterIsInstance<String>().filter { it in PlayWords.PROPS }.toSet()

        fun outfit(name: String, v: Any?): Outfit {
            val o = obj(v)
            val bites = list(o, "파먹기").map { row -> obj(row).let { Bite(clips(it.opt("누르면")), clips(it.opt("그다음"))) } }
            if (bites.any { it.tap.isEmpty() }) throw Broken("파먹기")
            val motions = table(o, "동작")
            if (motions.isEmpty()) throw Broken("차림 동작")
            val stages = map(o, "단계") { _, s -> table(obj(s), "동작") }.filterValues { it.isNotEmpty() }
            return Outfit(name, str(o, "물건"), props(o), roles(o), bites, o.optBoolean("제 먹기"), motions, stages)
        }

        fun combo(o: JSONObject, items: Map<String, Item>): Combo? {
            val kind = str(o, "한 일")
            val named = list(o, "물건").map { it as? String ?: throw Broken("조합 물건") }
            val prop = str(o, "성질")
            if (kind !in PlayWords.KINDS || named.any { it !in items } || prop.isNotEmpty() && prop !in PlayWords.PROPS) return null
            val cond = LinkedHashMap<String, Any>()
            val c = objOrNull(o, "상태") ?: JSONObject()
            for (key in c.keys()) {
                val want = c.get(key)
                val fits = when (key) {
                    "차림" -> want is String || want == true
                    "단계", "쥔 것", "자리", "기분", "마당" -> want is String
                    "배부름" -> want is Int
                    "젖음", "비" -> want is Boolean
                    else -> false
                }
                if (!fits) return null
                cond[key] = want
            }
            val steps = list(o, "걸음").map { step(obj(it), items) ?: return null }
            if (steps.isEmpty()) return null
            val ch = objOrNull(o, "바꿈") ?: JSONObject()
            val op = str(ch, "물건")
            val to = str(ch, "바뀔 물건")
            if (op !in PlayWords.COMBO_OPS || op == PlayWords.SWAP && to !in items) return null
            return Combo(kind, named, prop, cond, o.optBoolean("그 밖"), num(o, "초", 0.0, 86400.0), o.optBoolean("마다"), steps,
                int(ch, "배부름", -3, 3), if (ch.has("젖음")) num(ch, "젖음", 0.0, 600.0) else null,
                if (ch.has("쥔 것")) str(ch, "쥔 것") else null, if (ch.has("단계")) str(ch, "단계") else null, op, to)
        }

        fun step(o: JSONObject, items: Map<String, Item>): Step? {
            val path = str(o, "길")
            if (path !in PlayWords.PATHS) return null
            fun word(key: String, known: Collection<String>) = str(o, key).takeIf { it in known } ?: ""
            return Step(str(o, "구실"), num(o, "초", 0.2, 60.0), path, num(o, "빠르기", 0.5, 1.6), word("좌우", listOf(PlayWords.TO)),
                word("덧그림", PlayWords.FXS), word("물건 순서", PlayWords.LAYERS), o.optBoolean("누르면 다음"),
                o.optBoolean("되풀이"), str(o, "글자").take(4), str(o, "끝 글자").take(4), word("가는 곳", items.keys),
                hide = word("숨김", items.keys))
        }

        fun wardrobe(o: JSONObject): Wardrobe {
            val drawer = objOrNull(o, "서랍")?.let { d ->
                Drawer(still(d.opt("그림")), box(d.opt("누르는 곳"), 4), list(d, "칸").take(12).map { box(it, 3) })
            }
            return Wardrobe(still(o.opt("닫힘")), still(o.opt("열림")), int(o, "키", 8, 120), int(o, "열림 키", 60, 300),
                map(o, "자리") { _, v -> box(v, 3) }, drawer?.takeIf { it.cells.isNotEmpty() })
        }

        fun rain(o: JSONObject): RainArt? {
            fun tile(v: Any?) = obj(v).let { RainArt.Tile(clip(it.opt("밝은 바")), clip(it.opt("어두운 바")), int(it, "키", 4, 300)) }
            val lines = list(o, "빗줄기").map { tile(it) }
            val pools = list(o, "웅덩이").map { v -> obj(v).let { RainArt.Pool(clip(it.opt("그림")), int(it, "키", 8, 120)) } }
            return if (lines.isEmpty()) null else RainArt(lines, objOrNull(o, "물방울")?.let { tile(it) }, pools)
        }

        // -------------------------------------------------------- 꼴
        fun obj(v: Any?): JSONObject = v as? JSONObject ?: throw Broken("칸 꼴")

        fun objOrNull(o: JSONObject, key: String): JSONObject? = if (o.isNull(key)) null else obj(o.get(key))

        fun arr(v: Any?): List<Any> {
            val a = v as? JSONArray ?: throw Broken("줄 꼴")
            if (a.length() > MAX_ROWS) throw Broken("너무 많음")
            return (0 until a.length()).map { a.get(it) }
        }

        fun list(o: JSONObject, key: String): List<Any> = if (o.isNull(key)) emptyList() else arr(o.get(key))

        fun <T> map(o: JSONObject, key: String, read: (String, Any?) -> T): Map<String, T> {
            val got = LinkedHashMap<String, T>()
            val from = objOrNull(o, key) ?: return got
            for (k in from.keys()) if (k.isNotEmpty()) got[k] = read(k, from.get(k))
            return got
        }

        fun str(o: JSONObject, key: String): String = if (!o.has(key)) "" else o.get(key) as? String ?: throw Broken(key)

        fun num(o: JSONObject, key: String, low: Double, high: Double): Double {
            val v = (o.opt(key) as? Number)?.toDouble() ?: throw Broken(key)
            if (v.isNaN()) throw Broken(key)
            return v.coerceIn(low, high)
        }

        fun int(o: JSONObject, key: String, low: Int, high: Int): Int = num(o, key, low.toDouble(), high.toDouble()).toInt()

        fun box(v: Any?, n: Int): FloatArray {
            val a = arr(v).map { (it as? Number)?.toFloat() ?: throw Broken("자리") }
            if (a.size != n || a.any { it !in 0f..4096f } || a.last() <= 0f) throw Broken("자리")
            return a.toFloatArray()
        }
    }
}
