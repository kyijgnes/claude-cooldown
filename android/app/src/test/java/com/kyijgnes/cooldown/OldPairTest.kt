package com.kyijgnes.cooldown

import android.content.Intent
import android.view.View
import android.widget.TextView
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequest
import androidx.work.WorkManager
import com.kyijgnes.cooldown.work.BootReceiver
import com.kyijgnes.cooldown.work.RefreshWorker
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.util.concurrent.TimeUnit

/** PC 연결을 뺀 새 버전이 옛 버전(v0.79) 위에 깔렸을 때. 저장 이름은 옛 버전이 쓰던 그대로다. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class OldPairTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val prefs get() = ctx.getSharedPreferences("cooldown", 0)
    private val t = System.currentTimeMillis()
    private val hour = 3_600_000L

    private fun old(widget: Int) {
        prefs.edit().clear()
            .putString("url", "https://old.example").putString("key", "0".repeat(32))
            .putInt("claude_widget", widget).putBoolean("from_app", widget != 0)
            .putFloat("five_pct", 37f).putLong("five_reset", t + 2 * hour)
            .putFloat("week_pct", 62f).putLong("week_reset", t + 70 * hour)
            .putLong("updated", t - 3 * hour).putBoolean("stale", false)
            .putLong("fetched", t).putBoolean("notify", false).putBoolean("asked_notify", true)
            .commit()
    }

    @Before
    fun workManager() {
        try {   // 예약된 일은 버린다 (저장 값을 바꾸지 않게)
            WorkManager.initialize(ctx, androidx.work.Configuration.Builder().setExecutor { }.build())
        } catch (_: IllegalStateException) { /* 이미 떠 있다 */ }
    }

    private fun updated() = BootReceiver().onReceive(ctx, Intent(Intent.ACTION_MY_PACKAGE_REPLACED))

    private fun assertKept() {
        for (k in listOf("url", "key", "from_app")) assertFalse(k, prefs.contains(k))
        val s = Store.snapshot(ctx)
        assertEquals(37f, s.five.pct)
        assertEquals(t + 2 * hour, s.five.resetAt)
        assertEquals(62f, s.week.pct)
        assertEquals(t - 3 * hour, s.updatedAt)
        assertFalse("알림 끔 그대로", Store.notifyOn(ctx))
        assertTrue(Store.askedNotify(ctx))
    }

    @Test
    fun `클로드 앱에 연결된 폰은 그대로 이어진다`() {
        old(widget = 5)
        updated()
        assertKept()
        assertEquals(5, Store.widgetId(ctx))
        assertTrue(Store.linked(ctx))
        assertFalse(Store.snapshot(ctx).stale)
        assertEquals("", Store.error(ctx))
    }

    @Test
    fun `PC 로만 연결했던 폰은 값과 설정이 남고 연결 화면으로 간다`() {
        old(widget = 0)
        prefs.edit().putString("error", "PC 기록 없음").commit()
        updated()
        assertKept()
        assertFalse(Store.linked(ctx))
        assertEquals("", Store.error(ctx))
        assertEquals("마지막 값 3시간 전", Store.snapshot(ctx).ageText(t))

        val c = Robolectric.buildActivity(MainActivity::class.java).setup()
        val a = c.get()
        assertEquals(ConnectActivity::class.java.name, shadowOf(a).nextStartedActivity.component?.className)
        assertEquals(View.VISIBLE, a.findViewById<View>(R.id.gauge).visibility)
        assertEquals(View.VISIBLE, a.findViewById<View>(R.id.places).visibility)
        assertEquals(View.VISIBLE, a.findViewById<View>(R.id.unlinked).visibility)
        assertEquals(View.GONE, a.findViewById<View>(R.id.statusRow).visibility)
        assertEquals("사용량 연결 전 · 마지막 값 3시간 전", a.findViewById<TextView>(R.id.unlinkedText).text.toString())
        c.pause().resume()   // 뒤로 나와도 또 튕겨 보내지 않는다
        assertNull(shadowOf(a).nextStartedActivity)
        c.pause().destroy()

        // 못 읽어도(갱신 작업) 값은 남고, 붙이면 앞 오류가 사라진다
        Refresher.refresh(ctx)
        assertEquals("사용량 연결 필요", Store.error(ctx))
        assertKept()
        Store.setWidgetId(ctx, 7)
        assertTrue(Store.linked(ctx))
        assertEquals("", Store.error(ctx))
    }

    @Test
    fun `새로 깐 폰은 게이지 없이 연결부터`() {
        prefs.edit().clear().commit()
        val c = Robolectric.buildActivity(MainActivity::class.java).setup()
        val a = c.get()
        assertEquals(ConnectActivity::class.java.name, shadowOf(a).nextStartedActivity.component?.className)
        assertEquals(View.GONE, a.findViewById<View>(R.id.gauge).visibility)
        assertEquals(View.GONE, a.findViewById<View>(R.id.places).visibility)
        assertEquals("사용량 연결 전", a.findViewById<TextView>(R.id.unlinkedText).text.toString())
        c.pause().destroy()
    }

    @Test
    fun `네트워크를 기다리던 옛 갱신 예약이 조건 없는 것으로 바뀐다`() {
        val wm = WorkManager.getInstance(ctx)
        fun need() = wm.getWorkInfosForUniqueWork("cooldown-refresh").get().single().constraints.requiredNetworkType
        val net = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        wm.enqueueUniquePeriodicWork(
            "cooldown-refresh", ExistingPeriodicWorkPolicy.CANCEL_AND_REENQUEUE,
            PeriodicWorkRequest.Builder(RefreshWorker::class.java, 15, TimeUnit.MINUTES).setConstraints(net).build(),
        ).result.get()
        assertEquals(NetworkType.CONNECTED, need())
        RefreshWorker.schedule(ctx)
        val until = System.currentTimeMillis() + 5_000
        while (need() != NetworkType.NOT_REQUIRED && System.currentTimeMillis() < until) Thread.sleep(50)
        assertEquals(NetworkType.NOT_REQUIRED, need())
    }
}
