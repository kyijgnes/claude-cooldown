package com.kyijgnes.cooldown

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Calendar

/** 클로드 앱 위젯 글자 읽기 (`UsageText`). 줄은 2026-12-21 실기에서 그대로 옮겼다. */
class UsageTextTest {

    private val H = 3_600_000L
    private val D = 24 * H

    private fun at(day: Int, h: Int, m: Int): Long = Calendar.getInstance().apply {
        clear()
        set(2026, Calendar.DECEMBER, day, h, m)
    }.timeInMillis

    private fun lines(updated: String, vararg rows: String) =
        listOf("사용량", "Claude 사용량", "새로고침, $updated 업데이트됨") + rows

    private fun ok(l: List<String>, now: Long, prev: Snapshot = Snapshot.EMPTY): Snapshot =
        (UsageText.parse(l, now, prev) as Relay.Result.Ok).snapshot

    private fun err(l: List<String>) = (UsageText.parse(l, 0L, Snapshot.EMPTY) as Relay.Result.Err).text

    @Test
    fun `세션과 주간을 읽는다`() {
        val now = at(21, 14, 14)
        val s = ok(lines("오후 2:03", "현재 세션, 1%, 4시간 후 초기화", "1%",
            "주간\u00a0· 모든 모델, 25%, 2일 후 초기화", "주간\u00a0· Fable, 21%, 2일 후 초기화"), now)
        assertEquals(1f, s.five.pct)
        assertEquals(25f, s.week.pct)
        assertEquals(at(21, 14, 3), s.updatedAt)
        assertTrue(s.fromApp && !s.stale && !s.noFive)
        // 진짜 초기화는 18:29 였다. 구간 안에 있어야 한다
        val real = at(21, 18, 29)
        assertTrue(real in (s.five.resetAt!! - s.five.slack / 2)..s.five.endsBy!!)
    }

    @Test
    fun `5시간 한도가 없으면 주간만`() {
        val s = ok(lines("오후 2:20", "주간 · 모든 모델, 26%, 2일 후 초기화"), at(21, 14, 20))
        assertTrue(s.noFive)
        assertEquals("12/23~24 초기화", s.week.whenText(at(21, 14, 20)))
        assertEquals("2~3일 후", s.week.leftText(at(21, 14, 20)))
        assertNull(s.due(s.week, at(21, 14, 20)))   // 하루 폭이면 눈금을 안 긋는다
    }

    @Test
    fun `단위가 바뀌는 순간 좁아지고 정확한 시각은 그대로 둔다`() {
        val a = ok(lines("오후 2:00", "주간 · 모든 모델, 26%, 2일 후 초기화"), at(21, 14, 0))
        val b = ok(lines("오후 2:30", "주간 · 모든 모델, 26%, 2일 후 초기화"), at(21, 14, 30), a)
        val c = ok(lines("오후 3:00", "주간 · 모든 모델, 26%, 1일 후 초기화"), at(21, 15, 0), b)
        assertTrue("폭 ${c.week.slack}", c.week.slack <= 40 * 60_000L)
        assertNotNull(c.due(c.week, at(21, 15, 0)))
        // PC 에서 받아 둔 정확한 시각이 구간 안이면 그것을 쓴다
        val exact = at(24, 10, 12)
        val pc = Snapshot(Limit("5시간", null, null), Limit("주간", 25f, exact), at(21, 14, 0), false)
        val d = ok(lines("오후 2:20", "주간 · 모든 모델, 26%, 2일 후 초기화"), at(21, 14, 20), pc)
        assertEquals(exact, d.week.resetAt)
        assertEquals(0L, d.week.slack)
    }

    @Test
    fun `새 창이 열리면 옛 구간을 버리고 어림이면 늦은 끝에서 0으로`() {
        val old = Snapshot(Limit("5시간", 90f, at(21, 14, 0), H), Limit("주간", null, null), at(21, 13, 0), false)
        assertEquals(90f, old.settled(at(21, 14, 20)).five.pct)
        assertEquals(0f, old.settled(at(21, 14, 30)).five.pct)
        val s = ok(lines("오후 2:40", "현재 세션, 3%, 4시간 후 초기화"), at(21, 14, 40), old)
        assertTrue(s.five.resetAt!! > at(21, 18, 0))
    }

    @Test
    fun `영어와 겹친 단위와 어제 갱신`() {
        val now = at(21, 0, 10)
        val s = ok(listOf("Refresh, Updated 11:50 PM", "Current session, 40%, Resets in 1 hr 30 min",
            "Weekly · All models, 7%, Resets now"), now)
        assertEquals(at(20, 23, 50), s.updatedAt)
        assertTrue(s.five.slack <= 25 * 60_000L)
        assertEquals(7f, s.week.pct)
        assertTrue(s.week.endsBy!! > now)
    }

    @Test
    fun `안 쓴 세션과 모르는 초기화`() {
        val now = at(21, 14, 20)
        assertEquals("사용 전", ok(lines("오후 2:20", "현재 세션, 0%"), now).five.whenText(now))
        assertEquals("시각 모름", ok(lines("오후 2:20", "현재 세션, 5%, 언젠가"), now).five.whenText(now))
    }

    @Test
    fun `값이 없을 때 까닭`() {
        assertEquals("클로드 앱 로그인 필요", err(listOf("사용량을 확인하려면 로그인하세요")))
        assertEquals("클로드 앱 열기 필요", err(listOf("Claude를 열어 사용량을 불러오세요")))
        assertEquals("클로드 앱 응답 없음", err(emptyList()))
        assertEquals("클로드 위젯 형식 변경", err(listOf("무엇인가 다른 말")))
        assertTrue(UsageText.refreshing(listOf("새로고침 중")))
    }
}
