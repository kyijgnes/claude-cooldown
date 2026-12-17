package com.kyijgnes.cooldown

import com.kyijgnes.cooldown.dino.Art
import com.kyijgnes.cooldown.dino.DinoGame
import com.kyijgnes.cooldown.dino.DinoSpec as S
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 공룡 점프 단계(12-18, PC `pc/tests/test_dino_stages.py` 와 같은 것): 점수에 따라 그림만 바뀌고
 * 판정 칸은 선인장·새 그대로, 이미 나온 장애물은 나올 때 단계 그림을 쓴다. 2600점마다 사막부터 다시.
 */
class DinoStageTest {

    @Test
    fun `점수마다 단계가 바뀌고 2600점에 처음으로`() {
        val want = mapOf(0 to 0, 249 to 0, 250 to 1, 599 to 1, 600 to 2, 1000 to 3, 1500 to 4, 2000 to 5,
            2599 to 5, 2600 to 0, 2850 to 1, 4600 to 5, 5200 to 0)
        for ((score, stage) in want) assertEquals("$score 점", stage, S.stageOf(score))
        assertEquals(listOf("desert", "forest", "snow", "cave", "sea", "space"), S.STAGES.map { it.key })
    }

    @Test
    fun `단계 그림은 선인장·새 틀과 크기가 같다`() {
        val smallW = Art.width(S.CACTUS_S); val smallH = Art.height(S.CACTUS_S)
        for (st in S.STAGES) {
            for (lk in st.small) {
                assertEquals(st.key, smallW, Art.width(lk.frames[0]))
                assertEquals(st.key, smallH, Art.height(lk.frames[0]))
            }
            assertEquals(st.key, Art.width(S.CACTUS_L), Art.width(st.big.frames[0]))
            assertEquals(st.key, Art.height(S.CACTUS_L), Art.height(st.big.frames[0]))
            assertEquals(2, st.fly.frames.size)
            for (f in st.fly.frames) {
                assertEquals(st.key, Art.width(S.BIRD[0]), Art.width(f))
                assertEquals(st.key, Art.height(S.BIRD[0]), Art.height(f))
            }
            assertEquals(st.key, S.TILE, st.land[0].size)
            assertEquals(st.key, S.TILE, st.land[1].size)
        }
        // 판정 틀은 그대로
        assertSame(S.CACTUS_S, S.KINDS.getValue("cactus").art[0])
        assertSame(S.CACTUS_L, S.KINDS.getValue("cactus_big").art[0])
        assertSame(S.BIRD, S.KINDS.getValue("bird").art)
    }

    @Test
    fun `장애물은 나올 때 단계 그림을 끝까지 쓰고 판정은 선인장 칸`() {
        val g = DinoGame(seed = 2L, touch = true)
        g.pressJump(); g.releaseJump()
        while (g.obstacles.isEmpty()) g.step()
        val first = g.obstacles[0]
        assertEquals(0, first.stage)
        g.setForPreview(score = 250)
        g.step()
        assertEquals(1, g.stage)
        assertEquals(0, g.stageFrom)
        assertEquals(g.w, g.stageEdge, 0.001f)
        assertEquals(0f, g.stageMix, 0.001f)
        repeat(S.STAGE_FADE / 2) { g.step() }             // 첫 장애물이 공룡에 닿기 전 (약 90 걸음 뒤)
        assertEquals("run", g.state)
        assertEquals(0.5f, g.stageMix, 0.001f)
        assertTrue("새 땅이 달리는 속도로 들어온다", g.stageEdge < g.w - g.speed * 40)
        var k = 0
        while (g.obstacles.size < 2 && k++ < 200) g.step()
        val second = g.obstacles.last()
        assertTrue("새 땅 위에서 나온다", second.x >= g.stageEdge)
        assertEquals(1, second.stage)
        assertEquals("먼저 나온 것은 사막 그림 그대로", 0, first.stage)
        // 판정은 늘 선인장·새 칸, 보이는 그림은 단계 그림
        for (ob in listOf(first, second)) {
            assertSame(S.KINDS.getValue(ob.kind).art[ob.frame % S.KINDS.getValue(ob.kind).art.size], ob.art())
            assertArrayEquals(ob.look().frames[ob.frame % ob.look().frames.size], ob.lookArt())
        }
    }

    @Test
    fun `2600점에 사막으로 돌아온다`() {
        val g = DinoGame(seed = 1L)
        g.pressJump(); g.releaseJump()
        g.setForPreview(score = 2100)
        g.step()
        assertEquals(5, g.stage)
        g.setForPreview(score = 2600)
        g.step()
        assertEquals(0, g.stage)
        assertEquals(5, g.stageFrom)
    }
}
