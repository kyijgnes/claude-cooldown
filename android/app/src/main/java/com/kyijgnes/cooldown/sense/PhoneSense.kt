package com.kyijgnes.cooldown.sense

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.BatteryManager
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.sqrt

/**
 * 폰 몸짓 읽기 (2026-12-02, `docs/모바일 캐릭터 설계.md` 3-1·3-2·3-4·3-7).
 *
 * **가속도계 하나**로 중력 방향(느린 성분, 기울기)과 흔들림(빠른 성분)을 같이 얻는다.
 * 그리고 있는 동안만 등록한다: 배경화면은 보일 때 `start`, 숨을 때·죽을 때 `stop`. 앱은 `resume`/`pause`.
 *
 * 숫자(문턱)는 **이 파일 한 곳에서만** 고친다(실기로 손에 맞출 때). 계산 부분(`Tilt`·`ShakeDetector`·`PlugEdge`)은
 * 안드로이드 없이 시험되게 따로 둔다.
 *
 *     val sense = PhoneSense(ctx, object : PhoneSense.Listener {
 *         override fun onTilt(gx: Float, gy: Float, gz: Float) = mascot.tilt(gx, gy, gz)
 *         override fun onShake(strength: Float) = mascot.shake(strength)
 *     })
 *     sense.start()   // 보일 때 (PhoneSense.enabled(ctx) 가 참일 때만)
 *     sense.stop()    // 숨을 때·죽을 때
 */
class PhoneSense(context: Context, private val listener: Listener) : SensorEventListener {

    interface Listener {
        /** 중력(느린 성분) — 가속도계 값 그대로(m/s²). 세워 든 폰은 `gy` ≈ +9.8. `Mascot.tilt` 에 그대로 넘긴다. */
        fun onTilt(gx: Float, gy: Float, gz: Float)
        /** 흔들기 한 번 — 세기 1(문턱) ~ 2.5. `Mascot.shake` 에 그대로 넘긴다. */
        fun onShake(strength: Float)
    }

    private val sm = context.applicationContext.getSystemService(Context.SENSOR_SERVICE) as? SensorManager
    private val accel = sm?.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
    private val shake = ShakeDetector()
    /** 등록돼 있는가 (시험·중복 등록 막기). */
    var running = false
        private set

    /** 가속도계를 건다. 이미 걸려 있거나 센서가 없으면 아무것도 안 한다. 걸었으면 참. */
    fun start(): Boolean {
        if (running) return true
        val s = accel ?: return false
        shake.reset()
        running = sm?.registerListener(this, s, SensorManager.SENSOR_DELAY_GAME) == true
        return running
    }

    /** 가속도계를 푼다. 여러 번 불러도 된다. */
    fun stop() {
        if (!running) return
        sm?.unregisterListener(this)
        running = false
    }

