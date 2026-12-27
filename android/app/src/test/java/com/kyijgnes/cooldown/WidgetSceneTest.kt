package com.kyijgnes.cooldown

import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import android.appwidget.AppWidgetManager
import android.graphics.Bitmap
import android.graphics.drawable.BitmapDrawable
import android.os.Bundle
import android.os.Looper
import android.widget.ImageView
import com.kyijgnes.cooldown.play.PlayStore
import com.kyijgnes.cooldown.widget.WideWidget
import com.kyijgnes.cooldown.widget.WidgetClaudi
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class WidgetSceneTest {
    private fun px(now: Long, charging: Boolean, stage: String = "idle"): IntArray {
        val b = WidgetClaudi.bitmap(RuntimeEnvironment.getApplication(), 230, 140,
            WidgetClaudi.State(stage, 0), now, charging)
        return IntArray(230 * 140).also { b.getPixels(it, 0, 230, 0, 0, 230, 140) }
    }

    @Test
    fun `갱신마다 같은 상태 안에서 장면이 바뀐다`() {
        val t0 = 1_700_000_000_000L
        val seen = (0 until 120).map { WidgetClaudi.sceneFor(t0 + it * 60_000L, false) }.toSet()
        assertEquals("모든 장면이 나온다", WidgetClaudi.SCENES.toSet(), seen)
        assertEquals("같은 시각이면 같은 장면", WidgetClaudi.sceneFor(t0, false), WidgetClaudi.sceneFor(t0 + 5_000, false))
        assertTrue("장면이 다르면 그림도 다르다", WidgetClaudi.SCENES.map { sc ->
            val now = (0 until 400).map { t0 + it * 60_000L }.first { WidgetClaudi.sceneFor(it, false) == sc }
            px(now, false).toList()
        }.toSet().size >= 4)
    }

    @Test
    fun `충전 중이면 먹기 한 장이고 알과 찔림은 그대로다`() {
        val t0 = 1_700_000_000_000L
        for (i in 0 until 20) assertEquals(WidgetClaudi.SCENE_EAT, WidgetClaudi.sceneFor(t0 + i * 60_000L, true))
        assertTrue(!px(t0, true).contentEquals(px(t0, false)) || WidgetClaudi.sceneFor(t0, false) == WidgetClaudi.SCENE_EAT)
        for (st in listOf("egg", "poke")) assertTrue("$st 는 충전·시각과 무관",
            px(t0, true, st).contentEquals(px(t0 + 3_600_000L, false, st)))
    }

    // ---------------------------------------------------------------- 차림
    private val ctx get() = RuntimeEnvironment.getApplication()

    private fun dressed(): PlayStore {
        ctx.getSharedPreferences("play", 0).edit().clear().commit()
        WallpaperPlayTest.importPack(ctx)
        return PlayStore(ctx, WallpaperPlayTest.NAME)
    }

    @Test
    fun `입은 차림으로 서고 벗을 때가 지났으면 벗겨 적는다`() {
        val store = dressed()
        val t0 = 1_700_000_000_000L
        for (st in listOf("idle", "poke", "egg")) {
            store.setOutfit("")
            val bare = px(t0, false, st)
            store.setOutfit(WallpaperPlayTest.OUTFIT, 300.0, t0)
            assertTrue("$st 도 입는다", !bare.contentEquals(px(t0, false, st)))
        }
        store.setOutfit("")
        val later = t0 + 301_000
        val bare = px(later, false, "poke")
        store.setOutfit(WallpaperPlayTest.OUTFIT, 300.0, t0)
        assertTrue("5분이 지나면 맨몸", bare.contentEquals(px(later, false, "poke")))
        assertEquals("", store.outfit())
    }

    @Test
    fun `홈에서 갈아입으면 놓아둔 위젯도 따라 입고 그림은 1MB 안이다`() {
        val store = dressed()
        val mgr = AppWidgetManager.getInstance(ctx)
        val id = shadowOf(mgr).createWidget(WideWidget::class.java, R.layout.widget_wide)
        mgr.updateAppWidgetOptions(id, Bundle().apply {        // 4×2 로 늘린 위젯
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 400)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 240)
        })
        WidgetClaudi.tap(ctx, id)                              // 시각을 안 타는 찔린 얼굴로
        fun slot(v: Int = R.id.claudi) =
            (shadowOf(mgr).getViewFor(id).findViewById<ImageView>(v).drawable as BitmapDrawable).bitmap
        WideWidget().draw(ctx, mgr, id)
        val bare = slot().copy(Bitmap.Config.ARGB_8888, false)
        assertTrue("${slot().byteCount + slot(R.id.canvas).byteCount}", slot().byteCount + slot(R.id.canvas).byteCount < 1_000_000)
        WidgetClaudi.follow(ctx)                               // 앞 시험이 본 차림 번호를 지금 것으로
        store.setOutfit(WallpaperPlayTest.OUTFIT, 300.0)
        WidgetClaudi.follow(ctx)
        for (i in 0 until 150) {
            shadowOf(Looper.getMainLooper()).idle()
            if (!slot().sameAs(bare)) return
            Thread.sleep(20)
        }
        fail("위젯이 안 갈아입었다")
    }
}
