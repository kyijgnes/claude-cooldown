package com.kyijgnes.cooldown

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.view.MotionEvent
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.wallpaper.Mascot
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.android.controller.ActivityController
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * 캐릭터 화면(`BuddyActivity`)·놀이터(`BuddyStageView`)·손가락 판정(`StageTouch`) 시험 (캐C, 2026-12-02).
 *
 * - 놀이터의 두 번 톡·끌기·던지기·쓸기·끌며 흔들기가 엔진(`Mascot`)으로 가고, 놀이 칸 칩이 채워진다.
 * - 고르기·가져오기·빼기가 예전 설정 칸과 같은 결과를 낸다.
 * - 미리보기 `build/미리보기/캐릭터화면_{밝게,어둡게}.png`.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")   // 1080×2340 — 놀이터 칸 크기가 폰과 같게
class BuddyStageTest {

    private val ctx get() = RuntimeEnvironment.getApplication()
    private val out = File("build/미리보기").apply { mkdirs() }

    @Before
    fun clean() {
        BuddyPack.root(ctx).deleteRecursively()
        BuddyPack.setActive(ctx, null)
        ctx.getSharedPreferences("buddy", 0).edit().clear().apply()
        ctx.getSharedPreferences("sense", 0).edit().clear().apply()
    }

    // ---------------------------------------------------------------- 손가락 판정 (Mascot 하나로)

    private val U = 20f
    private val CX = 540f
    private val CY = 600f

    private class Rig(val m: Mascot, val t: StageTouch, val plays: MutableList<String>)

    private fun rig(fling: Boolean = true): Rig {
        val m = Mascot()
        val plays = ArrayList<String>()
        m.onPlay = { plays.add(it) }
        val t = StageTouch(m, object : StageTouch.Place {
            override fun cx() = CX
            override fun cy() = CY
            override fun u() = U
        }, fling)
        step(m, 2)
        return Rig(m, t, plays)
    }

    private fun step(m: Mascot, n: Int) = repeat(n) { m.step(CX, CY, U, 1080f, 900f) }

    /** 클로디 몸 한가운데. */
    private fun body() = floatArrayOf(CX, CY)

    @Test
    fun `톡을 두 번 빨리 하면 두 번 톡`() {
        val r = rig()
        val (x, y) = body().let { it[0] to it[1] }
        assertTrue(r.t.onEvent(MotionEvent.ACTION_DOWN, x, y, 1000))
        r.t.onEvent(MotionEvent.ACTION_UP, x, y, 1060)
        assertTrue(r.t.lastWasTap)
        r.t.onEvent(MotionEvent.ACTION_DOWN, x + 3, y, 1200)
        r.t.onEvent(MotionEvent.ACTION_UP, x + 3, y, 1250)
        assertEquals(listOf("톡", "톡", "두 번 톡"), r.plays)
    }

