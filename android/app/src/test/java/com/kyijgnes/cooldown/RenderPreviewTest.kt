package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import com.kyijgnes.cooldown.wallpaper.Mascot
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * 폰 없이 화면 그림을 PNG 로 뽑는다 — `gradlew testDebugUnitTest` 후
 * `app/build/미리보기/` 를 열어 보면 된다. 값 규칙(초기화 보정)도 여기서 확인한다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class RenderPreviewTest {

    private val out = File("build/미리보기").apply { mkdirs() }
    private val now = 1_753_800_000_000L  // 고정 시각 — 그림이 매번 같게
    private val W = 1080f                 // FHD+ 세로 (배경화면 그림 기준)
    private val H = 2340f

    private fun snap(five: Float?, week: Float?, stale: Boolean = false) = Snapshot(
        five = Limit("5시간", five, now + 2 * 3600_000L + 7 * 60_000L),
        week = Limit("주간", week, now + 3 * 86_400_000L + 4 * 3600_000L),
        updatedAt = now - 60_000L,
        stale = stale,
    )

    private fun save(bmp: Bitmap, name: String) {
        File(out, name).outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    /** 꾸미기 값 한 벌로 배경화면 한 장. 테스트엔 사진이 없어 바탕색 위에 미터기만 뜬다. */
    private fun wallpaper(
        ctx: android.content.Context, name: String,
        look: Look.Values = Look.DEFAULT, at: Long = now,
        mascot: Mascot = Mascot(),
    ) {
        val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        WallpaperArt.render(ctx, Canvas(bmp), snap(37f, 62f), at, look, mascot)
        save(bmp, "$name.png")
    }

    /**
     * 클로디가 **딴짓·기절처럼 어쩌다 나오는 장면**에 있을 때의 그림.
     * 그냥 렌더하면 늘 가만히 서 있는 한 장만 나와서, 장면을 세우고 몇 프레임 굴려 잡는다.
     */
    private fun claudi(ctx: android.content.Context, name: String, pose: String, frames: Int) {
        val m = Mascot()
        m.poseForPreview(pose)
        val u = WallpaperArt.mascotCell(W)
        repeat(frames) { m.step(Look.DEFAULT.mascotX * W, Look.DEFAULT.mascotY * H, u, W, H) }
        wallpaper(ctx, name, mascot = m)
    }

    @Test
    fun `위젯과 배경화면 그림을 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()

        // 넓은 위젯 — 보통 / 최악(100%·긴 글자) / 값 없음.
        // ★ 홈 위젯은 **판 없이(card=false)** 배경화면 위에 바로 얹힌다 — 실제와 같게 그린다.
        //   글자에 바탕색 후광이 둘러져 있는지 그림으로 확인할 것(어두운 배경화면 대비).
        save(GaugeRenderer.wide(ctx, 1080, 300, snap(37f, 62f), now, card = false), "넓은위젯_보통.png")
        save(GaugeRenderer.wide(ctx, 1080, 300, snap(100f, 100f), now, card = false), "넓은위젯_가득.png")
        save(GaugeRenderer.wide(ctx, 1080, 300, snap(null, null), now, card = false), "넓은위젯_값없음.png")
        save(
            GaugeRenderer.wide(ctx, 720, 260, snap(37f, 62f, stale = true), now, card = false),
            "넓은위젯_오래된값.png",
        )
        // 앱 화면은 판을 깐 쪽을 쓴다
        save(GaugeRenderer.wide(ctx, 1080, 300, snap(37f, 62f), now), "앱화면_게이지.png")

        // 작은 위젯
        save(GaugeRenderer.small(ctx, 300, snap(37f, 62f), now, card = false), "작은위젯.png")
        save(GaugeRenderer.small(ctx, 300, snap(93f, 12f), now, card = false), "작은위젯_임박.png")

        // 상태바 아이콘 (실제로는 24dp 로 줄어든다)
        save(GaugeRenderer.statusIcon(7f), "상태바_7.png")
        save(GaugeRenderer.statusIcon(47f), "상태바_47.png")
        save(GaugeRenderer.statusIcon(100f), "상태바_100.png")
        save(GaugeRenderer.statusIcon(null), "상태바_값없음.png")

        // 라이브 배경화면 (FHD+ 세로) — 클로디가 있는 판과 없는 판 (클로디는 눌러서 논다)
        wallpaper(ctx, "배경화면")
        wallpaper(ctx, "배경화면_클로디없음", look = Look.DEFAULT.copy(mascot = false))

        // 클로디가 어쩌다 하는 것들 — 오래 안 건드리면 나오는 딴짓과 기절.
        // 데스크탑 위젯과 같은 장면이라, 여기 그림으로 **폰에서도 같은 친구인지** 본다.
        claudi(ctx, "클로디_노트북", "type", 8)      // 옆으로 돌아앉아 두드린다
        claudi(ctx, "클로디_낮잠", "nap", 45)         // 눈 감고 z 를 띄운다
        claudi(ctx, "클로디_공놀이", "ball", 9)       // 공이 손을 떠나 있는 순간
        claudi(ctx, "클로디_기절", "faint", 6)        // X_X + 별이 뱅뱅
        claudi(ctx, "클로디_자리비움", "away", 1)     // 화면 아래로 내려가는 중
        // 완주 축하 — 크래커를 들고 쏘는 중(날아가는 알 + 터진 것이 같이 보이는 즈음)
        claudi(ctx, "클로디_축하", "party", 26)
        claudi(ctx, "클로디_공룡", "dino", 3)          // 판 속에 들어가 있는 채 (앱 첫 화면에서는 숨는다)
        claudi(ctx, "클로디_공룡알", "egg", 3)        // 기절에서 깨어나 굴러 나온 알 — 금 하나
        claudi(ctx, "클로디_알깨짐", "hatch", 2)      // 뚜껑이 튀고 작은 공룡이 올라온다

        // 홈 화면에서 알을 깨면 — 미터기 자리가 판이 된다 (클로디는 판 속에, 미터기는 안 그린다)
        val home = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        WallpaperArt.render(ctx, Canvas(home), snap(37f, 62f), now, Look.DEFAULT, null, meter = false)
        val play = com.kyijgnes.cooldown.dino.DinoBoard(ctx, 312, seed = 3L)
        play.game.pressJump(); play.game.releaseJump()
        repeat(900) { if (play.game.state == "run") { dinoBot(play.game); play.game.step() } }
        play.paint(Canvas(home), WallpaperArt.boardTop(W, H, Look.DEFAULT, snap(37f, 62f), play.heightFor(W)), W)
        save(home, "배경화면_공룡점프.png")

        // 꾸미기 — 고를 수 있는 것들을 한 장씩 (CustomizeActivity 의 선택지와 같은 순서)
        wallpaper(ctx, "꾸미기_링", look = Look.DEFAULT.copy(meter = Look.RINGS))
        wallpaper(ctx, "꾸미기_숫자만", look = Look.DEFAULT.copy(meter = Look.NUMBERS))
        wallpaper(ctx, "꾸미기_미터기없음", look = Look.DEFAULT.copy(meter = Look.NONE))
        wallpaper(ctx, "꾸미기_글씨뒤판", look = Look.DEFAULT.withPlate(true))
        wallpaper(
            ctx, "꾸미기_크게_위로",
            look = Look.DEFAULT.copy(meterSize = Look.METER_MAX)
                .withMeterPos(0.5f, 0.28f).withBg(0.5f, 0.7f),
        )
        wallpaper(
            ctx, "꾸미기_작게_구석",
            // 화면 밖으로 못 나간다 — 모서리에 붙는다
            look = Look.DEFAULT.copy(meter = Look.NUMBERS, meterSize = Look.METER_MIN).withMeterPos(0f, 1f),
        )
        // 사진을 못 읽으면(안 골랐거나 지웠거나) 밋밋한 바탕색으로 내려간다
        wallpaper(ctx, "꾸미기_사진못읽음", look = Look.DEFAULT.copy(photo = "content://없는것/1"))

        // 앱 아이콘 — 런처가 달라는 크기가 제각각이라 두 크기로 뽑아 비율을 확인한다
        for (size in listOf(432, 144)) {
            ctx.getDrawable(R.mipmap.ic_launcher)?.let { icon ->
                val ic = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
                icon.setBounds(0, 0, size, size)
                icon.draw(Canvas(ic))
                save(ic, "앱아이콘_$size.png")
            }
        }

        // 어둡게
        RuntimeEnvironment.setQualifiers("+night")
        val dark = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        WallpaperArt.render(
            RuntimeEnvironment.getApplication(), Canvas(dark), snap(37f, 62f), now, Look.DEFAULT,
        )
        save(dark, "배경화면_어둡게.png")
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /**
     * **위젯 고르는 화면에 뜨는 그림**(`previewLayout`)을 폰 없이 본다.
     * 실제 위젯 레이아웃은 런타임에 채우는 빈 ImageView 라 그대로 걸면 빈 칸이 된다 —
     * 그래서 미리보기 전용 레이아웃을 따로 두고, 여기서 비어 보이지 않는지 확인한다.
     */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `위젯 고르는 화면 그림을 남긴다`() {
        for ((layout, w, h, name) in listOf(
            Quad(R.layout.widget_preview_wide, 900, 240, "위젯미리보기_넓은"),
            Quad(R.layout.widget_preview_small, 240, 240, "위젯미리보기_작은"),
        )) {
            val ctx = RuntimeEnvironment.getApplication()
            val view = android.view.LayoutInflater.from(ctx).inflate(layout, null)
            view.measure(
                View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY),
            )
            view.layout(0, 0, w, h)
            val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
            view.draw(Canvas(bmp))
            save(bmp, "$name.png")
        }
    }

    private data class Quad(val layout: Int, val w: Int, val h: Int, val name: String)

    /**
     * ★ **위젯 그림은 1MB 를 넘으면 안 된다** — RemoteViews 로 못 넘겨 위젯이 통째로
     * 빈 칸이 된다(4×1 을 4×2 로 늘렸을 때 실제로 미터기가 사라졌다).
     * 4×2·5×3 처럼 큰 칸에서도 총량이 줄어드는지 여기서 지킨다.
     */
    @Test
    fun `위젯 그림이 넘길 수 있는 크기를 안 넘는다`() {
        val ctx = RuntimeEnvironment.getApplication()
        val limit = 1_000_000  // RemoteViews 한 번에 넘길 수 있는 양 (바이트)
        for ((wDp, hDp) in listOf(320 to 70, 320 to 150, 320 to 300, 400 to 400)) {
            val w = (wDp * 3f).toInt()   // xxhdpi 기준
            val h = (hDp * 3f).toInt()
            val k = kotlin.math.sqrt(w.toLong() * h / 230_000.0).coerceAtLeast(1.0)
            val bmp = GaugeRenderer.wide(
                ctx, (w / k).toInt(),
                minOf((h / k).toInt(), ((w / k) * 0.30f).toInt()).coerceAtLeast(60),
                snap(37f, 62f), now, card = false,
            )
            assert(bmp.byteCount < limit) { "${wDp}x$hDp → ${bmp.byteCount} 바이트" }
        }
    }

    /**
     * 클로디와 노는 규칙(데스크탑과 같은 것) — **박자를 맞히면 단이 오르고 안 지치지만,
     * 마구 두드리면 콤보가 아니라 기절에 먼저 닿는다.** 둘 중 하나만 어긋나도 놀이가 무너진다.
     */
    @Test
    fun `박자를 맞히면 단이 오르고 마구 두드리면 뻗는다`() {
        val u = WallpaperArt.mascotCell(W)
        val cx = Look.DEFAULT.mascotX * W
        val cy = Look.DEFAULT.mascotY * H

        // 통통 튀다 바닥에 멎는 박자(약 14프레임 = 0.47초)에 맞춰 — 13번 맞히면 5단·폭죽.
        // 첫 한 방은 제자리에서 치는 것이라 박자로 안 쳐 주므로 몇 번 넉넉히 둔다.
        val onBeat = Mascot()
        var sawTier = 0
        var sawFinale = false
        repeat(16) {
            onBeat.press()
            onBeat.release()
            repeat(14) { onBeat.step(cx, cy, u, W, H) }
            sawTier = maxOf(sawTier, onBeat.debug().combo)
            sawFinale = sawFinale || onBeat.debug().finale
        }
        assertEquals(5, sawTier)
        assertTrue("완주하면 축하 폭죽이 터져야 한다", sawFinale)
        assertFalse("박자대로 놀면 안 지친다", onBeat.debug().fainted)

        // 마구 두드리기 — 2초 안에 뻗는다
        val mash = Mascot()
        var fainted = false
        repeat(30) {
            mash.press()
            mash.release()
            repeat(2) { mash.step(cx, cy, u, W, H) }
            fainted = fainted || mash.debug().fainted
        }
        assertTrue("마구 두드리면 기절한다", fainted)
    }

    /**
     * 공룡 점프 판 — 기다림 / 달리는 중 / 부딪힘, 밝게·어둡게. **앱 첫 화면의 게이지 자리 크기**
     * (FHD 너비 1080 − 좌우 여백, 높이 = 게이지)로 그린다. PC(`cooldown_dino_view.py shot`)와 눈으로 대조.
     */
    @Test
    fun `공룡 점프 판 그림을 남긴다`() {
        for (theme in listOf("밝게", "어둡게")) {
            RuntimeEnvironment.setQualifiers(if (theme == "어둡게") "+night" else "+notnight")
            val ctx = RuntimeEnvironment.getApplication()
            for (scene in listOf("기다림", "달리기", "부딪힘")) {
                val view = com.kyijgnes.cooldown.dino.DinoView(ctx, best = 312, seed = 3L)
                view.layout(0, 0, 960, 307)
                val g = view.game
                if (scene != "기다림") {
                    g.pressJump(); g.releaseJump()
                    repeat(if (scene == "달리기") 1500 else 700) { if (g.state == "run") { dinoBot(g); g.step() } }
                    if (scene == "부딪힘") g.crashForPreview()
                }
                val bmp = Bitmap.createBitmap(960, 307, Bitmap.Config.ARGB_8888)
                view.paint(Canvas(bmp))
                save(bmp, "공룡점프_${scene}_$theme.png")
            }
        }
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /**
     * 공룡 점프 11-11 더한 것: 밤 드는 중(반쯤 섞임). 보호막·날개는 v0.71 에서 뺐다.
     * PC `cooldown_dino_view.py shot` 과 눈으로 대조.
     */
    @Test
    fun `공룡 점프 밤 드는 중 그림을 남긴다`() {
        val S = com.kyijgnes.cooldown.dino.DinoSpec
        for (theme in listOf("밝게", "어둡게")) {
            RuntimeEnvironment.setQualifiers(if (theme == "어둡게") "+night" else "+notnight")
            val ctx = RuntimeEnvironment.getApplication()
            for (scene in listOf("밤드는중")) {
                val view = com.kyijgnes.cooldown.dino.DinoView(ctx, best = 312, seed = 3L)
                view.layout(0, 0, 960, 307)
                val g = view.game
                g.pressJump(); g.releaseJump()
                repeat(700) { if (g.state == "run") { dinoBot(g); g.step() } }
                when (scene) {
                    "밤드는중" -> {
                        g.setForPreview(night = S.NIGHT_FRAMES)
                        repeat(S.NIGHT_FADE / 2) { dinoBot(g); g.step() }
                        assertEquals(0.5f, g.nightMix, 0.02f)
                    }
                }
                assertEquals("run", g.state)
                val bmp = Bitmap.createBitmap(960, 307, Bitmap.Config.ARGB_8888)
                view.paint(Canvas(bmp))
                save(bmp, "공룡점프_${scene}_$theme.png")
            }
        }
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /**
     * 공룡 점프 단계(12-18): 여섯 단계 · 넘어가는 중(숲→설원) · 2600점 복귀(우주→사막), 밝게·어둡게.
     * 그림만 바뀐다(판정은 선인장·새 칸). PC `cooldown_dino_view.py` 와 눈으로 대조.
     */
    @Test
    fun `공룡 점프 단계 그림을 남긴다`() {
        val S = com.kyijgnes.cooldown.dino.DinoSpec
        for (theme in listOf("밝게", "어둡게")) {
            RuntimeEnvironment.setQualifiers(if (theme == "어둡게") "+night" else "+notnight")
            val ctx = RuntimeEnvironment.getApplication()
            fun shot(name: String, prep: (com.kyijgnes.cooldown.dino.DinoGame) -> Unit) {
                val view = com.kyijgnes.cooldown.dino.DinoView(ctx, best = 2480, seed = 3L)
                view.layout(0, 0, 960, 307)
                val g = view.game
                g.pressJump(); g.releaseJump()
                prep(g)
                val bmp = Bitmap.createBitmap(960, 307, Bitmap.Config.ARGB_8888)
                view.paint(Canvas(bmp))
                save(bmp, "공룡점프_${name}_$theme.png")
            }
            fun run(g: com.kyijgnes.cooldown.dino.DinoGame, n: Int) = repeat(n) { if (g.state == "run") { dinoBot(g); g.step() } }
            for ((i, st) in S.STAGES.withIndex()) {
                shot("단계${i + 1}_${st.key}") { g ->
                    g.setForPreview(score = st.at + 10)
                    run(g, 420)
                    g.setForPreview(night = 0)
                    assertEquals(i, g.stage)
                }
            }
            shot("단계_넘어가기") { g ->
                g.setForPreview(score = 595)
                var k = 0
                while (g.stage != 2 && k++ < 300) run(g, 1)
                run(g, 20)
                assertEquals(2, g.stage)
                assertTrue("새 땅이 들어오는 중", g.stageEdge > 0f && g.stageMix < 1f)
            }
            shot("단계_2600복귀") { g ->
                g.setForPreview(score = 2595)
                run(g, 1)
                assertEquals(5, g.stage)
                var k = 0
                while (g.stage != 0 && k++ < 300) run(g, 1)
                run(g, 30)
                assertEquals(0, g.stage)
                assertEquals(5, g.stageFrom)
            }
        }
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /** 공룡 점프 판에 아이템이 안 나오고(보호막·날개는 v0.71 에서 뺐다), 밤은 서서히 든다. */
    @Test
    fun `공룡 점프 아이템 없음과 밤`() {
        val S = com.kyijgnes.cooldown.dino.DinoSpec
        // 아이템이 없으니 공중에서 다시 눌러도 더 오르지 않는다 (옛 2단 점프)
        fun peak(again: Boolean): Float {
            val d = com.kyijgnes.cooldown.dino.DinoGame(seed = 5L)
            d.pressJump(); d.releaseJump()
            while (d.jumping) d.step()
            d.pressJump()
            repeat(4) { d.step() }
            d.releaseJump()
            repeat(6) { d.step() }
            if (again) d.pressJump()
            var top = 0f
            repeat(80) { d.step(); top = maxOf(top, d.h) }
            return top
        }
        assertEquals("공중에서 다시 눌러도 그대로", peak(false), peak(true), 0.01f)
        // 밤 — 1.5초에 걸쳐 들고 나간다
        val n = com.kyijgnes.cooldown.dino.DinoGame(seed = 1L)
        n.pressJump(); n.releaseJump()
        n.setForPreview(night = S.NIGHT_FRAMES)
        assertEquals(0f, n.nightMix, 0.001f)
        repeat(S.NIGHT_FADE) { n.step() }
        assertEquals(1f, n.nightMix, 0.001f)
    }

    /**
     * 앱 첫 화면 — 제목 옆 클로디, 그리고 **공룡 점프 중**(게이지 자리가 판이 되고 클로디는 숨는다).
     * 화면(액티비티)은 작업 예약까지 돌리므로 레이아웃만 불러 그대로 그린다.
     */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `앱 첫 화면 공룡 점프 그림을 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()
        for (playing in listOf(true)) {   // 평소 모습은 아래 `화면 그림` 이 실제 화면으로 그린다
            val root = android.view.LayoutInflater.from(ctx).inflate(R.layout.activity_main, null)
            val gauge = root.findViewById<android.widget.ImageView>(R.id.gauge)
            gauge.setImageBitmap(GaugeRenderer.wide(ctx, 960, 307, snap(37f, 62f), now, card = false))
            root.findViewById<View>(R.id.connect).visibility = View.GONE
            val claudi = root.findViewById<ClaudiView>(R.id.claudi)
            if (playing) {
                gauge.visibility = View.INVISIBLE
                claudi.visibility = View.INVISIBLE
                val board = com.kyijgnes.cooldown.dino.DinoView(ctx, best = 312, seed = 3L)
                board.game.pressJump(); board.game.releaseJump()
                repeat(900) { if (board.game.state == "run") { dinoBot(board.game); board.game.step() } }
                root.findViewById<android.widget.FrameLayout>(R.id.stage).addView(board,
                    android.widget.FrameLayout.LayoutParams(-1, -1))
            }
            root.measure(
                View.MeasureSpec.makeMeasureSpec(1080, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(2340, View.MeasureSpec.EXACTLY),
            )
            root.layout(0, 0, 1080, 2340)
            if (!playing) claudi.stepForPreview(3)
            val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
            root.draw(Canvas(bmp))
            save(bmp, if (playing) "앱첫화면_공룡점프.png" else "앱첫화면.png")
        }
    }

    /** 알아서 뛰는 공룡 — 가까운 장애물을 보면 뛴다 (PC `_bot` 과 같은 결). */
    private fun dinoBot(g: com.kyijgnes.cooldown.dino.DinoGame) {
        val S = com.kyijgnes.cooldown.dino.DinoSpec
        val ob = g.obstacles.firstOrNull { it.x + it.w > S.DINO_X } ?: return
        if (ob.kind == "bird" && ob.lift >= 42) return
        val dist = ob.x - (S.DINO_X + 38f)
        if (dist > 0 && dist < g.speed * 9 && !g.jumping) g.pressJump()
        else if (g.jumping && g.h > S.MAX_JUMP - 8f) g.releaseJump()
    }

    /**
     * 알에서 깬 공룡이 **폴짝 판으로 뛰어들며 판이 열리는** 장면 — 홈 화면(배경화면 미터기 자리) 위 네 장.
     * 첫 장은 알 자리의 작은 공룡과 같아야 배경화면에서 투명 판으로 넘어가는 이음매가 안 보인다.
     */
    @Test
    fun `알에서 깬 공룡이 판으로 뛰어드는 장면을 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()
        val u = WallpaperArt.mascotCell(W)
        val cx = Look.DEFAULT.mascotX * W
        val cy = Look.DEFAULT.mascotY * H
        val m = Mascot()
        m.onHatch = {}
        m.poseForPreview("hatch")
        val scratch = Canvas(Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888))
        repeat(40) { m.step(cx, cy, u, W, H); m.draw(scratch, cx, cy, u, 0, 0) }
        assertTrue(m.dino)
        val from = m.hatchPoint()
        for ((i, frames) in listOf(0, 10, 22, 36).withIndex()) {
            val home = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
            WallpaperArt.render(ctx, Canvas(home), snap(37f, 62f), now, Look.DEFAULT, null, meter = true)
            val b = com.kyijgnes.cooldown.dino.DinoBoard(ctx, 312, seed = 3L)
            val t0 = System.nanoTime()
            b.resume()
            b.startIntro(from[0], from[1], from[2])
            for (f in 1..frames) b.advance(t0 + f * 16_700_000L)   // 한 번에 다섯 걸음까지라 한 장씩
            b.paint(Canvas(home), WallpaperArt.boardTop(W, H, Look.DEFAULT, snap(37f, 62f), b.heightFor(W)), W)
            save(home, "공룡들어오기_${i + 1}.png")
            if (frames >= 36) assertFalse("0.6초면 다 들어온다", b.inIntro)
        }
    }

    /** 공룡 점프 규칙 — 가만히 있으면 첫 장애물에 부딪히고, 알아서 뛰면 한참 달린다. */
    @Test
    fun `공룡 점프는 안 뛰면 부딪히고 뛰면 넘는다`() {
        val idle = com.kyijgnes.cooldown.dino.DinoGame(seed = 1L)
        idle.pressJump(); idle.releaseJump()
        repeat(60 * 20) { if (idle.state == "run") idle.step() }
        assertEquals("가만히 있으면 부딪힌다", "over", idle.state)

        val bot = com.kyijgnes.cooldown.dino.DinoGame(seed = 1L)
        bot.pressJump(); bot.releaseJump()
        repeat(60 * 40) { if (bot.state == "run") { dinoBot(bot); bot.step() } }
        assertTrue("알아서 뛰면 40초는 달린다 (${bot.runT / 60}초에 멈춤)", bot.state == "run")
        assertTrue("점수가 오른다", bot.score > 300)

        // 부딪힌 뒤 곧바로 누르면 안 받고, 잠깐 뒤에 누르면 다시 시작한다
        idle.pressJump()
        assertEquals("over", idle.state)
        repeat(com.kyijgnes.cooldown.dino.DinoSpec.OVER_WAIT) { idle.step() }
        idle.pressJump()
        assertEquals("run", idle.state)
        assertEquals(0, idle.score)
    }

    /** 마구 두드려 기절시킨다 — 뻗었으면 참. */
    private fun mash(m: Mascot, cx: Float, cy: Float, u: Float): Boolean {
        repeat(40) {
            m.press()
            m.release()
            repeat(2) { m.step(cx, cy, u, W, H) }
            if (m.debug().fainted) return true
        }
        return false
    }

    /**
     * 폰에서 공룡 점프로 들어가는 길 — **기절시키면 깨어날 때 알이 나오고, 금 둘 + 한 번 더 두드리면
     * 깨져 판을 부른다.** 판을 열 곳(`onHatch`)이 없는 클로디(꾸미기 미리보기)는 알을 안 낳고,
     * 아무도 안 깨면 알은 사라진다.
     */
    @Test
    fun `기절시키면 알이 나오고 깨면 판을 부른다`() {
        val u = WallpaperArt.mascotCell(W)
        val cx = Look.DEFAULT.mascotX * W
        val cy = Look.DEFAULT.mascotY * H

        val m = Mascot()
        var opened = 0
        m.onHatch = { opened++ }
        assertTrue("마구 두드리면 기절한다", mash(m, cx, cy, u))
        assertFalse("뻗자마자는 아직 알이 없다", m.hasEgg)
        repeat(m.eggAfterFaint() + 2) { m.step(cx, cy, u, W, H) }
        assertTrue("뻗고 1초 뒤, 깨어나기 전에 알이 굴러 나온다", m.hasEgg && m.debug().fainted)
        repeat(m.faintFrames()) { m.step(cx, cy, u, W, H) }
        assertTrue("깨어나도 알은 그대로", m.hasEgg)
        // 알은 클로디 곁 땅 위 — 한가운데는 옆으로 11칸, 위아래로는 발끝에 밑동이 닿는다
        val restY = com.kyijgnes.cooldown.wallpaper.MascotSprite.ROWS / 2f -
            com.kyijgnes.cooldown.dino.DinoSpec.EGG.size / 2f
        val onEgg = m.hitsEgg(cx, cy, u, cx + 11f * u, cy + restY * u) ||
            m.hitsEgg(cx, cy, u, cx - 11f * u, cy + restY * u)
        assertTrue("알 위를 누르면 알이 맞는다", onEgg)
        repeat(3) { m.crackEgg(); repeat(4) { m.step(cx, cy, u, W, H) } }
        assertEquals("깨지는 장면이 끝나야 판을 연다", 0, opened)
        repeat(30) { m.step(cx, cy, u, W, H) }
        assertEquals("판은 한 번만 부른다", 1, opened)
        assertTrue("클로디는 판 속으로", m.dino)
        m.draw(Canvas(Bitmap.createBitmap(8, 8, Bitmap.Config.ARGB_8888)), cx, cy, u, 0, 0)
        val hp = m.hatchPoint()
        assertTrue("깬 공룡은 알 자리(클로디 곁 11칸)에 서 있다", kotlin.math.abs(kotlin.math.abs(hp[0] - cx) - 11f * u) < u)
        m.unmorph()
        assertFalse("판을 접으면 클로디로", m.dino)
        assertFalse(m.hasEgg)

        val wall = Mascot()                    // 판을 열 곳이 없다 (꾸미기 미리보기)
        assertTrue(mash(wall, cx, cy, u))
        repeat(wall.faintFrames() + 20) { wall.step(cx, cy, u, W, H) }
        assertFalse("판을 열 곳이 없으면 알도 안 나온다", wall.hasEgg)

        val lone = Mascot()                    // 알을 두고 간다
        lone.onHatch = { opened++ }
        assertTrue(mash(lone, cx, cy, u))
        repeat(lone.faintFrames() + 20) { lone.step(cx, cy, u, W, H) }
        assertTrue(lone.hasEgg)
        repeat(400) { lone.step(cx, cy, u, W, H) }
        assertFalse("아무도 안 깨면 알은 사라진다", lone.hasEgg)
        assertEquals(1, opened)
    }

    /**
     * 넓은 홈 위젯 — **오른쪽 끝 클로디 칸**이 붙은 실제 틀(`widget_wide.xml`)을 그대로 불러 그린다.
     * 평소 / 찔림 / 뻗고 곁에 알(금 0·1·2) / 판 속(빈 칸). 배경화면 대신 위젯을 두는 사람의 길이다.
     */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
    fun `넓은 위젯 클로디 그림을 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()
        val d = ctx.resources.displayMetrics.density
        val w = (320 * d).toInt()
        val h = (80 * d).toInt()
        val slot = (64 * d).toInt()
        val states = listOf(
            "평소" to com.kyijgnes.cooldown.widget.WidgetClaudi.State("idle", 0),
            "찔림" to com.kyijgnes.cooldown.widget.WidgetClaudi.State("poke", 0),
            "알" to com.kyijgnes.cooldown.widget.WidgetClaudi.State("egg", 0),
            "알_금1" to com.kyijgnes.cooldown.widget.WidgetClaudi.State("egg", 1),
            "알_금2" to com.kyijgnes.cooldown.widget.WidgetClaudi.State("egg", 2),
            "판속" to com.kyijgnes.cooldown.widget.WidgetClaudi.State("away", 0),
        )
        for ((name, st) in states) {
            val root = android.view.LayoutInflater.from(ctx).inflate(R.layout.widget_wide, null)
            val gw = w - slot
            val gh = minOf(h, (gw * 0.30f).toInt())
            root.findViewById<android.widget.ImageView>(R.id.canvas)
                .setImageBitmap(GaugeRenderer.wide(ctx, gw, gh, snap(37f, 62f), now, card = false))
            root.findViewById<android.widget.ImageView>(R.id.claudi)
                .setImageBitmap(com.kyijgnes.cooldown.widget.WidgetClaudi.bitmap(ctx, slot, gh, st))
            root.measure(
                View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY),
            )
            root.layout(0, 0, w, h)
            val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
            Canvas(bmp).drawColor(0xFF3A5F85.toInt())   // 어두운 배경화면 위라고 치고
            root.draw(Canvas(bmp))
            save(bmp, "넓은위젯_클로디_$name.png")
        }
    }

    /**
     * 홈 위젯의 톡톡 — 다섯 번이면 뻗고 곁에 알, 알을 두 번 두드리면 금이 둘, 그다음 누르기는
     * **방송이 아니라 판을 바로 여는 화면 열기**다(백그라운드 실행 제한을 피하려고). 알은 한참 두면 사라진다.
     */
    @Test
    fun `위젯 클로디는 톡톡 다섯 번이면 알을 낳고 깨면 판을 연다`() {
        val ctx = RuntimeEnvironment.getApplication()
        val wc = com.kyijgnes.cooldown.widget.WidgetClaudi
        val id = 7
        var t = 1_000_000L
        repeat(4) { wc.tap(ctx, id, t); t += 300 }
        assertEquals("poke", wc.read(ctx, id, t).stage)
        wc.tap(ctx, id, t)
        assertEquals("다섯 번이면 뻗고 알", "egg", wc.read(ctx, id, t).stage)
        assertFalse("알을 깨기 전엔 방송", org.robolectric.Shadows.shadowOf(wc.tapIntent(ctx, id, wc.read(ctx, id, t))).isActivityIntent)
        wc.tap(ctx, id, t + 500)
        wc.tap(ctx, id, t + 900)
        val cracked = wc.read(ctx, id, t + 1000)
        assertEquals(2, cracked.cracks)
        assertTrue("금이 다 찼으면 다음 누르기는 판을 바로 연다",
            org.robolectric.Shadows.shadowOf(wc.tapIntent(ctx, id, cracked)).isActivityIntent)
        assertEquals("아무도 안 깨면 알은 사라진다", "idle",
            wc.read(ctx, id, t + wc.EGG_LIFE_MS + 5_000).stage)

        // 느릿느릿 누르면 안 뻗는다 (3초 안에 다섯 번이어야)
        val slow = 8
        repeat(6) { wc.tap(ctx, slow, t); t += 900 }
        assertEquals("poke", wc.read(ctx, slow, t).stage)
    }

    /** 위젯에서 알을 깨면 뜨는 투명한 판 — 위젯이 있던 줄(여기선 화면 1500px 줄)에 판만 깔린다. */
    @Test
    fun `위젯 공룡 점프 판 그림을 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()
        val home = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        WallpaperArt.render(ctx, Canvas(home), snap(37f, 62f), now, Look.DEFAULT, null, meter = false)
        val v = com.kyijgnes.cooldown.dino.OverlayView(ctx, 312, android.graphics.Rect(860, 1440, 1040, 1560))
        v.layout(0, 0, 1080, 2340)
        val g = v.board.game
        g.pressJump(); g.releaseJump()
        repeat(900) { if (g.state == "run") { dinoBot(g); g.step() } }
        v.board.paint(Canvas(home), v.top(), 1080f)
        save(home, "위젯_공룡점프.png")
    }

    @Test
    fun `초기화 시각이 지나면 0퍼센트로 본다`() {
        val past = Limit("5시간", 47f, now - 1_000L)
        val settled = past.settled(now)
        assertEquals(0f, settled.pct)
        assertNull(settled.resetAt)  // 창이 없으니 '사용 전'
        assertEquals("사용 전", settled.whenText(now))

        // 아직 안 지났으면 그대로 둔다
        val live = Limit("5시간", 47f, now + 60_000L)
        assertEquals(47f, live.settled(now).pct)
    }

    // ---------------------------------------------------------------- 앱 화면 (밝게·어둡게)

    private val themes = listOf("밝게" to "+notnight", "어둡게" to "+night")

    /** 화면을 진짜 폰 크기로 재고 그린다. 그리기 전에 미뤄 둔 일(게이지 그리기 등)을 한 번 돌린다. */
    private fun shoot(a: android.app.Activity, name: String, w: Int = 1080, h: Int = 2340) {
        val root = a.window.decorView
        val measure = {
            root.measure(
                View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY),
            )
            root.layout(0, 0, w, h)
        }
        measure()
        // 창에 안 붙은 화면이라 view.post 가 안 돈다. 크기를 안 뒤 그려야 하는 것(홈 게이지)은 여기서 부른다
        if (a is MainActivity) call(a, "drawGauge")
        org.robolectric.Shadows.shadowOf(android.os.Looper.getMainLooper()).idle()
        measure()
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        root.draw(Canvas(bmp))
        save(bmp, "$name.png")
        // 스크롤되는 화면은 맨 아래까지 내린 모습도 한 장 (`_아래`)
        val scroll = scrollOf(root) ?: return
        val child = scroll.getChildAt(0) ?: return
        if (child.height <= scroll.height) return
        scroll.scrollTo(0, child.height)
        val low = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        root.draw(Canvas(low))
        save(low, "${name}_아래.png")
    }

    private fun scrollOf(v: View): android.widget.ScrollView? {
        if (v is android.widget.ScrollView) return v
        if (v is android.view.ViewGroup) for (i in 0 until v.childCount) scrollOf(v.getChildAt(i))?.let { return it }
        return null
    }

    /** private 함수를 부른다 (화면 값을 네트워크 없이 맞추려고). */
    private fun call(a: Any, fn: String, vararg args: Any?) {
        val m = a.javaClass.declaredMethods.first { it.name == fn && it.parameterCount == args.size }
        m.isAccessible = true
        m.invoke(a, *args)
    }

    private fun link(ctx: android.content.Context, on: Boolean) {
        ctx.getSharedPreferences("cooldown", 0).edit().clear().commit()
        if (!on) return
        Store.setWidgetId(ctx, 5)
        val t = System.currentTimeMillis()
        Store.save(ctx, Snapshot(
            five = Limit("5시간", 37f, t + 2 * 3600_000L + 7 * 60_000L),
            week = Limit("주간", 62f, t + 3 * 86_400_000L + 4 * 3600_000L),
            updatedAt = t - 60_000L,
            stale = false,
        ))
    }

    /** 저장된 것을 v0.79 에서 PC 로만 연결했던 폰처럼 바꾼다 (값은 3시간 전). */
    private fun oldPcOnly(ctx: android.content.Context) {
        ctx.getSharedPreferences("cooldown", 0).edit().remove("claude_widget")
            .putString("url", "https://old.example").putString("key", "0".repeat(32))
            .putLong("updated", System.currentTimeMillis() - 3 * 3600_000L).commit()
    }

    /** 이 폰에 클로드 앱(과 사용량 위젯)을 깔거나 지운다. */
    private fun claudeApp(ctx: android.content.Context, on: Boolean) {
        val pkg = "com.anthropic.claude"
        val pm = org.robolectric.Shadows.shadowOf(ctx.packageManager)
        if (!on) { pm.removePackage(pkg); return }
        pm.installPackage(android.content.pm.PackageInfo().apply { packageName = pkg })
        org.robolectric.Shadows.shadowOf(android.appwidget.AppWidgetManager.getInstance(ctx))
            .addInstalledProvider(android.appwidget.AppWidgetProviderInfo().apply {
                provider = android.content.ComponentName(pkg, "$pkg.widget.usage.UsageWidgetReceiver")
            })
    }

    /**
     * 홈은 켜질 때 작업 예약·새로고침까지 돌린다. 그래서 onCreate 까지만 띄우고
     * 화면 값 맞추기(`showValues`)만 직접 부른다. 작업 예약용 WorkManager 는 여기서 한 번 띄운다.
     * 예약된 갱신이 정말 돌면 화면 값이 그림을 찍는 사이에 바뀌므로 일은 버린다.
     */
    private fun workManager(ctx: android.content.Context) {
        try {
            androidx.work.WorkManager.initialize(ctx, androidx.work.Configuration.Builder()
                .setExecutor { }.build())
        } catch (_: IllegalStateException) { /* 이미 떠 있다 */ }
    }

    @Test
    @Config(sdk = [34], qualifiers = "ko-rKR-w360dp-h780dp-xxhdpi")
    fun `앱 화면 그림을 밝게 어둡게 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()
        workManager(ctx)
        for ((theme, q) in themes) {
            RuntimeEnvironment.setQualifiers(q)

            // 홈: 연결됨 · 연결 전
            for (linked in listOf(true, false)) {
                link(ctx, linked)
                val c = Robolectric.buildActivity(MainActivity::class.java).create()
                val a = c.get()
                call(a, "showValues")
                shoot(a, if (linked) "앱첫화면_$theme" else "앱첫화면_연결전_$theme")
                c.destroy()
            }

            // 어림한 값 (주간만 · 초기화는 어림): 홈 · 연결 화면
            link(ctx, false)
            Store.setWidgetId(ctx, 5)
            val t = System.currentTimeMillis()
            Store.save(ctx, Snapshot(
                Limit("5시간", null, null), Limit("주간", 26f, t + 60 * 3600_000L, 24 * 3600_000L),
                t - 60_000L, false,
            ))
            Robolectric.buildActivity(MainActivity::class.java).create().let {
                call(it.get(), "showValues")
                shoot(it.get(), "앱첫화면_주간만_$theme")
                it.destroy()
            }

            // PC 로만 연결했던 폰이 새 버전을 깔았다: 홈
            link(ctx, true)
            oldPcOnly(ctx)
            Robolectric.buildActivity(MainActivity::class.java).create().let {
                call(it.get(), "showValues")
                shoot(it.get(), "앱첫화면_옛PC연결_$theme")
                it.destroy()
            }

            // 연결 화면: 클로드 앱 없음 · 연결 전 · 옛 PC 연결 · 연결됨 · 오류
            for (name in listOf("앱없음", "연결전", "옛PC연결", "연결됨", "오류")) {
                claudeApp(ctx, name != "앱없음")
                link(ctx, name in listOf("옛PC연결", "연결됨", "오류"))
                if (name == "옛PC연결") { oldPcOnly(ctx); Store.dropOldPair(ctx) }
                if (name == "오류") Store.saveError(ctx, "클로드 앱 로그인 필요")
                val c = Robolectric.buildActivity(ConnectActivity::class.java).setup()
                val b = c.get().findViewById<android.widget.Button>(R.id.claude)
                assertEquals(name, when (name) {
                    "앱없음" -> "클로드 앱 설치"
                    "오류" -> "클로드 앱 다시 연결"
                    else -> "클로드 앱 연결"
                }.takeIf { name != "연결됨" }, b.text.toString().takeIf { b.visibility == View.VISIBLE })
                shoot(c.get(), "연결화면_${name}_$theme")
                c.pause().destroy()
            }

            // 설정: 연결됨 · 연결 전
            for (linked in listOf(true, false)) {
                link(ctx, linked)
                val c = Robolectric.buildActivity(SettingsActivity::class.java).create().start()
                call(c.get(), "show")
                shoot(c.get(), if (linked) "설정화면_$theme" else "설정화면_연결전_$theme")
                c.destroy()
            }

            // 캐릭터
            link(ctx, true)
            val b = Robolectric.buildActivity(BuddyActivity::class.java).setup()
            shoot(b.get(), "캐릭터화면_$theme")
            b.pause().destroy()

            // 꾸미기 (미리보기 크기가 화면 크기에서 나오므로 진짜 폰 해상도로 잰다)
            Look.write(ctx, Look.DEFAULT)
            val k = Robolectric.buildActivity(CustomizeActivity::class.java).setup()
            shoot(k.get(), "꾸미기화면_$theme")
            k.pause().destroy()
        }
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /** PC 에서 자동으로 받기: 상태마다 한 장. 가장 긴 값과 큰 글자(1.3배)도 남긴다. */
    @Test
    @Config(sdk = [34], qualifiers = "ko-rKR-w360dp-h780dp-xxhdpi")
    fun `자동으로 받기 화면 그림을 남긴다`() {
        val ctx = RuntimeEnvironment.getApplication()
        val p = ctx.getSharedPreferences("packsync", 0)
        val long = "someone-with-a-very-long-name-here/a-very-long-repository-name-for-pack"
        fun state(repo: String, trouble: String, why: String = "", at: Long = 1798461600000L, waiting: Boolean = false) =
            p.edit().clear().putString("repo", repo).putString("trouble", trouble).putString("why", why)
                .putLong("at", at).putBoolean("waiting", waiting).commit()
        for ((theme, q) in themes) for (scale in listOf(1f, 1.3f)) {
            RuntimeEnvironment.setQualifiers(q)
            RuntimeEnvironment.setFontScale(scale)
            val tail = if (scale == 1f) theme else "${theme}_큰글자"
            for (name in listOf("연결전", "이름묻기", "받음", "와이파이", "못받음", "다시연결")) {
                when (name) {
                    "연결전", "이름묻기" -> p.edit().clear().commit()
                    "받음" -> state("someone/pack-box", "NONE")
                    "와이파이" -> state("someone/pack-box", "NONE", waiting = true)
                    "못받음" -> state(long, "PACK", "캐릭터는 8명까지 · 하나 빼고 가져오기")
                    "다시연결" -> state(long, "RELINK")
                }
                val c = Robolectric.buildActivity(PackLinkActivity::class.java).setup()
                if (name == "이름묻기") {
                    c.get().findViewById<android.widget.EditText>(R.id.token).setText("x".repeat(60))
                    c.get().linked(com.kyijgnes.cooldown.update.PackSync.Linked.NO_REPO)
                }
                shoot(c.get(), "자동받기_${name}_$tail")
                c.pause().destroy()
                if (name in listOf("연결전", "받음", "못받음")) {
                    val b = Robolectric.buildActivity(BuddyActivity::class.java).setup()
                    shoot(b.get(), "캐릭터화면_자동받기_${name}_$tail")
                    b.pause().destroy()
                }
            }
        }
        p.edit().clear().commit()
        RuntimeEnvironment.setFontScale(1f)
        RuntimeEnvironment.setQualifiers("+notnight")
    }

    /** 높이가 모자란 화면(560dp 아래)에서는 미리보기까지 통째로 스크롤된다. */
    @Test
    @Config(sdk = [34], qualifiers = "ko-rKR-w360dp-h500dp-xxhdpi")
    fun `낮은 화면의 꾸미기 그림을 남긴다`() {
        Look.write(RuntimeEnvironment.getApplication(), Look.DEFAULT)
        val k = Robolectric.buildActivity(CustomizeActivity::class.java).setup()
        shoot(k.get(), "꾸미기화면_낮은화면", 1080, 1500)
        k.pause().destroy()
    }
}
