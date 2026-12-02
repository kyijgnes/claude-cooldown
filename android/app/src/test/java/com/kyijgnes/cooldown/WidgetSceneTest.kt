package com.kyijgnes.cooldown

import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import com.kyijgnes.cooldown.widget.WidgetClaudi
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RuntimeEnvironment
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
}
