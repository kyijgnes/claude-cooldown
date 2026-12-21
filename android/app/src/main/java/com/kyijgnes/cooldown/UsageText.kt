package com.kyijgnes.cooldown

import java.util.Calendar

/**
 * 클로드 앱 「사용량」 위젯의 글자 → [Snapshot]. 화면도 안드로이드 뷰도 모른다(시험하기 쉽게).
 *
 * 2026-12-21 실기(클로드 앱 1.261217)에서 본 줄:
 *   `새로고침, 오후 2:20 업데이트됨` · `현재 세션, 1%, 4시간 후 초기화` ·
 *   `주간 · 모든 모델, 26%, 2일 후 초기화` · `주간 · Fable, 21%, 2일 후 초기화`
 * 5시간 한도가 없는 계정에는 `현재 세션` 줄이 아예 없다.
 *
 * ★ 남은 시간은 **내림한 가장 큰 단위 하나**다(2일 20시간 → `2일`). 그래서 초기화 시각은 점이 아니라
 *   구간이고([Limit.slack]), 읽을 때마다 앞에 알던 구간과 겹쳐 좁힌다. `2일` 이 `1일` 로 바뀌는 순간을
 *   지나면 갱신 간격만큼으로 좁아진다.
 */
object UsageText {
    private const val MIN = 60_000L
    private const val HOUR = 60 * MIN
    private const val DAY = 24 * HOUR

    /** 이보다 오래된 값이면 화면에 '몇 분 전 값' 을 적는다. 클로드 앱은 30분쯤마다 새로 받는다. */
    private const val STALE_MS = 60 * MIN

    private val ROW = Regex("""^(.+?),\s*(\d{1,3})\s*%[^,]*(?:,\s*(.+))?$""")
    private val CLOCK = Regex("""(\d{1,2}):(\d{2})""")
    private val SPAN = Regex(
        """(\d+)\s*(일|시간|분|days?|hours?|hrs?|minutes?|mins?|d|h|m)(?![a-z])""", RegexOption.IGNORE_CASE,
    )
    private val SOON = Regex("곧 초기화|resets now", RegexOption.IGNORE_CASE)
    private val UPDATED = Regex("업데이트됨|^(refresh, )?updated ", RegexOption.IGNORE_CASE)

    fun isRefresh(text: CharSequence?): Boolean =
        text != null && Regex("^(새로고침|refresh)", RegexOption.IGNORE_CASE).containsMatchIn(text)

    fun refreshing(lines: List<String>): Boolean =
        lines.any { Regex("새로고침 중|^refreshing", RegexOption.IGNORE_CASE).containsMatchIn(it) }

    fun parse(lines: List<String>, now: Long, prev: Snapshot): Relay.Result {
        val at = lines.firstOrNull { UPDATED.containsMatchIn(it) }?.let { clock(it, now, past = true) }
        // 시각을 못 읽었으면 앞서 알던 시각을 둔다. 새 값인 척하지 않는다
        val updated = at ?: prev.updatedAt.takeIf { it > 0 } ?: now
        var five: Limit? = null
        var week: Limit? = null
        for (line in lines) {
            val m = ROW.find(line.replace('\u00a0', ' ').replace('\n', ' ').trim()) ?: continue
            val (name, pct, rest) = m.destructured
            val value = pct.toFloat().coerceIn(0f, 100f)
            when {
                five == null && (name.contains("세션") || name.contains("session", true)) ->
                    five = limit("5시간", value, rest, updated, now, prev.five)
                week == null && (name.contains("모든 모델") || name.contains("all models", true) ||
                    name.matches(Regex("주간( 한도)?|weekly( limits?)?", RegexOption.IGNORE_CASE))) ->
                    week = limit("주간", value, rest, updated, now, prev.week)
            }
        }
        if (five == null && week == null) return Relay.Result.Err(why(lines))
        return Relay.Result.Ok(
            Snapshot(
                five = five ?: Limit("5시간", null, null),
                week = week ?: Limit("주간", null, null),
                updatedAt = updated,
                stale = now - updated > STALE_MS,
                fromApp = true,
            )
        )
    }

