package com.kyijgnes.cooldown

import org.json.JSONObject
import java.util.Calendar
import java.util.Locale

/**
 * 사용량 값과 그 표시 규칙. 화면(위젯·알림·배경화면)은 전부 여기 문자열을 쓴다.
 *
 * 데스크탑 cooldown_core.py 와 같은 규칙:
 *   · 퍼센트는 0~100 스케일 (100 을 곱하지 않는다)
 *   · 값이 없으면 null — '--' 로 그린다
 */

/** 한도 하나. pct 가 null 이면 이 계정에 그 한도가 없거나 아직 모른다. */
data class Limit(
    val label: String,
    val pct: Float?,
    val resetAt: Long?,
    /**
     * 초기화 시각을 어림한 폭(ms). 0 이면 정확하다(PC 에서 받은 값). 클로드 앱 위젯은 `2일 후` 처럼만
     * 말하므로 `resetAt ± slack/2` 안 어딘가라는 뜻이다(`UsageText`).
     */
    val slack: Long = 0L,
) {

    /** 이 시각이면 틀림없이 풀렸다. 어림이면 늦은 끝을 본다. */
    val endsBy: Long? get() = resetAt?.plus(slack / 2)

    /**
     * **초기화 시각이 지났으면 0% 로 본다.**
     *
     * PC 가 꺼져 있어도 폰이 스스로 맞추는 핵심 규칙이다 — 창은 시간이 지나면
     * 반드시 풀리고, 그 뒤로는 다시 쓰기 전까지 0% 다. 옛 퍼센트를 그대로 두면
     * 폰이 며칠씩 틀린 숫자를 붙들고 있게 된다.
     */
    fun settled(now: Long): Limit =
        if (endsBy.let { it != null && it <= now }) copy(pct = 0f, resetAt = null, slack = 0L) else this

    /** '47%' / '--' */
    fun pctText(): String = pct?.let { "${Math.round(it)}%" } ?: "--"

    /**
     * '17:32 초기화' / '내일 09:00 초기화' / '7/31 09:00 초기화' / '사용 전'.
     *
     * 남은 시간(2시간 07분 후)이 아니라 **절대 시각**을 쓴다. 위젯은 15분에 한 번만
     * 갱신되므로 상대 시간을 적으면 화면이 그새 틀려 버린다. 절대 시각은 안 틀린다.
     */
    fun whenText(now: Long): String {
        if (resetAt == null) return none()
        if (slack > 0L) return roughWhen(now)
        val at = Calendar.getInstance().apply { timeInMillis = resetAt }
        val today = Calendar.getInstance().apply { timeInMillis = now }
        val hm = String.format(
            Locale.KOREA, "%02d:%02d",
            at.get(Calendar.HOUR_OF_DAY), at.get(Calendar.MINUTE)
        )
        val days = dayDiff(today, at)
        val head = when {
            days <= 0L -> ""
            days == 1L -> "내일 "
            else -> "${at.get(Calendar.MONTH) + 1}/${at.get(Calendar.DAY_OF_MONTH)} "
        }
        return "$head$hm 초기화"
    }

    /** 쓴 것이 있는데 시각이 없으면 '사용 전' 이 아니라 모르는 것이다. */
    private fun none(): String = if ((pct ?: 0f) > 0f) "시각 모름" else "사용 전"

    /** 어림한 초기화: '17:30쯤 초기화' → '18시쯤 초기화' → '12/24 초기화' → '12/23~24 초기화'. 폭만큼만 말한다. */
    private fun roughWhen(now: Long): String {
        val step = if (slack <= FINE_MS) 10 * 60_000L else 60 * 60_000L
        fun cal(t: Long) = Calendar.getInstance().apply { timeInMillis = t }
        fun day(c: Calendar) = "${c.get(Calendar.MONTH) + 1}/${c.get(Calendar.DAY_OF_MONTH)}"
        if (slack <= ROUGH_MS) {
            val at = cal(Math.round(resetAt!! / step.toDouble()) * step)
            val h = at.get(Calendar.HOUR_OF_DAY)
            val hm = if (slack <= FINE_MS) String.format(Locale.KOREA, "%02d:%02d", h, at.get(Calendar.MINUTE)) else "${h}시"
            val head = when (dayDiff(cal(now), at)) {
                0L -> ""
                1L -> "내일 "
                else -> "${day(at)} "
            }
            return "$head${hm}쯤 초기화"
        }
        val a = cal(maxOf(now, resetAt!! - slack / 2))
        val b = cal(resetAt + slack / 2)
        return when {
            dayDiff(a, b) == 0L -> "${day(a)} 초기화"
            a.get(Calendar.MONTH) == b.get(Calendar.MONTH) -> "${day(a)}~${b.get(Calendar.DAY_OF_MONTH)} 초기화"
            else -> "${day(a)}~${day(b)} 초기화"
        }
    }

    /** 어림한 남은 시간: '약 4시간 후' / '2~3일 후'. */
    private fun roughLeft(now: Long): String {
        val lo = (resetAt!! - slack / 2 - now).coerceAtLeast(0L)
        val hi = resetAt + slack / 2 - now
        val hour = 3_600_000L
        val mid = (lo + hi) / 2
        return when {
            hi <= hour -> "약 ${((mid + 300_000L) / 600_000L * 10).coerceAtLeast(10L)}분 후"
            hi <= 24 * hour -> "약 ${((mid + hour / 2) / hour).coerceAtLeast(1L)}시간 후"
            slack <= ROUGH_MS -> {
                val h = (mid + hour / 2) / hour
                "약 ${h / 24}일 ${h % 24}시간 후"
            }
            lo < 24 * hour -> "2일 안"
            else -> {
                val a = lo / (24 * hour)
                val b = (hi + 23 * hour) / (24 * hour)   // 몇 분 넘친 것으로 하루를 더하지 않는다
                if (a == b) "${a}일 후" else "$a~${b}일 후"
            }
        }
    }

    /**
     * '적정선' — 창이 흐른 만큼(0~100). 게이지에 눈금으로 긋는다. 채운 양이 이 눈금을
     * 앞질렀으면 이대로면 초기화 전에 바닥난다는 뜻. 데스크탑 위젯(cooldown_core.pace/
     * five_due)의 눈금과 같은 값이다.
     *
     * 판정(여유/빠름)은 내지 않는다 — 5시간 창은 앞쪽에 몰아 쓰는 게 정상이라 눈금만.
     * 창이 없거나(초기화 시각 없음) 창 길이를 벗어난 값이면 null(눈금을 숨긴다).
     */
    fun dueFraction(now: Long, spanMs: Long): Float? {
        val reset = resetAt ?: return null
        if (pct == null || slack > spanMs / 10) return null   // 폭이 넓으면 눈금 자리가 거짓말이 된다
        val left = reset - now
        if (left <= 0L || left > spanMs) return null
        return ((spanMs - left).toFloat() / spanMs.toFloat() * 100f).coerceIn(0f, 100f)
    }

    /** '2시간 07분 후' — 초 단위로 다시 그리는 배경화면에서만 쓴다. */
    fun leftText(now: Long): String {
        if (resetAt == null) return none()
        if (slack > 0L) return roughLeft(now)
        val secs = (resetAt - now) / 1000
        if (secs <= 0) return "곧 초기화"
        val mins = (secs / 60).toInt()
        return when {
            mins >= 1440 -> "${mins / 1440}일 ${(mins % 1440) / 60}시간 후"
            mins >= 60 -> String.format(Locale.KOREA, "%d시간 %02d분 후", mins / 60, mins % 60)
            else -> "${mins}분 후"
        }
    }

    private fun dayDiff(from: Calendar, to: Calendar): Long {
        val a = from.clone() as Calendar
        val b = to.clone() as Calendar
        for (c in listOf(a, b)) {
            c.set(Calendar.HOUR_OF_DAY, 0)
            c.set(Calendar.MINUTE, 0)
            c.set(Calendar.SECOND, 0)
            c.set(Calendar.MILLISECOND, 0)
        }
        return Math.round((b.timeInMillis - a.timeInMillis) / 86_400_000.0).toLong()
    }

    companion object {
        // 창 길이 — dueFraction(적정선) 계산에 쓴다. 데스크탑과 같다(정확히 5시간 / 7일).
        const val FIVE_SPAN_MS = 5L * 60 * 60 * 1000
        const val WEEK_SPAN_MS = 7L * 24 * 60 * 60 * 1000

        /** 어림 폭이 이 안이면 10분 단위로, 아래 것 안이면 시 단위로 적는다. 더 넓으면 날짜만. */
        private const val FINE_MS = 40L * 60 * 1000
        private const val ROUGH_MS = 3L * 60 * 60 * 1000
    }
}

