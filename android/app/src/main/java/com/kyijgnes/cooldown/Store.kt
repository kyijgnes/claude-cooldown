package com.kyijgnes.cooldown

import android.content.Context

/**
 * 설정과 마지막 값. 위젯·알림이 아무 스레드에서나 바로 읽어야 해서
 * SharedPreferences 를 쓴다 (DataStore 는 코루틴이 필요해 위젯에서 불편하다).
 */
object Store {
    private const val FILE = "cooldown"

    private const val K_NOTIFY = "notify"
    private const val K_ASKED_NOTIFY = "asked_notify"
    private const val K_FIVE_PCT = "five_pct"
    private const val K_FIVE_RESET = "five_reset"
    private const val K_WEEK_PCT = "week_pct"
    private const val K_WEEK_RESET = "week_reset"
    private const val K_UPDATED = "updated"
    private const val K_STALE = "stale"
    private const val K_FIVE_SLACK = "five_slack"
    private const val K_WEEK_SLACK = "week_slack"
    private const val K_WIDGET = "claude_widget"
    private const val K_ERROR = "error"
    private const val K_FETCHED = "fetched"
    private const val K_PRESSED = "pressed"

    /** v0.79 까지 PC 연결이 쓰던 값 (서버 주소·키·어디서 받았나). [dropOldPair] 가 지운다. */
    private val OLD_PAIR = listOf("url", "key", "from_app")

    private const val NONE = Long.MIN_VALUE

    private fun prefs(ctx: Context) =
        ctx.applicationContext.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    // ---------------------------------------------------------------- 연결

    /** 우리가 품은 클로드 앱 「사용량」 위젯 번호 (`ClaudeWidget`). 0 이면 안 품었다. */
    fun widgetId(ctx: Context): Int = prefs(ctx).getInt(K_WIDGET, 0)

    fun setWidgetId(ctx: Context, id: Int) {
        // 새로 붙였으면 `사용량 연결 필요` 같은 앞 오류는 끝난 말이다
        prefs(ctx).edit().putInt(K_WIDGET, id).remove(K_ERROR).apply()
    }

    /** 클로드 앱에 연결돼 있나. */
    fun linked(ctx: Context): Boolean = widgetId(ctx) != 0

    /**
     * 옛 PC 연결의 서버 주소·키를 지운다(v0.80). 마지막 값과 설정은 그대로 둔다.
     * 클로드 앱에는 연결한 적이 없는 폰이면 그 값은 더 안 바뀌므로 오래된 값으로 표시한다.
     */
    fun dropOldPair(ctx: Context) {
        val p = prefs(ctx)
        if (OLD_PAIR.none { p.contains(it) }) return
        val e = p.edit()
        OLD_PAIR.forEach { e.remove(it) }
        if (!linked(ctx)) {
            e.remove(K_ERROR)
            if (p.contains(K_UPDATED)) e.putBoolean(K_STALE, true)
        }
        e.apply()
    }

    // ---------------------------------------------------------------- 표시 설정

    /**
     * 상태바·잠금화면·AOD 는 **한 알림 하나**라서 따로 못 켜고 끈다 — 실기로 확인했다.
     * 상태바 아이콘을 없애는 유일한 손잡이(채널 중요도 `MIN`)를 쓰면 삼성 잠금화면이
     * 그 알림을 통째로 감춰서 셋이 같이 사라진다. 그래서 스위치도 하나다.
     */
    fun notifyOn(ctx: Context): Boolean = prefs(ctx).getBoolean(K_NOTIFY, true)

    fun setNotifyOn(ctx: Context, on: Boolean) {
        prefs(ctx).edit().putBoolean(K_NOTIFY, on).apply()
    }

    /**
     * 연결 뒤 홈에서 시스템 알림 권한 창을 **한 번** 띄웠나 (안드로이드 13+).
     * 스위치 기본값이 켜짐이라, 안 물으면 새로 깐 사람은 상태바에 아무것도 안 뜬다.
     */
    fun askedNotify(ctx: Context): Boolean = prefs(ctx).getBoolean(K_ASKED_NOTIFY, false)

    fun setAskedNotify(ctx: Context) {
        prefs(ctx).edit().putBoolean(K_ASKED_NOTIFY, true).apply()
    }

    // ---------------------------------------------------------------- 마지막 값

    fun snapshot(ctx: Context): Snapshot {
        val p = prefs(ctx)
        if (!p.contains(K_UPDATED)) return Snapshot.EMPTY
        return Snapshot(
            five = Limit("5시간", p.pct(K_FIVE_PCT), p.stamp(K_FIVE_RESET), p.getLong(K_FIVE_SLACK, 0L)),
            week = Limit("주간", p.pct(K_WEEK_PCT), p.stamp(K_WEEK_RESET), p.getLong(K_WEEK_SLACK, 0L)),
            updatedAt = p.getLong(K_UPDATED, 0L),
            stale = p.getBoolean(K_STALE, false),
        )
    }

    fun save(ctx: Context, snap: Snapshot) {
        prefs(ctx).edit()
            .putFloat(K_FIVE_PCT, snap.five.pct ?: Float.NaN)
            .putLong(K_FIVE_RESET, snap.five.resetAt ?: NONE)
            .putFloat(K_WEEK_PCT, snap.week.pct ?: Float.NaN)
            .putLong(K_WEEK_RESET, snap.week.resetAt ?: NONE)
            .putLong(K_UPDATED, snap.updatedAt)
            .putBoolean(K_STALE, snap.stale)
            .putLong(K_FIVE_SLACK, snap.five.slack)
            .putLong(K_WEEK_SLACK, snap.week.slack)
            .putLong(K_FETCHED, System.currentTimeMillis())
            .remove(K_ERROR)
            .apply()
    }

    /**
     * 마지막 오류. **값은 지우지 않는다** — 잠깐 안 될 때마다 숫자가 사라지면
     * 정작 궁금한 걸 못 본다 (데스크탑 위젯과 같은 규칙).
     */
    fun saveError(ctx: Context, text: String) {
        prefs(ctx).edit().putString(K_ERROR, text)
            .putLong(K_FETCHED, System.currentTimeMillis()).apply()
    }

    fun error(ctx: Context): String = prefs(ctx).getString(K_ERROR, "") ?: ""

    /** 폰이 마지막으로 값을 받으려 한 시각. 0 이면 아직 없음. */
    fun fetchedAt(ctx: Context): Long = prefs(ctx).getLong(K_FETCHED, 0L)

    /** 사람이 시킨 새로고침이 마지막으로 끝난 시각 (`PetRefresh` 가 연달아 부르지 않게 본다). */
    fun pressedAt(ctx: Context): Long = prefs(ctx).getLong(K_PRESSED, 0L)

    fun setPressedAt(ctx: Context, at: Long) {
        prefs(ctx).edit().putLong(K_PRESSED, at).apply()
    }

    private fun android.content.SharedPreferences.pct(k: String): Float? {
        val v = getFloat(k, Float.NaN)
        return if (v.isNaN()) null else v
    }

    private fun android.content.SharedPreferences.stamp(k: String): Long? {
        val v = getLong(k, NONE)
        return if (v == NONE) null else v
    }
}