    override fun onSensorChanged(e: SensorEvent) {
        if (e.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        feed(e.values[0], e.values[1], e.values[2], e.timestamp / 1_000_000L)
    }

    /** 값 하나를 넣는다 (센서가 부른다. 시험은 이것을 바로 부른다). `ms` 는 단조 시각. */
    fun feed(ax: Float, ay: Float, az: Float, ms: Long) {
        val hit = shake.feed(ax, ay, az, ms)
        val g = shake.slow
        listener.onTilt(g[0], g[1], g[2])
        if (hit > 0f) listener.onShake(hit)
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    companion object {
        // ── 기울기 (3-1) ──
        const val LEAN_DEG = 8f          // 이보다 작으면 손떨림 (반응 없음)
        const val SLIDE_DEG = 25f        // 이 넘으면 미끄러짐
        const val UPSIDE_DEG = 120f      // 이 넘으면 거꾸로 (1초 넘게 들면 허우적)
        const val FLAT_RATIO = 0.5f      // 화면 면 안 중력이 전체의 이만큼 안 되면 눕힌 폰 (≈ 30° 안쪽)

        // ── 흔들기 (3-2) ──
        const val SHAKE_ACCEL = 12f      // 중력을 뺀 가속도가 이만큼(m/s²) 넘어야 한 번 친 것
        const val SHAKE_WINDOW_MS = 600L // 이 안에 방향이 세 번 바뀌면 흔들기
        const val SHAKE_TURNS = 3
        const val SHAKE_MAX = 2.5f       // 세기 상한 (문턱의 배수)
        const val GRAVITY_KEEP = 0.92f   // 흔들기용 중력 저역 통과 비율 (50Hz 기준, 약 0.25초)
        const val TILT_KEEP = 0.96f      // 기울기용 중력 — 더 느리게 (약 0.5초). 흔드는 동안 미끄러지지 않게

        private const val PREFS = "sense"
        private const val K_ON = "motion"

        /** 「폰 움직임에 반응」 스위치 (기본 켬). 끄면 기울기·흔들기를 둘 다 안 건다. */
        fun enabled(ctx: Context): Boolean =
            ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(K_ON, true)

        fun setEnabled(ctx: Context, on: Boolean) {
            ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean(K_ON, on).apply()
        }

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
}

/** 기울기 한 장면 — `level` 과 낮은 쪽(`side` -1 왼쪽 / 1 오른쪽), 세운 폰에서 좌우로 기운 각도(°). */
data class Tilt(val level: Level, val side: Int, val deg: Float) {
    enum class Level { FLAT, NONE, LEAN, SLIDE, UPSIDE }

    companion object {
        val FLAT = Tilt(Level.FLAT, 0, 0f)

        /**
         * 가속도계 중력 값(m/s², 위를 향하는 쪽이 +)으로 단계를 낸다.
         * 세워 든 폰은 `gy` ≈ +9.8, 오른쪽이 낮게 기울면 `gx` 가 음수, 눕히면 `gz` ≈ ±9.8.
         */
        fun of(gx: Float, gy: Float, gz: Float): Tilt {
            val plane = sqrt(gx * gx + gy * gy)
            val all = sqrt(plane * plane + gz * gz)
            if (all < 1f || plane < all * PhoneSense.FLAT_RATIO) return FLAT     // 눕힌 폰 · 값 없음
            val deg = Math.toDegrees(atan2(abs(gx), gy).toDouble()).toFloat()    // 0 = 바로, 180 = 거꾸로
            val side = if (gx < 0f) 1 else -1
            val level = when {
                deg >= PhoneSense.UPSIDE_DEG -> Level.UPSIDE
                deg >= PhoneSense.SLIDE_DEG -> Level.SLIDE
                deg >= PhoneSense.LEAN_DEG -> Level.LEAN
                else -> Level.NONE
            }
            return Tilt(level, if (level == Level.NONE) 0 else side, deg)
        }
    }
}

/**
 * 흔들기 세기 — 중력을 저역 통과로 떼어 내고, 남은 가속도가 `SHAKE_ACCEL` 을 넘는 봉우리마다 방향을 본다.
 * 방향이 `SHAKE_WINDOW_MS` 안에 `SHAKE_TURNS` 번 바뀌면 흔들기 한 번이고, 계속 흔드는 동안은 바뀔 때마다 또 한 번.
 * 걷기·주머니 속 같은 작은 흔들림은 문턱에 안 닿는다.
 */
class ShakeDetector {
    /** 지금까지 읽은 중력 (흔들기를 떼어 내는 용, 빨리 따라감). */
    val gravity = floatArrayOf(0f, 0f, 0f)
    /** 기울기용 중력 (더 느리게 따라감 — 흔드는 동안 출렁이지 않게). */
    val slow = floatArrayOf(0f, 0f, 0f)
    private var primed = false
    private var lastDir: FloatArray? = null
    private val turns = ArrayList<Long>()
    private var peak = 0f

    fun reset() {
        primed = false
        lastDir = null
        turns.clear()
        peak = 0f
    }

    /** 값 하나. 흔들기 한 번이면 세기(1~2.5), 아니면 0. */
    fun feed(ax: Float, ay: Float, az: Float, ms: Long): Float {
        if (!primed) {
            gravity[0] = ax; gravity[1] = ay; gravity[2] = az
            slow[0] = ax; slow[1] = ay; slow[2] = az
            primed = true
            return 0f
        }
        val k = PhoneSense.GRAVITY_KEEP
        gravity[0] = k * gravity[0] + (1 - k) * ax
        gravity[1] = k * gravity[1] + (1 - k) * ay
        gravity[2] = k * gravity[2] + (1 - k) * az
        val q = PhoneSense.TILT_KEEP
        slow[0] = q * slow[0] + (1 - q) * ax
        slow[1] = q * slow[1] + (1 - q) * ay
        slow[2] = q * slow[2] + (1 - q) * az
        val lx = ax - gravity[0]
        val ly = ay - gravity[1]
        val lz = az - gravity[2]
        val mag = sqrt(lx * lx + ly * ly + lz * lz)
        while (turns.isNotEmpty() && ms - turns[0] > PhoneSense.SHAKE_WINDOW_MS) turns.removeAt(0)
        if (mag < PhoneSense.SHAKE_ACCEL) return 0f
        val dir = floatArrayOf(lx / mag, ly / mag, lz / mag)
        val prev = lastDir
        lastDir = dir
        if (prev == null) { peak = mag; return 0f }
        val dot = prev[0] * dir[0] + prev[1] * dir[1] + prev[2] * dir[2]
        if (dot >= 0f) { peak = maxOf(peak, mag); return 0f }     // 같은 쪽으로 계속 미는 중
        turns.add(ms)
        peak = maxOf(peak, mag)
        if (turns.size < PhoneSense.SHAKE_TURNS) return 0f
        val strength = (peak / PhoneSense.SHAKE_ACCEL).coerceIn(1f, PhoneSense.SHAKE_MAX)
        peak = mag
        return strength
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
