package com.kyijgnes.cooldown

import android.app.Activity
import android.appwidget.AppWidgetHost
import android.appwidget.AppWidgetHostView
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.util.SizeF
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * 클로드 앱의 「사용량」 위젯을 우리 앱이 하나 품고, 거기 적힌 **글자**를 읽는다.
 * 값을 받는 길은 이것 하나다. 사람이 시스템 허락 창에서 한 번 허용한다.
 *
 * - 화면에 띄우지 않는다. 뷰를 만들어 글자(TalkBack 설명)만 모으고 버린다.
 * - 새 값은 클로드 앱이 30분쯤마다 스스로 받는다. 그것보다 오래됐거나 사람이 새로고침을 누르면
 *   위젯의 **새로고침 단추**를 대신 누른다. 누르는 간격은 [MIN_PRESS_MS] 아래로 내려가지 않는다(사람이 누른 때는 예외).
 * - 토큰·계정에는 손대지 않는다(폰이 직접 조회하면 PC 로그인이 풀린다. docs/로그인.md).
 */
object ClaudeWidget {
    private const val TAG = "cooldown-claude"
    private const val HOST_ID = 7
    private const val PKG = "com.anthropic.claude"
    private val PROVIDER = ComponentName(PKG, "$PKG.widget.usage.UsageWidgetReceiver")

    /** 이 크기면 세션·주간이 줄로 다 나온다 (dp). 작으면 링만 나온다. */
    private const val SIZE_DP = 360

    private const val MIN_PRESS_MS = 5L * 60_000
    private const val OLD_MS = 40L * 60_000
    private const val WAIT_MS = 20_000L

    private val main = Handler(Looper.getMainLooper())

    // ---------------------------------------------------------------- 연결

    /** 이 폰의 클로드 앱에 사용량 위젯이 있나. */
    fun available(ctx: Context): Boolean = try {
        AppWidgetManager.getInstance(ctx).installedProviders.any { it.provider == PROVIDER }
    } catch (e: Exception) {
        false
    }

    /** 클로드 앱이 깔려 있나 (위젯이 없는 옛 버전이어도 true). */
    fun installed(ctx: Context): Boolean = try {
        ctx.packageManager.getPackageInfo(PKG, 0)
        true
    } catch (e: Exception) {
        false
    }

    /** 플레이스토어의 클로드 앱 화면 (설치·업데이트). */
    fun openStore(a: Activity) {
        try {
            a.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=$PKG")))
        } catch (e: Exception) {   // 플레이스토어가 없는 기기
            a.startActivity(
                Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=$PKG")),
            )
        }
    }

