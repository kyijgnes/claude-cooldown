package com.kyijgnes.cooldown.sense

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.max

/**
 * 폰 상태 읽기. 지금은 충전기 하나뿐이다. 폰을 움직여서 하는 반응(기울이기·흔들기·거꾸로)과 가속도계는
 * 12-28 에 뺐다(`docs/모바일 놀기 설계.md` 11절).
 */
object PhoneSense {
    /** 지금 충전 중인가 — 붙박이 방송(`ACTION_BATTERY_CHANGED`)을 한 번 읽는다. 상주 수신기는 두지 않는다. */
    fun charging(ctx: Context): Boolean {
        val i: Intent = try {
            ctx.applicationContext.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        } catch (e: Exception) {
            null
        } ?: return false
        return i.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0
    }
}

/** 충전기를 **꽂은 순간**만 참 — 보일 때마다 `PhoneSense.charging` 값을 넣는다. 처음 읽은 값이 꽂힘이면 그것도 꽂은 것으로 본다. */
class PlugEdge {
    private var last: Boolean? = null

    /** 지난번엔 안 꽂혀 있었는데(또는 처음) 지금 꽂혀 있으면 참 (먹기 한 번). */
    fun update(charging: Boolean): Boolean {
        val was = last
        last = charging
        return charging && was != true
    }
}

/**
 * **손가락으로 끌며 흔들기** 재기 — PC `skins/base.py` 의 `ShakeMeter` 와 같은 규칙이다(가로·세로를 따로 보고,
 * 폭과 빠르기를 다 넘긴 방향 바뀜만 센다). 쌓고 식히는 것은 `Mascot` 이 한다.
 * 자리 단위는 **칸**(화면마다 도트 크기가 달라도 손맛이 같게), 때는 밖에서 받는다.
 */
class ShakeTurns {
    private val last = floatArrayOf(0f, 0f)
    private val peak = floatArrayOf(0f, 0f)
    private val dir = intArrayOf(0, 0)
    private val path = ArrayDeque<Pair<Long, Float>>()   // (앞 점의 때, 거기서 움직인 길이)
    private var prevMs = -1L

    /** 새로 잡았다 — 앞에서 흔든 것은 잊는다. */
    fun reset() {
        prevMs = -1L
        dir.fill(0)
        path.clear()
    }

    /** 손끝 자리 하나(칸). 이번에 세게 방향을 바꾼 횟수(0~2, 가로와 세로)를 돌려준다. */
    fun feed(x: Float, y: Float, ms: Long): Int {
        if (prevMs < 0L) {
            peak[0] = x; peak[1] = y
        } else {
            path.addLast(prevMs to hypot(x - last[0], y - last[1]))
        }
        last[0] = x; last[1] = y
        prevMs = ms
        while (path.isNotEmpty() && ms - path.first().first > SPAN_MS) path.removeFirst()
        val span = if (path.isEmpty()) SPAN_MS else max(50L, ms - path.first().first)
        var length = 0f
        for (p in path) length += p.second
        val fast = length / (span / 1000f) >= SPEED
        var hits = 0
        for (i in 0..1) {
            val v = last[i]
            val moved = v - peak[i]
            when {
                dir[i] == 0 -> if (abs(moved) >= SWING) { dir[i] = if (moved > 0f) 1 else -1; peak[i] = v }
                moved * dir[i] > 0f -> peak[i] = v
                abs(moved) >= SWING -> {
                    if (fast) hits++
                    dir[i] = -dir[i]
                    peak[i] = v
                }
            }
        }
        return hits
    }

    companion object {
        const val SWING = 8f             // 한 번 휘두른 폭 (칸, 캐릭터 키의 2/3 쯤)
        const val SPEED = 140f           // 그 무렵 손 빠르기 (칸/초). 천천히 옮기는 것은 안 센다
        const val SPAN_MS = 350L         // 빠르기를 재는 사이
    }
}