    @Test
    fun `톡 사이가 길면 두 번 톡이 아니다`() {
        val r = rig()
        r.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000)
        r.t.onEvent(MotionEvent.ACTION_UP, CX, CY, 1050)
        r.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000 + StageTouch.DOUBLE_MS + 200)
        assertFalse("두 번 톡" in r.plays)
    }

    @Test
    fun `빈 곳을 누르면 안 받는다`() {
        val r = rig()
        assertFalse(r.t.onEvent(MotionEvent.ACTION_DOWN, 20f, 20f, 1000))
        assertTrue(r.plays.isEmpty())
    }

    @Test
    fun `들어 올리면 끌기 세게 놓으면 던지기`() {
        val r = rig()
        r.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000)
        var y = CY
        var ms = 1000L
        repeat(6) { y -= 30f; ms += 16; r.t.onEvent(MotionEvent.ACTION_MOVE, CX, y, ms) }
        assertTrue(r.t.isDragging)
        assertTrue(r.m.phoneDebug().dragging)
        assertTrue("끌기" in r.plays)
        // 마지막 0.1초에 옆으로 휙
        var x = CX
        repeat(5) { x += 60f; ms += 16; r.t.onEvent(MotionEvent.ACTION_MOVE, x, y, ms) }
        r.t.onEvent(MotionEvent.ACTION_UP, x, y, ms + 8)
        assertTrue(r.m.phoneDebug().flying)
        assertTrue("던지기" in r.plays)
    }

    @Test
    fun `천천히 놓으면 던지기가 아니고 첫 화면은 늘 내려놓는다`() {
        val slow = rig()
        slow.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000)
        var y = CY
        var ms = 1000L
        repeat(6) { y -= 30f; ms += 16; slow.t.onEvent(MotionEvent.ACTION_MOVE, CX, y, ms) }
        ms += 500
        slow.t.onEvent(MotionEvent.ACTION_MOVE, CX, y, ms)
        slow.t.onEvent(MotionEvent.ACTION_UP, CX, y, ms + 200)
        assertFalse("던지기" in slow.plays)

        val home = rig(fling = false)   // ClaudiView: 자리가 좁아 던지기 없음
        home.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000)
        var x = CX
        y = CY
        ms = 1000L
        repeat(6) { y -= 30f; ms += 16; home.t.onEvent(MotionEvent.ACTION_MOVE, x, y, ms) }
        repeat(5) { x += 80f; ms += 16; home.t.onEvent(MotionEvent.ACTION_MOVE, x, y, ms) }
        home.t.onEvent(MotionEvent.ACTION_UP, x, y, ms + 8)
        assertTrue("끌기" in home.plays)
        assertFalse("던지기" in home.plays)
    }

    @Test
    fun `몸 위에서 좌우로 문지르면 쓸기이고 끌기가 아니다`() {
        val r = rig()
        r.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000)
        var ms = 1000L
        val xs = listOf(CX + 40, CX - 40, CX + 40, CX - 40, CX + 40)
        for (x in xs) { ms += 90; r.t.onEvent(MotionEvent.ACTION_MOVE, x, CY + 4, ms) }
        r.t.onEvent(MotionEvent.ACTION_UP, CX, CY, ms + 30)
        assertTrue("쓸기" in r.plays)
        assertFalse("끌기" in r.plays)
        assertFalse(r.t.lastWasTap)
    }

    @Test
    fun `옆으로 몸 밖까지 끌면 끌기`() {
        val r = rig()
        r.t.onEvent(MotionEvent.ACTION_DOWN, CX, CY, 1000)
        var x = CX
        var ms = 1000L
        repeat(8) { x += 25f; ms += 16; r.t.onEvent(MotionEvent.ACTION_MOVE, x, CY, ms) }
        assertTrue("끌기" in r.plays)
        assertFalse("쓸기" in r.plays)
    }

    // ---------------------------------------------------------------- 화면 (BuddyActivity)

    private fun open(): ActivityController<BuddyActivity> = Robolectric.buildActivity(BuddyActivity::class.java).setup()

    private fun stage(a: BuddyActivity) = a.findViewById<BuddyStageView>(R.id.stage)

    private fun chip(a: BuddyActivity, play: String) = a.findViewById<LinearLayout>(R.id.plays).findViewWithTag<TextView>(play)

    /** 놀이터를 폰 크기로 늘어놓는다 (Robolectric 화면은 작다). */
    private fun layout(a: BuddyActivity, w: Int = 1080, h: Int = 2340) {
        val root = a.window.decorView
        root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
            View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY))
        root.layout(0, 0, w, h)
    }

    private fun touch(v: View, action: Int, x: Float, y: Float, ms: Long) {
        val e = MotionEvent.obtain(0L, ms, action, x, y, 0)
        v.dispatchTouchEvent(e)
        e.recycle()
    }

    @Test
    fun `놀이터 입력이 엔진으로 가고 놀이 칸이 채워져 다시 열어도 남는다`() {
        val c = open()
        val a = c.get()
        layout(a)
        val s = stage(a)
        s.stepForPreview(2)
        assertTrue(BuddyPack.PLAYS.all { !chip(a, it).isSelected })

        // 손가락: 두 번 톡 → 끌기 → 던지기
        val x = s.cx(); val y = s.cy()
        touch(s, MotionEvent.ACTION_DOWN, x, y, 1000); touch(s, MotionEvent.ACTION_UP, x, y, 1050)
        touch(s, MotionEvent.ACTION_DOWN, x, y, 1150); touch(s, MotionEvent.ACTION_UP, x, y, 1200)
        assertTrue(chip(a, "톡").isSelected)
        assertTrue(chip(a, "두 번 톡").isSelected)
        s.stepForPreview(60)
        var ms = 3000L
        var yy = s.cy()
        touch(s, MotionEvent.ACTION_DOWN, x, yy, ms)
        repeat(8) { yy -= 20f; ms += 16; touch(s, MotionEvent.ACTION_MOVE, x, yy, ms) }
        var xx = x
        repeat(5) { xx += 70f; ms += 16; touch(s, MotionEvent.ACTION_MOVE, xx, yy, ms) }
        touch(s, MotionEvent.ACTION_UP, xx, yy, ms + 8)
        assertTrue(chip(a, "끌기").isSelected)
        assertTrue(chip(a, "던지기").isSelected)

        // 앱을 다시 켜도 남는다
        c.pause().stop().destroy()
        val again = open().get()
        for (p in listOf("톡", "두 번 톡", "끌기", "던지기")) assertTrue(p, chip(again, p).isSelected)
        assertFalse(chip(again, "쓸기").isSelected)
    }

    /** 진짜 손가락 입력만으로 어질 → 헤롱 → 기절 → 알 → 공룡 판까지 간다. */
    @Test
    fun `놀이터에서 끌며 흔들면 어질 헤롱 기절 하고 알이 나온다`() {
        val a = open().get()
        layout(a)
        val s = stage(a)
        s.stepForPreview(2)
        val seen = ArrayList<String>()
        fun note() = s.mascot.motion().let { if (seen.lastOrNull() != it) seen.add(it) }
        val x = s.cx(); val y = s.cy()
        var ms = 1000L
        touch(s, MotionEvent.ACTION_DOWN, x, y, ms)
        repeat(6) { ms += 16; touch(s, MotionEvent.ACTION_MOVE, x, y - 30f * (it + 1), ms) }
        val began = ms
        var fell = 0L
        // 좌우로 폭 2.4cm 쯤, 초에 3.5번 오가게 (60Hz 입력 · 30fps 걸음)
        for (i in 0 until 900) {
            ms += 16
            val dx = 190f * Math.sin(2 * Math.PI * 3.5 * (ms - began) / 1000.0).toFloat()
            touch(s, MotionEvent.ACTION_MOVE, x + dx, y - 180f, ms)
            if (i % 2 == 0) { s.stepForPreview(1); note() }
            if (s.mascot.debug().fainted) { fell = ms - began; break }
        }
        touch(s, MotionEvent.ACTION_UP, x, y - 180f, ms + 16)
        assertEquals("$seen", listOf("끌림", "어질", "헤롱", "기절"), seen)
        assertTrue("작정하고 흔들어야 기절한다: ${fell}ms", fell in 4000L..9000L)
        s.stepForPreview(60)
        assertTrue(s.mascot.hasEgg)
        assertFalse("흔들다 놓은 것은 던지기가 아니다", chip(a, "던지기").isSelected)
    }

    @Test
    fun `글자를 키운 폰에서도 칩 이름이 한 줄이다`() {
        RuntimeEnvironment.setFontScale(1.3f)
        val a = open().get()
        layout(a)
        for (p in BuddyPack.PLAYS) {
            val v = chip(a, p)
            assertEquals(p, 1, v.lineCount)
            assertTrue("$p 안 잘림", v.layout.getLineWidth(0) <= v.width - v.paddingLeft - v.paddingRight)
        }
    }

    @Test
    fun `칩을 누르면 보여 주기만 하고 해 본 놀이로 남기지 않는다`() {
        val a = open().get()
        layout(a)
        stage(a).stepForPreview(2)
        chip(a, "던지기").performClick()
        stage(a).stepForPreview(5)
        assertTrue(stage(a).mascot.phoneDebug().flying)
        assertFalse(chip(a, "던지기").isSelected)
        assertTrue(BuddyPack.played(a).isEmpty())
    }

    @Test
    fun `진동은 기본 끔이고 스위치가 곧바로 먹는다`() {
        val a = open().get()
        val sw = a.findViewById<Switch>(R.id.sw_haptic)
        assertFalse(sw.isChecked)
        sw.isChecked = true
        assertTrue(Haptic.enabled(a))
        sw.isChecked = false
        assertFalse(Haptic.enabled(a))
    }

    // ---------------------------------------------------------------- 고르기 · 가져오기 · 빼기

    private fun sheet(n: Int, color: Int): ByteArray {
        val bmp = Bitmap.createBitmap(40 * minOf(4, n), 60 * ((n + 3) / 4), Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        val p = Paint().apply { this.color = color }
        for (i in 0 until n) c.drawRect((i % 4) * 40f + 4, (i / 4) * 60f + 6, (i % 4) * 40f + 36, (i / 4) * 60f + 60, p)
        return ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
    }

    private fun pack(vararg names: String): ByteArray {
        val files = ArrayList<Pair<String, ByteArray>>()
        val table = JSONObject()
        listOf("서기" to Color.BLUE, "걷기" to Color.GREEN, "놀람" to Color.YELLOW).forEachIndexed { k, (m, col) ->
            val pic = "c0/%016x.webp".format(k + 1)
            files.add(pic to sheet(3, col))
            table.put(m, JSONArray().put(JSONObject().put("그림", pic).put("폭", 40).put("높이", 60).put("열", 4)
                .put("ms", JSONArray(List(3) { 200 })).put("되감기", 0)))
        }
        val manifest = JSONObject().put("형식", 1).put("캐릭터", JSONArray(names.map {
            JSONObject().put("이름", it).put("폴더", "c0").put("보는 쪽", "오른쪽").put("동작", table) }))
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { z ->
            z.putNextEntry(ZipEntry("폰팩.json")); z.write(manifest.toString().toByteArray()); z.closeEntry()
            for ((n, b) in files) { z.putNextEntry(ZipEntry(n)); z.write(b); z.closeEntry() }
        }
        return bytes.toByteArray()
    }

    /** 캐릭터 칩 (고르는 칸). */
    private fun pickChip(a: BuddyActivity, name: String): TextView? {
        val rows = a.findViewById<LinearLayout>(R.id.buddy_rows)
        for (i in 0 until rows.childCount) {
            val row = rows.getChildAt(i) as LinearLayout
            for (k in 0 until row.childCount) {
                val v = row.getChildAt(k) as TextView
                if (v.text == name && v.visibility == View.VISIBLE) return v
            }
        }
        return null
    }

    @Test
    fun `고르기 빼기가 예전 설정 칸과 같은 결과를 낸다`() {
        val c = open()
        val a = c.get()
        val remove = a.findViewById<Button>(R.id.buddy_remove)
        // 가져온 캐릭터가 없으면 클로디, 빼기 못 누름
        assertTrue(pickChip(a, BuddyPack.CLAUDI) != null)
        assertFalse(remove.isEnabled)
        assertEquals("고른 캐릭터 빼기", remove.text.toString())
        // 옛 팩(새 동작 없음)이 아니라 클로디라 그 줄은 없다
        assertEquals(View.GONE, a.findViewById<TextView>(R.id.buddy_lacks).visibility)

        BuddyPack.importStream(ctx, ByteArrayInputStream(pack("시험떡")))
        c.pause().resume()
        assertTrue("가져온 캐릭터가 있으면 고르는 칸에 클로디가 없다", pickChip(a, BuddyPack.CLAUDI) == null)
        pickChip(a, "시험떡")!!.performClick()
        assertEquals("시험떡", BuddyPack.active(a))
        assertTrue(remove.isEnabled)
        assertEquals("「시험떡」 빼기", remove.text.toString())
        assertEquals(View.VISIBLE, a.findViewById<TextView>(R.id.buddy_lacks).visibility)   // 새 동작 그림이 없는 팩
        // 놀이터도 곧바로 그 캐릭터
        layout(a)
        stage(a).draw(Canvas(Bitmap.createBitmap(1080, 900, Bitmap.Config.ARGB_8888)))   // 그릴 때 고른 캐릭터를 세운다
        assertTrue(stage(a).mascot.buddy != null)

        remove.performClick()
        assertEquals(null, BuddyPack.active(a))
        assertTrue(BuddyPack.names(a).isEmpty())
        val note = a.findViewById<TextView>(R.id.buddy_note)
        assertEquals(View.VISIBLE, note.visibility)
        assertEquals("「시험떡」 뺌", note.text.toString())
        assertFalse(remove.isEnabled)
        assertTrue(pickChip(a, "시험떡") == null)
        assertTrue("마지막 팩을 빼면 클로디로", pickChip(a, BuddyPack.CLAUDI)!!.currentTextColor == a.getColor(R.color.bg))
        stage(a).draw(Canvas(Bitmap.createBitmap(1080, 900, Bitmap.Config.ARGB_8888)))
        assertTrue(stage(a).mascot.buddy == null)
    }

    /** 파일 고르는 화면에서 그 팩을 고르고 돌아온 것처럼 가져온다. 안내 줄을 준다. */
    private fun bring(a: BuddyActivity, key: String, bytes: ByteArray): String {
        a.findViewById<Button>(R.id.buddy_import).performClick()
        val started = shadowOf(a).nextStartedActivityForResult
        val uri = android.net.Uri.parse("content://시험/$key.zip")
        shadowOf(a.contentResolver).registerInputStream(uri, ByteArrayInputStream(bytes))
        shadowOf(a).receiveResult(started.intent, android.app.Activity.RESULT_OK, android.content.Intent().setData(uri))
        val note = a.findViewById<TextView>(R.id.buddy_note)
        val until = System.currentTimeMillis() + 10_000
        while (note.text.toString() == "가져오는 중" && System.currentTimeMillis() < until) {
            Thread.sleep(50)
            shadowOf(android.os.Looper.getMainLooper()).idle()
        }
        return note.text.toString()
    }

    @Test
    fun `팩을 가져오면 바로 그 캐릭터가 서고 서 있던 캐릭터가 든 팩이면 그대로다`() {
        val a = open().get()
        assertEquals("「하늘이」 가져옴", bring(a, "하나", pack("하늘이")))
        assertEquals("하늘이", BuddyPack.active(a))
        assertEquals("「나무」 가져옴", bring(a, "둘", pack("나무")))
        assertEquals("새로 가져온 캐릭터로 바뀐다", "나무", BuddyPack.active(a))
        assertEquals("「가을」 등 2명 가져옴", bring(a, "셋", pack("가을", "나무")))
        assertEquals("같은 캐릭터를 새로 구운 팩이면 안 바뀐다", "나무", BuddyPack.active(a))
        assertTrue(pickChip(a, "가을") != null)
        a.findViewById<Button>(R.id.buddy_remove).performClick()
        assertEquals("하나를 빼면 남은 첫 캐릭터", "가을", BuddyPack.active(a))
        assertTrue(pickChip(a, BuddyPack.CLAUDI) == null)
    }

    @Test
    fun `가져오기는 파일 고르는 화면을 열고 돌아온 파일을 넣는다`() {
        val c = open()
        val a = c.get()
        a.findViewById<Button>(R.id.buddy_import).performClick()
        val started = shadowOf(a).nextStartedActivityForResult
        assertEquals(android.content.Intent.ACTION_OPEN_DOCUMENT, started.intent.action)
        assertEquals(BuddyActivity.PICK_PACK, started.requestCode)

        val good = android.net.Uri.parse("content://시험/팩.zip")
        shadowOf(a.contentResolver).registerInputStream(good, ByteArrayInputStream(pack("곰돌")))
        shadowOf(a).receiveResult(started.intent, android.app.Activity.RESULT_OK, android.content.Intent().setData(good))
        // 가져오기는 딴 실에서 돈다 — 끝날 때까지 기다린다
        val note = a.findViewById<TextView>(R.id.buddy_note)
        val until = System.currentTimeMillis() + 10_000
        while (note.text.toString() == "가져오는 중" && System.currentTimeMillis() < until) {
            Thread.sleep(50)
            shadowOf(android.os.Looper.getMainLooper()).idle()
        }
        assertEquals("「곰돌」 가져옴", note.text.toString())
        assertTrue(pickChip(a, "곰돌") != null)
        assertEquals("곰돌", BuddyPack.active(a))   // 가져온 캐릭터가 있으면 클로디는 안 선다 (12-28)

        // 이상한 파일은 빨간 줄
        val bad = android.net.Uri.parse("content://시험/아님.zip")
        shadowOf(a.contentResolver).registerInputStream(bad, ByteArrayInputStream(byteArrayOf(1, 2, 3)))
        shadowOf(a).receiveResult(started.intent, android.app.Activity.RESULT_OK, android.content.Intent().setData(bad))
        val until2 = System.currentTimeMillis() + 10_000
        while (note.text.toString() == "가져오는 중" && System.currentTimeMillis() < until2) {
            Thread.sleep(50)
            shadowOf(android.os.Looper.getMainLooper()).idle()
        }
        assertTrue(note.text.toString(), note.text.startsWith("가져오지 못함: "))
        assertEquals(a.getColor(R.color.red), note.currentTextColor)
    }

    // ---------------------------------------------------------------- 미리보기

    private fun preview(name: String) {
        val a = open().get()
        BuddyPack.markPlayed(a, "톡"); BuddyPack.markPlayed(a, "두 번 톡"); BuddyPack.markPlayed(a, "끌기")
        a.showPlays()
        layout(a, 1080, 2340)
        stage(a).stepForPreview(20)
        val bmp = Bitmap.createBitmap(1080, 2340, Bitmap.Config.ARGB_8888)
        a.window.decorView.draw(Canvas(bmp))
        File(out, "$name.png").outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test
    fun `캐릭터화면 밝게 미리보기`() = preview("캐릭터화면_밝게")

    @Test
    @Config(qualifiers = "+night")
    fun `캐릭터화면 어둡게 미리보기`() = preview("캐릭터화면_어둡게")
}