    /** 숫자 줄이 하나도 없을 때 위젯이 하는 말 → 우리 상태 줄. */
    private fun why(lines: List<String>): String {
        val all = lines.joinToString("\n")
        fun has(vararg s: String) = s.any { all.contains(it, ignoreCase = true) }
        return when {
            has("로그인하세요", "sign in") -> "클로드 앱 로그인 필요"
            has("Claude를 열어", "open claude") -> "클로드 앱 열기 필요"
            has("데이터가 없습니다", "no usage data") -> "사용량 없음"
            has("사용할 수 없습니다", "isn’t available", "isn't available") -> "사용량 위젯 없음"
            lines.none { it.isNotBlank() } -> "클로드 앱 응답 없음"
            else -> "클로드 위젯 형식 변경"
        }
    }

    private fun limit(label: String, pct: Float, rest: String, updated: Long, now: Long, prev: Limit): Limit {
        if (rest.isBlank()) return Limit(label, pct, null)
        // 글자가 갱신 때 적힌 것인지 다시 그린 때 적힌 것인지 모른다. 둘 다 되게 넓게 잡는다
        val base = minOf(updated, now)
        if (SOON.containsMatchIn(rest)) return narrow(Limit(label, pct, null), base, now + 10 * MIN, prev)
        val spans = SPAN.findAll(rest).toList()
        if (spans.isEmpty()) {
            val t = clock(rest, now, past = false) ?: return Limit(label, pct, null)
            return Limit(label, pct, t)
        }
        var sum = 0L
        var unit = DAY
        for (s in spans) {
            val u = when (s.groupValues[2].lowercase().first()) {
                '일', 'd' -> DAY
                '시', 'h' -> HOUR
                else -> MIN
            }
            sum += s.groupValues[1].toLong() * u
            unit = minOf(unit, u)
        }
        // 갱신 시각은 분까지만 적혀 있다(14:20 = 14:20:00~59). 늦은 끝은 지금 기준
        return narrow(Limit(label, pct, null), base + sum, maxOf(now, updated + MIN) + sum + unit, prev)
    }

    /** [lo, hi] 를 앞서 알던 구간과 겹친다. 안 겹치면(새 창) 새 구간만 쓴다. */
    private fun narrow(l: Limit, lo: Long, hi: Long, prev: Limit): Limit {
        val was = prev.resetAt
        if (was != null) {
            // PC 에서 받은 정확한 시각이 구간 안이면 그것이 답이다
            if (prev.slack == 0L && was in (lo - 2 * MIN)..(hi + 2 * MIN)) return l.copy(resetAt = was)
            val a = maxOf(lo, was - prev.slack / 2)
            val b = minOf(hi, was + prev.slack / 2)
            if (prev.slack > 0 && a <= b) return range(l, a, b)
        }
        return range(l, lo, hi)
    }

    private fun range(l: Limit, lo: Long, hi: Long) =
        l.copy(resetAt = lo + (hi - lo) / 2, slack = (hi - lo).coerceAtLeast(2 * MIN))

    /** `오후 2:20`·`2:20 PM`·`14:20` → 지금에서 가장 가까운 지난(또는 다가올) 그 시각. */
    private fun clock(text: String, now: Long, past: Boolean): Long? {
        val m = CLOCK.find(text) ?: return null
        var h = m.groupValues[1].toInt()
        val pm = text.contains("오후") || text.contains("pm", true) || text.contains("p.m.", true)
        val am = text.contains("오전") || text.contains("am", true) || text.contains("a.m.", true)
        if (pm && h < 12) h += 12
        if (am && h == 12) h = 0
        val c = Calendar.getInstance().apply {
            timeInMillis = now
            set(Calendar.HOUR_OF_DAY, h)
            set(Calendar.MINUTE, m.groupValues[2].toInt())
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
        }
        if (past && c.timeInMillis > now + MIN) c.add(Calendar.DAY_OF_MONTH, -1)
        if (!past && c.timeInMillis <= now) c.add(Calendar.DAY_OF_MONTH, 1)
        return c.timeInMillis
    }
}
