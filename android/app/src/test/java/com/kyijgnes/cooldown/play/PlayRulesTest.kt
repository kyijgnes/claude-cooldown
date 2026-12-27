package com.kyijgnes.cooldown.play

import com.kyijgnes.cooldown.wallpaper.Buddy
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File
import java.security.MessageDigest

/**
 * 폰의 놀이 규칙이 PC 와 같은 답을 내는지 본다. 사례는 PC 가 만든 `play_cases.json`(`pc/tests/play_cases.py`)이고
 * 글자로 적는 법도 그 파일 머리말을 따른다. ★ 깨지면 이 파일이 아니라 `PlayRules.kt`·`PlayWords.kt` 를 고친다.
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class PlayRulesTest {

    /** 주사위 하나를 정해 둔 것. */
    private class Fixed(val u: Double) : Dice {
        override fun uniform(a: Double, b: Double) = a + (b - a) * u
        override fun chance() = u
        override fun pick(n: Int) = (u * n).toInt()
    }

    companion object {
        val cases: JSONObject by lazy {
            JSONObject(PlayRulesTest::class.java.getResource("/play_cases.json")!!.readText())
        }

        /** 사례 파일의 놀이 자료를 폰팩의 캐릭터 칸 모양으로 (그림은 이름만 있다). */
        fun character(key: String): JSONObject = JSONObject().put("이름", "시험떡").put("보는 쪽", "오른쪽")
            .put("동작", cases.getJSONObject("$key 몸")).put("놀이", cases.getJSONObject(key))

        fun play(key: String): Play = PlayData.read(character(key), File("없는 폴더"))!!
    }

    // ---------------------------------------------------------------- 글자로 적기
    private fun n(v: Double, times: Int = 10) = (v * times + 0.5).toLong().toString()
    private fun b(v: Boolean) = if (v) "1" else "0"

    private fun text(s: Step) = listOf(s.role, n(s.sec), s.path, n(s.pace, 100), s.face, s.fx, s.layer, b(s.tap), b(s.loop),
        s.text, s.last, s.target, s.item, s.outfit, s.stage, s.hide).joinToString("|")

    private fun text(t: ThingOp) = listOf(t.op, t.item, t.to, t.fx).joinToString("|")

    private fun text(a: Act?) = if (a == null) "" else
        listOf(a.kind, a.item, a.spot, n(a.at), a.other, n(a.sec), b(a.far), b(a.chain)).joinToString("|")

    private fun text(sc: Scene): String {
        val c = sc.changes
        val changes = listOfNotNull(c.outfit?.let { "차림=$it" }, c.stage?.let { "단계=$it" }, c.wet?.let { "젖음=${n(it)}" },
            c.full?.let { "배부름=$it" }, c.held?.let { "쥔 것=$it" }, c.rain?.let { "비=${b(it)}" }).joinToString(",")
        return listOf("${sc.at}", b(sc.native), sc.result, text(sc.then), changes,
            sc.things.joinToString("+") { text(it) }, sc.steps.joinToString(">") { text(it) }).joinToString(";")
    }

    private fun text(s: State) = listOf(s.outfit, s.stage, n(s.wet), "${s.full}", s.held, s.spot, s.mood, b(s.rain), n(s.digest),
        s.yard.joinToString(","), s.memory.joinToString(",") { "${it.kind}:${it.item}:${n(it.at)}:${it.result}" }).joinToString("|")

    // ---------------------------------------------------------------- 사례 읽기
    private fun strings(a: JSONArray?) = if (a == null) emptyList() else (0 until a.length()).map { a.getString(it) }
    private fun rows(a: JSONArray) = (0 until a.length()).map { a.getJSONObject(it) }

    private fun state(o: JSONObject) = State(o.optString("차림"), o.optString("단계"), o.optDouble("젖음", 0.0), o.optInt("배부름"),
        o.optString("쥔 것"), o.optString("자리", "바 안"), o.optString("기분", "보통"),
        o.optJSONArray("기억")?.let { a ->
            (0 until a.length()).map { i -> a.getJSONArray(i).let { Memo(it.getString(0), it.getString(1), it.getDouble(2), it.getString(3)) } }
        } ?: emptyList(), strings(o.optJSONArray("마당")), o.optBoolean("비"), o.optDouble("소화", 0.0))

    private fun act(o: JSONObject) = Act(o.getString("한 일"), o.optString("물건"), o.optString("자리"), o.optDouble("시각", 0.0),
        o.optString("다른 것"), o.optDouble("초", 0.0), o.optBoolean("멂"), o.optBoolean("이어짐"))

    private fun spawn(v: Any?): Spawn? = (v as? JSONArray)?.let { Spawn(it.getDouble(0), it.getInt(1), it.getString(2)) }

    // ---------------------------------------------------------------- 대조
    @Test
    fun `낱말과 숫자가 PC 와 같다`() {
        val w = cases.getJSONObject("낱말")
        for ((key, mine) in mapOf("성질" to PlayWords.PROPS, "한 일" to PlayWords.KINDS, "길" to PlayWords.PATHS,
            "자리" to PlayWords.SPOTS, "기분" to PlayWords.MOODS, "덧그림" to PlayWords.FXS, "물건 순서" to PlayWords.LAYERS,
            "받침" to PlayWords.SHY)) assertEquals(key, strings(w.getJSONArray(key)), mine)
        assertEquals(strings(w.getJSONArray("늘 같은 동작")).toSet(), Buddy.STEADY)
        fun table(o: JSONObject) = o.keys().asSequence().associateWith { o.get(it) }
        assertEquals(table(w.getJSONObject("구실 대신")), PlayWords.ROLE_MOTION)
        assertEquals(table(w.getJSONObject("초")).mapValues { (it.value as Number).toDouble() }, PlayWords.SECS)
        val tune = table(w.getJSONObject("숫자")).mapValues { (_, v) ->
            if (v is JSONArray) v.getDouble(0) to v.getDouble(1) else (v as Number).toDouble()
        }
        assertEquals(tune, PlayWords.Tune.all.mapValues { (_, v) -> if (v is Number) v.toDouble() else v })
    }

    @Test
    fun `표 사례의 장면과 뒤 상태가 PC 와 같다`() {
        val p = play("놀이")
        val all = rows(cases.getJSONArray("표"))
        assertTrue(all.size > 100)
        for (c in all) {
            val s = state(c.getJSONObject("상태"))
            val a = act(c.getJSONObject("한 일"))
            val sc = PlayRules.decide(s, a, p, Fixed(c.getDouble("주사위")))
            assertEquals(c.getString("이름"), c.getString("장면"), text(sc))
            assertEquals(c.getString("이름") + " · 뒤", c.getString("뒤"), text(PlayRules.settle(s, a, sc)))
        }
    }

    @Test
    fun `이어 하는 사례가 PC 와 같다`() {
        val p = play("놀이")
        for (c in rows(cases.getJSONArray("이어 하기"))) {
            val name = c.getString("이름")
            val dice = Fixed(c.getDouble("주사위"))
            var s = state(c.getJSONObject("상태"))
            fun run(first: Act): List<String> {
                val lines = ArrayList<String>()
                var a = first
                for (i in 0 until 5) {
                    val sc = PlayRules.decide(s, a, p, dice)
                    lines += text(sc)
                    s = PlayRules.settle(s, a, sc)
                    a = sc.then ?: break
                }
                return lines
            }
            val want = c.getJSONArray("나온 것")
            rows(c.getJSONArray("일")).forEachIndexed { i, one ->
                val got = when {
                    one.has("한 일") -> run(act(one.getJSONObject("한 일")))
                    one.has("지남") -> {
                        s = PlayRules.fade(s, one.getDouble("지남"))
                        listOf(text(s))
                    }
                    one.has("끌기") -> PlayRules.grab(s, p).let { (next, ops) -> s = next; ops.map { text(it) } }
                    else -> {
                        val t = one.getJSONArray("입은 초")
                        PlayRules.due(s, p, t.getDouble(0), t.getDouble(1), t.getDouble(2))?.let { listOf(text(it)) + run(it) } ?: emptyList()
                    }
                }
                assertEquals("$name · ${i + 1}번째", strings(want.getJSONArray(i)), got)
            }
            assertEquals("$name · 끝", c.getString("끝"), text(s))
        }
    }

    @Test
    fun `물건이 생기는 때와 고르는 것이 PC 와 같다`() {
        val p = play("놀이")
        val o = cases.getJSONObject("생김")
        for (c in rows(o.getJSONArray("다음"))) {
            val got = PlayRules.nextSpawn(spawn(c.opt("앞")), c.getDouble("지금"), Fixed(c.getDouble("주사위")), c.getBoolean("줬나"))
            val want = spawn(c.get("뒤"))!!
            assertEquals("$c", want.at, got.at, 1e-6)
            assertEquals("$c", want.copy(at = 0.0), got.copy(at = 0.0))
        }
        for (c in rows(o.getJSONArray("되나"))) {
            val on = c.getString("막는 것")
            assertEquals("$c", c.getBoolean("되나"), PlayRules.maySpawn(Spawn(c.getDouble("때")), c.getDouble("지금"),
                state(c.getJSONObject("상태")), fullscreen = on == "전체 화면", away = on == "자리 비움", busy = on == "바쁨", dino = on == "공룡"))
        }
        for (c in rows(o.getJSONArray("고름"))) {
            assertEquals("$c", c.getString("고름"), PlayRules.pickSpawn(p, State(c.getString("차림")), Spawn(last = c.getString("마지막")),
                Fixed(c.getDouble("주사위"))))
        }
        val turn = o.getJSONObject("차례")
        assertEquals(strings(turn.getJSONArray("다")), PlayRules.inTurn(p))
        assertEquals(strings(turn.getJSONArray("입는 것 빼고")), PlayRules.inTurn(p, wear = false))
    }

    @Test
    fun `구실마다 고르는 그림이 PC 와 같다`() {
        val names = cases.getJSONObject("그림 이름")
        fun named(file: String) = "$file (${names.optString("c0/$file")})"
        val p = play("놀이")
        val all = cases.getJSONArray("그림")
        assertTrue(all.length() > 100)
        for (i in 0 until all.length()) {
            val row = all.getJSONArray(i)
            val (role, outfit, item, stage) = (0..3).map { row.getString(it) }
            val want = strings(row.getJSONArray(4)).map { named(it.removePrefix("c0/")) }
            assertEquals("$role · $outfit · $item · $stage · 엿보기", want[0], named(p.clip(role, outfit, item, stage, peek = true)!!.file.name))
            assertEquals("$role · $outfit · $item · $stage", want, List(3) { named(p.clip(role, outfit, item, stage)!!.file.name) })
        }
        val fresh = play("놀이")
        val stands = cases.getJSONArray("선 그림")
        for (i in 0 until stands.length()) {
            val row = stands.getJSONArray(i)
            assertEquals("$row", named(row.getString(1).removePrefix("c0/")), named(fresh.stand(state(row.getJSONObject(0)))!!.file.name))
        }
    }

    /** 성질 × 한 일 × 차림 × 젖음 × 배부름 × 형편을 다 돌린 줄의 지문. 틀리면 폰이 낸 줄을 `build/놀이 대조/` 에 적는다. */
    @Test
    fun `전수 지문이 PC 와 같다`() {
        val wrong = ArrayList<String>()
        for (which in listOf("놀이", "놀이 짝")) {
            val p = play(which)
            val o = cases.getJSONObject("전수").getJSONObject(which)
            val g = o.getJSONObject("차례")
            val dice = Fixed(g.getDouble("주사위"))
            val outfits = g.getJSONArray("차림").let { a -> (0 until a.length()).map { strings(a.getJSONArray(it)) } }
            val wets = g.getJSONArray("젖음").let { a -> (0 until a.length()).map { a.getDouble(it) } }
            val fulls = g.getJSONArray("배부름").let { a -> (0 until a.length()).map { a.getInt(it) } }
            val settings = rows(g.getJSONArray("형편"))
            val states = settings.map { state(it.getJSONObject("상태")) }
            for (kind in PlayWords.KINDS) {
                val others = if (kind == PlayWords.MIX) strings(g.getJSONArray("다른 것")) else listOf("")
                val acts = settings.map { set ->
                    strings(g.getJSONArray("물건")).flatMap { item ->
                        others.map {
                            Act(kind, item, at = g.getDouble("시각"), other = it, sec = if (kind == PlayWords.DUE) g.getDouble("초") else 0.0,
                                far = set.getBoolean("멂"), chain = set.getBoolean("이어짐"))
                        }
                    }
                }
                val lines = ArrayList<String>()
                for ((outfit, stage) in outfits) for (wet in wets) for (full in fulls) for (i in states.indices) {
                    val s = states[i].copy(outfit = outfit, stage = stage, wet = wet, full = full)
                    for (a in acts[i]) lines += text(PlayRules.decide(s, a, p, dice))
                }
                val want = o.getJSONObject("한 일마다").getJSONObject(kind)
                val sha = MessageDigest.getInstance("SHA-1").digest(lines.joinToString("") { it + "\n" }.toByteArray())
                    .joinToString("") { "%02x".format(it) }
                if (lines.size == want.getInt("줄") && sha == want.getString("지문")) continue
                File("build/놀이 대조").apply { mkdirs() }.resolve("$which $kind.txt").writeText(lines.joinToString("") { it + "\n" })
                wrong += "$which · $kind"
            }
        }
        if (wrong.isNotEmpty()) {
            fail("규칙이 PC 와 다르다: $wrong. build/놀이 대조/ 의 줄을 `python pc/tests/play_cases.py --줄 <한 일> <놀이|놀이 짝>` 이 낸 줄과 대조")
        }
    }
}
