package com.kyijgnes.cooldown.sense

import android.annotation.SuppressLint
import android.content.Context
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.provider.Settings
import android.view.HapticFeedbackConstants
import android.view.View

/**
 * 캐릭터 진동 네 가지 (2026-12-02, `docs/모바일 캐릭터 설계.md` 3-6).
 *
 * `Mascot.onHaptic` 이 무엇을 낼지(`Kind`)만 알리고, 내는 것은 그리는 쪽이 여기를 불러 한다.
 * 앱 안은 `play(view, kind)`(권한 없음), 배경화면은 뷰가 없어 `vibrate(ctx, kind)`(`VIBRATE` 권한).
 * 잠금화면·위젯에서는 부르지 않는다(부르는 쪽이 가린다).
 *
 * - 캐릭터 화면의 `진동` 스위치는 **기본 끔**(12-02 확정 결정). `enabled` 가 거짓이면 아무것도 안 낸다.
 * - 폰의 「터치 진동」 설정이 꺼져 있어도 안 낸다(`systemOn`).
 */
object Haptic {
    /** 톡 아주 짧게 · 두 번 톡/콤보 단 짧게 · 벽에 쿵/꽈당 묵직하게 · 기절 두 번. */
    enum class Kind { TICK, CLICK, HEAVY, DOUBLE }

    private const val PREFS = "sense"
    private const val K_ON = "haptic"

    /** 「진동」 스위치 (기본 끔). */
    fun enabled(ctx: Context): Boolean =
        ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(K_ON, false)

    fun setEnabled(ctx: Context, on: Boolean) {
        ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean(K_ON, on).apply()
    }

    /** 폰의 「터치 진동」 설정. 읽을 수 없으면 켜진 것으로 본다. */
    @Suppress("DEPRECATION")
    fun systemOn(ctx: Context): Boolean = try {
        Settings.System.getInt(ctx.contentResolver, Settings.System.HAPTIC_FEEDBACK_ENABLED, 1) != 0
    } catch (e: Exception) {
        true
    }

    /** 낼지 말지 — 스위치와 폰 설정을 둘 다 본다. */
    fun allowed(ctx: Context): Boolean = enabled(ctx) && systemOn(ctx)

    /** 앱 안(뷰가 있는 곳). 낸 것이면 참. */
    fun play(view: View, kind: Kind): Boolean {
        if (!allowed(view.context)) return false
        return view.performHapticFeedback(constantOf(kind))
    }

    /**
     * 배경화면(뷰가 없는 곳). `VIBRATE` 권한이 없거나 진동기가 없으면 조용히 넘어간다. 낸 것이면 참.
     * 권한 줄은 매니페스트 담당(UI 덩어리 A)이 넣는다. 그전에는 `SecurityException` 으로 조용히 빠진다.
     */
    @SuppressLint("MissingPermission")
    fun vibrate(ctx: Context, kind: Kind): Boolean {
        if (!allowed(ctx)) return false
        val v = vibrator(ctx) ?: return false
        if (!v.hasVibrator()) return false
        return try {
            v.vibrate(effectOf(kind))
            true
        } catch (e: SecurityException) {
            false
        }
    }

    fun constantOf(kind: Kind): Int = when (kind) {
        Kind.TICK -> HapticFeedbackConstants.CLOCK_TICK
        Kind.CLICK -> HapticFeedbackConstants.VIRTUAL_KEY
        Kind.HEAVY -> HapticFeedbackConstants.LONG_PRESS
        Kind.DOUBLE -> if (Build.VERSION.SDK_INT >= 30) HapticFeedbackConstants.REJECT else HapticFeedbackConstants.LONG_PRESS
    }

    private fun effectOf(kind: Kind): VibrationEffect {
        if (Build.VERSION.SDK_INT >= 29) {
            return VibrationEffect.createPredefined(when (kind) {
                Kind.TICK -> VibrationEffect.EFFECT_TICK
                Kind.CLICK -> VibrationEffect.EFFECT_CLICK
                Kind.HEAVY -> VibrationEffect.EFFECT_HEAVY_CLICK
                Kind.DOUBLE -> VibrationEffect.EFFECT_DOUBLE_CLICK
            })
        }
        return when (kind) {
            Kind.TICK -> VibrationEffect.createOneShot(8, 60)
            Kind.CLICK -> VibrationEffect.createOneShot(15, 120)
            Kind.HEAVY -> VibrationEffect.createOneShot(30, 255)
            Kind.DOUBLE -> VibrationEffect.createWaveform(longArrayOf(0, 20, 80, 20), intArrayOf(0, 200, 0, 200), -1)
        }
    }

    private fun vibrator(ctx: Context): Vibrator? = try {
        if (Build.VERSION.SDK_INT >= 31) {
            (ctx.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as? VibratorManager)?.defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            ctx.getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
        }
    } catch (e: Exception) {
        null
    }
}
