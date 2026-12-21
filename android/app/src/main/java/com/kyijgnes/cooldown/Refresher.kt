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
     * 클로드 앱 위젯이 먼저다(서버가 필요 없다). 거기서 못 읽었는데 PC 도 연결돼 있으면 릴레이에 묻는다.
     * `press` 는 사람이 새로고침을 눌렀다는 뜻이다. 클로드 앱에 새 값을 받으라고 시킨다.
     */
    fun refresh(ctx: Context, press: Boolean = false): Boolean {
        val app = ctx.applicationContext
        if (!Store.linked(app)) {
            Store.saveError(app, "사용량 연결 필요")
            renderAll(app)
            return false
        }
        var got = if (Store.widgetId(app) != 0) ClaudeWidget.read(app, press) else null
        if (got !is Relay.Result.Ok && Store.paired(app)) {
            val relay = Relay.fetch(Store.url(app), Store.key(app))
            // 둘 다 안 되면 먼저 보던 쪽(클로드 앱)의 까닭을 보여 준다
            if (got == null || relay is Relay.Result.Ok) got = relay
        }
        // 어디서 받았나. 화면에는 안 적히므로 로그에 남긴다 (값·키는 적지 않는다)
        Log.i(TAG, when (val r = got) {
            is Relay.Result.Ok -> if (r.snapshot.fromApp) "클로드 앱에서 받음" else "PC 에서 받음"
            is Relay.Result.Err -> "못 받음: ${r.text}"
            null -> "받을 길 없음"
        })
        val ok = when (val r = got!!) {
            is Relay.Result.Ok -> {
                Store.save(app, r.snapshot)
                true
            }
            is Relay.Result.Err -> {
                // 값은 지우지 않는다 — 잠깐 안 될 때마다 숫자가 사라지면 정작 궁금한 걸 못 본다
                Store.saveError(app, r.text)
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
