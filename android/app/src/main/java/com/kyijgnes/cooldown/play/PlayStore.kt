package com.kyijgnes.cooldown.play

import android.content.Context
import android.content.SharedPreferences
import kotlin.math.abs

/**
 * 캐릭터 하나가 적어 두는 것: 입은 차림 · 단계 · 벗는 때 · 물건이 나오는 차례 · 다음에 생길 때.
 *
 * - 차림은 **한 벌**이다. 앱 화면·배경화면·위젯이 같은 것을 읽는다(프로세스가 하나라 바로 보인다).
 *   바뀌면 `stamp` 가 오른다. 그리는 쪽은 그것만 보면 된다(`BuddyPack.sync` 가 본다).
 * - 손대지 않은 시간은 **벽시계**다(12-28 사용자). 마지막으로 손댄 시각을 적어 두므로 화면이 숨어 있던 시간도 센다.
 * - 시각은 전부 `System.currentTimeMillis()` 의 ms 다.
 */
class PlayStore(ctx: Context, private val char: String) {
    private val prefs: SharedPreferences = ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun key(name: String) = "$name|$char"

    // ---------------------------------------------------------------- 차림

    /** 입고 있는 차림 이름. 없으면 빈 글자. */
    fun outfit(): String = note(OUTFIT, "")

    /** 파먹은 단계. */
    fun stage(): String = note(STAGE, "")

    /** 입은 차림을 적는다. 빈 글자면 벗은 것. `after` 는 손대지 않으면 벗는 때(초). 단계는 처음으로 돌아간다. */
    fun setOutfit(outfit: String, after: Double = 0.0, now: Long = System.currentTimeMillis()) {
        prefs.edit().apply {
            put(OUTFIT, outfit)
            put(STAGE, "")
            put(STRIP_AFTER, if (outfit.isEmpty()) 0L else (after * 1000).toLong())
            put(TOUCHED, if (outfit.isEmpty()) 0L else now)
            putLong(STAMP, stampNow() + 1)
        }.apply()
    }

    fun setStage(stage: String) {
        prefs.edit().apply { put(STAGE, stage); putLong(STAMP, stampNow() + 1) }.apply()
    }

    /** 차림이나 단계가 바뀌면 오르는 번호 (캐릭터를 안 가린다). */
    fun stamp(): Long = stampNow()

    private fun stampNow() = prefs.getLong(STAMP, 0L)

    /** 손을 댔다: 벗는 때를 처음부터 다시 센다. 벗는 때의 1/30 보다 덜 지났으면 안 적는다(잦은 저장 막기). */
    fun touched(now: Long = System.currentTimeMillis()) {
        if (outfit().isEmpty()) return
        val after = note(STRIP_AFTER, 0L)
        if (abs(now - note(TOUCHED, 0L)) * 30 >= after) prefs.edit().apply { put(TOUCHED, now) }.apply()
    }

    /** 차림을 입은 채 손대지 않고 지난 초. 폰 시계가 뒤로 갔으면 0. */
    fun alone(now: Long = System.currentTimeMillis()): Double {
        val from = note(TOUCHED, 0L)
        return if (outfit().isEmpty() || from == 0L) 0.0 else maxOf(0L, now - from) / 1000.0
    }

    /** 벗을 때가 됐나. */
    fun stripDue(now: Long = System.currentTimeMillis()): Boolean {
        val after = note(STRIP_AFTER, 0L)
        return after > 0L && outfit().isNotEmpty() && alone(now) * 1000 >= after
    }

    // ---------------------------------------------------------------- 물건이 생기는 때

    /** 다음에 생길 때. `Spawn.at` 은 벽시계 초다(`now / 1000.0`). 적은 것이 없으면 null. */
    fun spawn(): Spawn? {
        val at = note(SPAWN_AT, 0L)
        return if (at == 0L) null else Spawn(at / 1000.0, note(SPAWN_BONUS, 0L).toInt(), note(SPAWN_LAST, ""))
    }

    fun setSpawn(s: Spawn) {
        prefs.edit().apply {
            put(SPAWN_AT, (s.at * 1000).toLong())
            put(SPAWN_BONUS, s.bonus.toLong())
            put(SPAWN_LAST, s.last)
        }.apply()
    }

    // ---------------------------------------------------------------- 그 밖의 한 칸 (왼쪽 차례 · 서랍 차례 · 옷장 차례)

    fun note(name: String, default: String): String = try {
        prefs.getString(key(name), default) ?: default
    } catch (e: ClassCastException) {
        default
    }

    fun note(name: String, default: Long): Long = try {
        prefs.getLong(key(name), default)
    } catch (e: ClassCastException) {
        default
    }

    fun setNote(name: String, value: String) = prefs.edit().apply { put(name, value) }.apply()

    fun setNote(name: String, value: Long) = prefs.edit().apply { put(name, value) }.apply()

    private fun SharedPreferences.Editor.put(name: String, v: String) {
        if (v.isEmpty()) remove(key(name)) else putString(key(name), v)
    }

    private fun SharedPreferences.Editor.put(name: String, v: Long) {
        if (v == 0L) remove(key(name)) else putLong(key(name), v)
    }

    companion object {
        private const val PREFS = "play"
        private const val STAMP = "stamp"
        private const val OUTFIT = "차림"
        private const val STAGE = "단계"
        private const val TOUCHED = "손댄 때"
        private const val STRIP_AFTER = "벗는 때"
        private const val SPAWN_AT = "생길 때"
        private const val SPAWN_BONUS = "더 나온 횟수"
        private const val SPAWN_LAST = "마지막에 생긴 것"
        const val LEFT_TURN = "왼쪽 차례"
        const val DRAWER_TURN = "서랍 차례"
        const val CLOSET_TURN = "옷장 차례"
    }
}
