package com.kyijgnes.cooldown

import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.util.Log
import com.kyijgnes.cooldown.notify.NotifyController
import com.kyijgnes.cooldown.widget.SmallWidget
import com.kyijgnes.cooldown.widget.WideWidget
import com.kyijgnes.cooldown.work.ResetAlarm

/**
 * 값을 가져오고, 모든 화면(홈 위젯·상태바 알림·라이브 배경화면)을 한 번에 다시 그린다.
 * 화면을 새로 만들면 여기 `renderAll` 에만 한 줄 더한다.
 */
object Refresher {
    private const val TAG = "cooldown-refresh"

    /**
     * 값을 받아 온다. **블로킹**이라 반드시 백그라운드 스레드에서 부를 것.
     *
     * 길은 폰의 클로드 앱 위젯 하나다(`ClaudeWidget`).
     * `press` 는 사람이 새로고침을 눌렀다는 뜻이다. 클로드 앱에 새 값을 받으라고 시킨다.
     * `quiet` 는 못 받아도 오류를 남기지 않는다(캐릭터를 누른 새로고침, `PetRefresh`).
     */
    fun refresh(ctx: Context, press: Boolean = false, quiet: Boolean = false): Boolean {
        if (!press) return load(ctx.applicationContext, press, quiet)
        pressing = true
        try {
            return load(ctx.applicationContext, press, quiet)
        } finally {
            Store.setPressedAt(ctx, System.currentTimeMillis())
            pressing = false
        }
    }

    /** 사람이 시킨 새로고침이 도는 중. */
    @Volatile var pressing = false
        private set

    private fun load(app: Context, press: Boolean, quiet: Boolean): Boolean {
        if (!Store.linked(app)) {
            if (!quiet) Store.saveError(app, "사용량 연결 필요")
            renderAll(app)
            return false
        }
        val ok = when (val r = ClaudeWidget.read(app, press)) {
            is Reading.Ok -> {
                Store.save(app, r.snapshot)
                true
            }
            is Reading.Err -> {
                Log.i(TAG, "못 받음: ${r.text}")
                // 값은 지우지 않는다. 잠깐 안 될 때마다 숫자가 사라지면 정작 궁금한 걸 못 본다
                if (!quiet) Store.saveError(app, r.text)
                false
            }
        }
        renderAll(app)
        ResetAlarm.schedule(app)
        return ok
    }

    /**
     * 저장된 값으로만 다시 그린다 (네트워크 없음). 초기화 시각이 지났을 때도 이걸 부른다.
     * 라이브 배경화면은 여기 없다 — 보이는 동안 스스로 매 프레임 다시 그린다.
     */
    fun renderAll(ctx: Context) {
        val app = ctx.applicationContext
        updateWidgets(app)
        NotifyController.update(app)
    }

    private fun updateWidgets(ctx: Context) {
        val mgr = AppWidgetManager.getInstance(ctx) ?: return
        for (cls in listOf(SmallWidget::class.java, WideWidget::class.java)) {
            val ids = try {
                mgr.getAppWidgetIds(ComponentName(ctx, cls))
            } catch (e: Exception) {
                continue
            }
            if (ids.isEmpty()) continue
            val provider = cls.getDeclaredConstructor().newInstance()
            ids.forEach { provider.draw(ctx, mgr, it) }
        }
    }
}