/**
 * 한 번 읽어온 사용량 전체.
 *
 * @param updatedAt PC 가 마지막으로 올린 시각 (클로드 앱에서 읽었으면 그 위젯이 갱신된 시각)
 * @param stale     PC 가 20분 넘게 안 올렸다 (서버가 알려 준다) — 꺼져 있다는 뜻
 * @param fromApp   PC 가 아니라 폰의 클로드 앱 위젯에서 읽은 값
 */
data class Snapshot(
    val five: Limit,
    val week: Limit,
    val updatedAt: Long,
    val stale: Boolean,
    val fromApp: Boolean = false,
) {
    /** 지금 시각 기준으로 초기화를 반영한 값. 화면은 반드시 이걸 그린다. */
    fun settled(now: Long) = copy(five = five.settled(now), week = week.settled(now))

    /**
     * **5시간 한도가 없는 계정인가** (확인이 끝난 Ultra). 판정은 여기 한 곳뿐이고 화면은 전부 이것만 본다.
     *
     * PC 는 그럴 때 5시간 %·초기화 시각을 둘 다 null 로 올린다. 주간까지 없으면 아직 값을 한 번도 못
     * 받은 것(`EMPTY`)이라 다르다. 값에서 바로 나오므로 5시간 값이 다시 오면 저절로 돌아온다.
     */
    val noFive: Boolean get() = five.pct == null && five.resetAt == null && week.pct != null

    /** 화면에 그릴 한도들, 위에서 아래로. 5시간 한도가 없으면 주간 하나다. */
    val limits: List<Limit> get() = if (noFive) listOf(week) else listOf(five, week)

    /** 주인공 한도: 상태바 숫자·알림 색·진행 막대·캐릭터 기분이 본다. 5시간, 없으면 주간. */
    val main: Limit get() = if (noFive) week else five

    /** 그 한도의 적정선(`Limit.dueFraction`). 창 길이는 5시간·주간이 다르다. */
    fun due(limit: Limit, now: Long): Float? =
        limit.dueFraction(now, if (limit === week) Limit.WEEK_SPAN_MS else Limit.FIVE_SPAN_MS)

    /** 더 급한 쪽. 작은 위젯처럼 하나만 보여 줄 때. */
    fun worst(): Limit = if ((week.pct ?: -1f) > (main.pct ?: -1f)) week else main

    /**
     * 값이 오래됐으면 '얼마나 오래됐는지'. 안 오래됐으면 빈 문자열.
     *
     * 'PC 꺼짐' 이라고 단정하지 않는다 — PC 가 켜져 있어도 위젯이 안 떠 있거나
     * 보내기가 꺼져 있으면 똑같이 값이 안 올라온다. 원인을 짐작해 적으면
     * 오히려 엉뚱한 데를 보게 된다. 사실(몇 분 전 값인지)만 적는다.
     */
    fun ageText(now: Long): String {
        if (!stale || updatedAt == 0L) return ""
        val mins = ((now - updatedAt) / 60_000L).coerceAtLeast(0L)
        val from = if (fromApp) "클로드 앱 값" else "PC 값"
        return when {
            mins >= 1440 -> "$from ${mins / 1440}일 전"
            mins >= 60 -> "$from ${mins / 60}시간 전"
            else -> "$from ${mins}분 전"
        }
    }

    companion object {
        val EMPTY = Snapshot(Limit("5시간", null, null), Limit("주간", null, null), 0L, true)

        /** 릴레이 서버 응답(server/app/api/cooldown/route.ts 의 GET) 을 읽는다. */
        fun parse(body: String): Snapshot? = try {
            val o = JSONObject(body)
            val five = Limit("5시간", o.pct("five_hour_pct"), o.iso("five_hour_reset"))
            val week = Limit("주간", o.pct("seven_day_pct"), o.iso("seven_day_reset"))
            // 필드 이름만 바뀌어도 예외 없이 전부 null 이 된다 — 그건 고장이지 빈 값이 아니다
            if (five.pct == null && week.pct == null) null
            else Snapshot(
                five = five,
                week = week,
                updatedAt = o.iso("updated_at") ?: System.currentTimeMillis(),
                stale = o.optBoolean("stale", false),
            )
        } catch (e: Exception) {
            null
        }

        private fun JSONObject.pct(name: String): Float? {
            if (isNull(name)) return null
            val v = optDouble(name, Double.NaN)
            return if (v.isNaN()) null else v.toFloat().coerceIn(0f, 100f)
        }

        /** '2026-07-29T13:20:00+00:00' → epoch millis. 못 읽으면 null. */
        private fun JSONObject.iso(name: String): Long? {
            val raw = optString(name).takeIf { it.isNotEmpty() && it != "null" } ?: return null
            return parseIso(raw)
        }

        fun parseIso(raw: String): Long? = try {
            // API 26 이상이면 java.time 을 그대로 쓸 수 있다 (오프셋·Z 둘 다 처리)
            java.time.OffsetDateTime.parse(raw.replace(" ", "T")).toInstant().toEpochMilli()
        } catch (e: Exception) {
            try {
                java.time.LocalDateTime.parse(raw.replace(" ", "T"))
                    .toInstant(java.time.ZoneOffset.UTC).toEpochMilli()
            } catch (e2: Exception) {
                null
            }
        }
    }
}