    /**
     * 위젯 하나를 달라고 한다. 이미 허락받았으면 바로 붙이고 true,
     * 아니면 시스템 허락 창을 띄우고 false (답은 `onActivityResult` 의 [finishLink] 로).
     */
    fun link(a: Activity, request: Int): Boolean {
        val id = AppWidgetHost(a.applicationContext, HOST_ID).allocateAppWidgetId()
        if (AppWidgetManager.getInstance(a).bindAppWidgetIdIfAllowed(id, PROVIDER)) {
            accept(a, id)
            return true
        }
        a.startActivityForResult(
            Intent(AppWidgetManager.ACTION_APPWIDGET_BIND)
                .putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id)
                .putExtra(AppWidgetManager.EXTRA_APPWIDGET_PROVIDER, PROVIDER),
            request,
        )
        pending = id
        return false
    }

    /** 허락 창에서 돌아왔다. 허용했으면 true. */
    fun finishLink(ctx: Context, ok: Boolean): Boolean {
        val id = pending
        pending = 0
        if (id == 0) return false
        if (!ok) {
            AppWidgetHost(ctx.applicationContext, HOST_ID).deleteAppWidgetId(id)
            return false
        }
        accept(ctx, id)
        return true
    }

    /** 허락 창이 떠 있는 동안의 위젯 번호. 화면을 돌려 다시 만들어져도 남게 여기 둔다. */
    private var pending = 0

    private fun accept(ctx: Context, id: Int) {
        val old = Store.widgetId(ctx)
        if (old != 0 && old != id) AppWidgetHost(ctx.applicationContext, HOST_ID).deleteAppWidgetId(old)
        Store.setWidgetId(ctx, id)
        val px = SIZE_DP
        AppWidgetManager.getInstance(ctx).updateAppWidgetOptions(id, Bundle().apply {
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, px)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, px)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, px)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, px)
            if (Build.VERSION.SDK_INT >= 31) {
                putParcelableArrayList(
                    AppWidgetManager.OPTION_APPWIDGET_SIZES, arrayListOf(SizeF(px.toFloat(), px.toFloat())),
                )
            }
        })
    }

    // ---------------------------------------------------------------- 읽기

    /** 위젯을 읽는다. **블로킹**이라 백그라운드 스레드에서 부른다. `press` = 사람이 새로고침을 눌렀다. */
    @Synchronized
    fun read(ctx: Context, press: Boolean): Reading {
        val app = ctx.applicationContext
        val id = Store.widgetId(app)
        val info = AppWidgetManager.getInstance(app).getAppWidgetInfo(id)
        if (info == null || info.provider != PROVIDER) return Reading.Err("클로드 앱 연결 필요")
        val prev = Store.snapshot(app)
        val host = AppWidgetHost(app, HOST_ID)
        try {
            val view = onMain {
                host.startListening()
                host.createView(app, id, info)
            } ?: return Reading.Err("위젯 읽기 실패")
            val first = onMain { linesOf(view) } ?: emptyList()
            var got = UsageText.parse(first, System.currentTimeMillis(), prev)
            if (!shouldPress(app, got, press, prev)) return got

            val pressed = onMain { pressRefresh(view) } ?: false
            // 갓 붙인 위젯은 클로드 앱이 그려 줄 때까지 비어 있다. 그때는 단추가 없어도 기다린다
            if (!pressed && got is Reading.Ok) return got
            val until = System.currentTimeMillis() + WAIT_MS
            var again = pressed
            var busy = false
            while (System.currentTimeMillis() < until) {
                Thread.sleep(500)
                val lines = onMain { linesOf(view) } ?: continue
                if (UsageText.refreshing(lines)) {
                    busy = true
                    continue
                }
                if (!again) again = onMain { pressRefresh(view) } ?: false
                if (lines == first && !busy) continue
                got = UsageText.parse(lines, System.currentTimeMillis(), prev)
                if (got is Reading.Ok) break
            }
            return got
        } catch (e: Exception) {
            Log.w(TAG, "위젯을 못 읽음", e)
            return Reading.Err("위젯 읽기 실패")
        } finally {
            onMain { host.stopListening() }
        }
    }

    private fun shouldPress(ctx: Context, got: Reading, press: Boolean, prev: Snapshot): Boolean {
        // 인터넷이 끊겨 있으면 클로드 앱도 새 값을 못 받는다. 저절로 눌러 20초씩 기다리지 않는다
        if (!press && !online(ctx)) return false
        if (press || got !is Reading.Ok) return true
        val now = System.currentTimeMillis()
        val age = now - got.snapshot.updatedAt
        if (age < MIN_PRESS_MS) return false
        // 그사이 한도가 풀렸으면 새 창의 값을 받으러 간다
        val ended = prev.limits.any { l -> l.endsBy?.let { it in got.snapshot.updatedAt..now } == true }
        return ended || age >= OLD_MS
    }

    internal fun online(ctx: Context): Boolean =
        ctx.getSystemService(ConnectivityManager::class.java)?.activeNetwork != null

    /** 앱을 열 때 눌러도 되나: 값이 [MIN_PRESS_MS] 보다 오래됐을 때만. */
    fun oldEnough(ctx: Context): Boolean =
        System.currentTimeMillis() - Store.snapshot(ctx).updatedAt >= MIN_PRESS_MS

    private fun <T : Any> onMain(block: () -> T?): T? {
        var out: T? = null
        val done = CountDownLatch(1)
        main.post {
            try {
                out = block()
            } catch (e: Exception) {
                Log.w(TAG, "위젯 뷰 오류", e)
            } finally {
                done.countDown()
            }
        }
        done.await(10, TimeUnit.SECONDS)
        return out
    }

    /** 뷰를 한 번 재서(12+ 는 크기에 맞는 모양을 이때 고른다) 글자를 위에서 아래로 모은다. */
    private fun linesOf(view: AppWidgetHostView): List<String> {
        val px = (SIZE_DP * view.resources.displayMetrics.density).toInt()
        val spec = View.MeasureSpec.makeMeasureSpec(px, View.MeasureSpec.EXACTLY)
        view.measure(spec, spec)
        view.layout(0, 0, px, px)
        val out = ArrayList<String>()
        fun walk(v: View) {
            v.contentDescription?.let { out += it.toString() }
            if (v is TextView) out += v.text.toString()
            if (v is ViewGroup) for (i in 0 until v.childCount) walk(v.getChildAt(i))
        }
        walk(view)
        return out
    }

    /**
     * 새로고침 단추를 누른다. 단추는 `새로고침, 오후 2:20 업데이트됨` 이라고 적힌 뷰이거나 그 부모다.
     * ★ 위젯 전체에도 누르기가 걸려 있는데 그건 **클로드 앱을 띄운다.** 넓은 뷰는 절대 누르지 않는다.
     */
    private fun pressRefresh(root: View): Boolean {
        var v: View? = find(root) { UsageText.isRefresh(it.contentDescription) } ?: return false
        while (v != null && v !== root) {
            if (v.width * 2 > root.width && v.height * 4 > root.height) return false
            if (v.hasOnClickListeners()) return v.performClick()
            // 누르는 판이 형제로 얹혀 있을 수도 있다
            (v as? ViewGroup)?.let { g ->
                find(g) { it.hasOnClickListeners() }?.let { return it.performClick() }
            }
            v = v.parent as? View
        }
        return false
    }

    private fun find(v: View, hit: (View) -> Boolean): View? {
        if (hit(v)) return v
        if (v is ViewGroup) for (i in 0 until v.childCount) find(v.getChildAt(i), hit)?.let { return it }
        return null
    }
}
