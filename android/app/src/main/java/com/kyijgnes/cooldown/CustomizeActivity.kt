package com.kyijgnes.cooldown

import android.app.Activity
import android.app.WallpaperManager
import android.content.ComponentName
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.util.TypedValue
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import com.kyijgnes.cooldown.wallpaper.CooldownWallpaperService
import com.kyijgnes.cooldown.wallpaper.SharkPack
import com.kyijgnes.cooldown.wallpaper.WallpaperArt

/**
 * 배경화면을 사용자가 직접 꾸미는 화면.
 *
 * **설명 문구 대신 미리보기다** — 고르면 바로 위에서 그대로 바뀌고, 자리는 그 미리보기를
 * 손가락으로 끌어서 정한다. 미터기를 짚으면 미터기가, 그 밖을 짚으면 배경이 따라온다.
 * 값(크기 %)은 칸 이름에 그대로 적는다.
 *
 * ★ **손댄 것은 `저장` 을 눌러야 실제로 걸린다.** 화면이 들고 있는 `draft` 만 바뀌고
 *   미리보기도 그걸로 그린다. 저장 버튼 글씨가 곧 상태다 — `저장` / `저장됨`.
 */
class CustomizeActivity : Activity() {

    private lateinit var preview: ImageView
    private lateinit var controls: LinearLayout
    private lateinit var save: Button

    /** 저장 전 값. 화면·미리보기는 전부 이걸 본다. */
    private var draft = Look.DEFAULT
    private var saved = Look.DEFAULT

    private var frame: Bitmap? = null
    private val mascot = com.kyijgnes.cooldown.wallpaper.Mascot()
    private val handler = Handler(Looper.getMainLooper())
    private val ticker = Runnable { paint() }

    private var lastX = 0f
    private var lastY = 0f
    private var movingMeter = false
    private var movingMascot = false
    private var moved = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_customize)

        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "배경화면 꾸미기"), 0)

        preview = findViewById(R.id.preview)
        controls = findViewById(R.id.controls)
        save = findViewById(R.id.save)
        if (resources.configuration.screenHeightDp < LOW_DP) scrollAll(root)

        saved = Look.read(this)
        draft = saved

        sizePreview()
        preview.setOnTouchListener { _, ev -> drag(ev) }

        save.setOnClickListener { apply() }
        findViewById<Button>(R.id.reset).setOnClickListener {
            // 고른 사진은 남긴다 — 다시 고르게 만들 일이 아니다
            change(Look.DEFAULT.copy(photo = draft.photo))
        }

        buildControls()
    }

    /**
     * 높이가 모자란 화면(가로 방향·작은 창)은 고정할 자리가 없다. 머리 줄·미리보기·단추 줄을
     * 스크롤 안으로 옮겨 전체가 스크롤되게 한다(설계 4-6, `layout-land` 를 따로 두지 않는다).
     */
    private fun scrollAll(root: LinearLayout) {
        val body = findViewById<LinearLayout>(R.id.body)
        val header = root.getChildAt(0)
        val bar = findViewById<LinearLayout>(R.id.bar)
        root.removeView(header)
        root.removeView(preview)
        root.removeView(bar)
        body.addView(header, 0)
        body.addView(preview, 1)
        body.addView(bar)
    }

    override fun onResume() {
        super.onResume()
        // 권한 화면에서 돌아왔을 수 있다 — 아직 못 떠 왔고 이제 읽을 수 있으면 그때 떠 온다
        if (WallpaperGrab.saved(this).isEmpty() && canReadWallpaper()) takeWallpaper()
        paint()
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(ticker)
        mascot.buddy?.letGo()              // 안 보이는 동안 펼친 그림을 안 쥔다
    }

    // ---------------------------------------------------------------- 값 바꾸기

    /** 저장 전 값만 바꾼다. 실제 배경화면은 `저장` 을 눌러야 바뀐다. */
    private fun change(next: Look.Values, rebuild: Boolean = true) {
        draft = next
        if (rebuild) buildControls() else syncSave()
        paint()
    }

    /** 저장 버튼 **글씨가 곧 상태**다 — 손댄 게 있으면 `저장`, 없으면 `저장됨`(못 누름). */
    private fun syncSave() {
        val dirty = draft != saved
        save.text = if (dirty) "저장" else "저장됨"
        save.isEnabled = dirty
        save.alpha = if (dirty) 1f else 0.4f   // 못 누르는 단추는 같은 색에 알파 40%
    }

    /** 지금 우리 배경화면이 걸려 있나. */
    private fun hung(): Boolean =
        WallpaperManager.getInstance(this).wallpaperInfo?.packageName == packageName

    private fun apply() {
        // ★ **보여 줄 배경이 아예 없는 채로 걸지 않는다.** 그대로 걸면 쓰던 배경화면이
        //   밋밋한 바탕색으로 바뀌어 버린다 — 먼저 쓰던 배경화면을 가져오게 한다.
        if (draft.scene != Look.SHARK && draft.photo.isEmpty() && WallpaperGrab.saved(this).isEmpty()) {
            takeWallpaper()
            return
        }
        Look.write(this, draft)
        saved = draft
        syncSave()
        // 아직 배경화면으로 안 걸었으면 고르는 화면을 띄운다. 이미 걸려 있으면 그대로 반영된다.
        if (hung()) {
            Toast.makeText(this, "배경화면에 반영됐어요", Toast.LENGTH_SHORT).show()
        } else {
            pickWallpaper()
        }
    }

    /**
     * 해제 — **떠 둔 '쓰던 배경화면'을 다시 걸어 준다.**
     * 라이브 배경화면을 '끄는' 길은 안드로이드에 없어서, 원래 쓰던 그림을 정적 배경으로
     * 도로 거는 게 가장 가까운 되돌리기다. 떠 둔 게 없으면 시스템 기본으로 돌린다.
     */
    private fun unset() {
        val wm = WallpaperManager.getInstance(this)
        val saved = WallpaperGrab.bitmap(this)
        try {
            if (saved != null) wm.setBitmap(saved) else wm.clear()
            Toast.makeText(this, "쓰던 배경화면으로 되돌렸어요", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            Toast.makeText(this, "되돌리지 못했어요", Toast.LENGTH_SHORT).show()
        }
    }

    private fun pickWallpaper() {
        val intent = Intent(WallpaperManager.ACTION_CHANGE_LIVE_WALLPAPER).putExtra(
            WallpaperManager.EXTRA_LIVE_WALLPAPER_COMPONENT,
            ComponentName(this, CooldownWallpaperService::class.java),
        )
        try {
            startActivity(intent)
        } catch (e: Exception) {
            Toast.makeText(this, "배경화면 설정을 열 수 없어요", Toast.LENGTH_SHORT).show()
        }
    }

    // ---------------------------------------------------------------- 미리보기

    /** 폰 화면과 같은 비율의 판. 세로는 화면의 36% — 아래 고르는 칸도 같이 보여야 한다. */
    private fun sizePreview() {
        val dm = resources.displayMetrics
        val h = (dm.heightPixels * 0.36f).toInt()
        val w = (h.toFloat() * dm.widthPixels / dm.heightPixels).toInt()
        preview.layoutParams = (preview.layoutParams as LinearLayout.LayoutParams).apply {
            width = w
            height = h
        }
        preview.scaleType = ImageView.ScaleType.FIT_XY
        // 판은 한 장만 만들어 계속 덮어 그린다 — 16fps 로 새로 만들면 GC 가 쉴 틈이 없다
        frame = Bitmap.createBitmap(w.coerceAtLeast(2), h.coerceAtLeast(2), Bitmap.Config.ARGB_8888)
        preview.setImageBitmap(frame)
    }

    private fun paint() {
        val bmp = frame ?: return
        val now = System.currentTimeMillis()
        WallpaperArt.render(this, Canvas(bmp), Store.snapshot(this).settled(now), now, draft, mascot)
        preview.invalidate()
        handler.removeCallbacks(ticker)
        handler.postDelayed(ticker, 33L)   // 배경화면과 같은 박자(30fps)
    }

    /** 클로디를 짚으면 클로디가, 미터기를 짚으면 미터기가, 그 밖을 짚으면 배경이 따라온다. */
    private fun drag(ev: MotionEvent): Boolean {
        val bmp = frame ?: return false
        if (preview.width == 0) return false
        val x = ev.x * bmp.width / preview.width
        val y = ev.y * bmp.height / preview.height
        val w = bmp.width.toFloat()
        val h = bmp.height.toFloat()

        when (ev.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                // 세로로 끌면 스크롤뷰가 채 가는 걸 막는다
                preview.parent?.requestDisallowInterceptTouchEvent(true)
                movingMascot = WallpaperArt.hitsMascot(w, h, draft, Store.snapshot(this), mascot, x, y)
                movingMeter = !movingMascot && WallpaperArt.hitsMeter(w, h, draft, Store.snapshot(this), x, y)
                moved = false
                if (movingMascot) mascot.press()   // 누르는 순간 반응한다(꾹 누르면 눌린다)
            }

            MotionEvent.ACTION_MOVE -> {
                val dx = x - lastX
                val dy = y - lastY
                if (dx * dx + dy * dy > 1f) {
                    if (!moved && movingMascot) mascot.cancel()   // 끌기로 바뀌었다 — 기는 물린다
                    moved = true
                }
                change(
                    when {
                        movingMascot -> WallpaperArt.dragMascot(w, h, draft, Store.snapshot(this), x, y)
                        movingMeter -> WallpaperArt.dragMeter(w, h, draft, Store.snapshot(this), dx, dy)
                        else -> WallpaperArt.dragBg(this, w, h, draft, dx, dy)
                    },
                    rebuild = false,
                )
            }

            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                // 끌지 않았으면 여기서도 배경화면과 똑같이 논다 (콕 / 박자 콤보 / 꾹 누르기)
                if (movingMascot) if (moved) mascot.cancel() else mascot.release()
                preview.parent?.requestDisallowInterceptTouchEvent(false)
            }
        }
        lastX = x
        lastY = y
        return true
    }

    // ---------------------------------------------------------------- 고르는 칸

    private fun buildControls() {
        controls.removeAllViews()
        syncSave()

        // 배경 = 쓰던 배경화면/고른 사진, 그리고 **상어 앱이 깔려 있으면 상어**도.
        // ★ **사진은 사용자가 고를 때만 바뀐다** — 우리가 임의로 바꾸지 않는다.
        val grabbed = WallpaperGrab.saved(this)
        val ownWallpaper = grabbed.isNotEmpty() && (draft.photo.isEmpty() || draft.photo == grabbed)

        // 걸기/해제는 **토글 하나**다 — 켜면 배경화면이 되고, 끄면 쓰던 배경화면으로 되돌린다.
        card()
        toggle("배경화면으로 쓰기", hung()) { on ->
            if (on) apply() else unset()
            buildControls()
        }

        section("배경")
        card()
        // 상어는 **상어 앱이 깔려 있을 때만** 뜬다 — 그림을 그 앱에서 읽어 오기 때문
        val shark = SharkPack.installed(this)
        if (shark) {
            chips(listOf("쓰던 배경" to Look.PHOTO, "상어" to Look.SHARK), draft.scene) { pick ->
                change(draft.copy(scene = pick))
            }
        }
        if (draft.scene == Look.SHARK && shark) {
            slider("상어 크기", draft.seaSize, Look.ART_MIN, Look.ART_MAX) {
                change(draft.copy(seaSize = it.coerceIn(Look.ART_MIN, Look.ART_MAX)), rebuild = false)
            }
        } else {
            // 버튼 이름이 곧 하는 일이다 — 아직 못 떠 왔으면 가져오기(권한 화면으로 간다),
            // 이미 있으면 **지금 배경화면으로 갱신**(바꾼 배경을 손으로 따라가게 하는 손잡이)
            button(if (grabbed.isEmpty()) "쓰던 배경화면 가져오기" else "지금 배경화면으로 갱신") {
                takeWallpaper()
            }
            button(if (draft.photo.isEmpty() || ownWallpaper) "사진 고르기" else "다른 사진") { pickPhoto() }
            if (!ownWallpaper && grabbed.isNotEmpty()) {
                button("쓰던 배경으로") {
                    WallpaperArt.forgetPhoto()
                    change(draft.copy(photo = grabbed, photoX = 0.5f, photoY = 0.5f))
                }
            }
        }

        section("미터기")
        card()
        chips(
            listOf("막대" to Look.BARS, "링" to Look.RINGS, "숫자만" to Look.NUMBERS),
            draft.meter,
        ) { pick -> change(draft.copy(meter = pick)) }

        slider("미터기 크기", draft.meterSize, Look.METER_MIN, Look.METER_MAX) {
            change(draft.copy(meterSize = it.coerceIn(Look.METER_MIN, Look.METER_MAX)), rebuild = false)
        }
        toggle("글씨 뒤 판", draft.plateOn) { change(draft.withPlate(it), rebuild = false) }
        // 배경화면에는 캐릭터 화면에서 고른 캐릭터가 선다. 그래서 이름이 '클로디' 가 아니다
        toggle("캐릭터", draft.mascot) { change(draft.copy(mascot = it)) }
    }

    /** 지금 채우는 카드. 고르는 칸은 전부 이 안에 들어간다. */
    private lateinit var box: LinearLayout

    /** 카드 하나를 열어 [box] 로 삼는다. 모서리 16dp, 바탕 `card`, 안쪽 좌우 16dp. */
    private fun card() {
        box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = getDrawable(R.drawable.card)
            setPadding(dp(16), dp(4), dp(16), dp(4))
            layoutParams = rowParams(top = 0)
        }
        controls.addView(box)
    }

    /** 카드 안 첫 줄은 위 여백을 덜 준다. 카드 안쪽 여백이 이미 있다. */
    private fun inBox(top: Int) = rowParams(if (box.childCount == 0) 8 else top)

    private fun section(title: String) {
        controls.addView(TextView(this).apply {
            text = title
            setTextColor(getColor(R.color.label))
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
            setPadding(dp(4), 0, dp(4), 0)
            layoutParams = rowParams(top = 24).apply { bottomMargin = dp(8) }
        })
    }

    private fun chips(items: List<Pair<String, String>>, chosen: String, onPick: (String) -> Unit) {
        val row = LinearLayout(this).apply { layoutParams = inBox(top = 8).apply { bottomMargin = dp(4) } }
        Chips.fill(row, items, chosen, onPick)
        box.addView(row)
    }

    /** 크기 슬라이더. **지금 값은 칸 이름에 그대로 적는다** — 따로 설명하지 않는다. */
    private fun slider(title: String, value: Float, lo: Float, hi: Float, onSet: (Float) -> Unit) {
        val label = TextView(this).apply {
            text = "$title · ${Math.round(value * 100)}%"
            setTextColor(getColor(R.color.label))
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
            layoutParams = inBox(top = 16)
        }
        box.addView(label)

        val span = hi - lo
        box.addView(SeekBar(this).apply {
            max = 100
            progress = Math.round((value - lo) / span * 100f).coerceIn(0, 100)
            minimumHeight = dp(48)
            layoutParams = rowParams(top = 0)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(sb: SeekBar, p: Int, fromUser: Boolean) {
                    val v = lo + span * p / 100f
                    onSet(v)
                    label.text = "$title · ${Math.round(v * 100)}%"
                }

                override fun onStartTrackingTouch(sb: SeekBar) = Unit
                override fun onStopTrackingTouch(sb: SeekBar) = Unit
            })
        })
    }

    /** 스위치 행. 카드 안에서 앞 줄이 있으면 사이에 `line` 한 줄을 긋는다. */
    private fun toggle(title: String, on: Boolean, onSet: (Boolean) -> Unit) {
        if (box.childCount > 0) {
            box.addView(View(this).apply {
                setBackgroundColor(getColor(R.color.line))
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1))
            })
        }
        box.addView(Switch(this).apply {
            text = title
            isChecked = on
            minHeight = dp(56)
            setTextColor(getColor(R.color.title))
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
            layoutParams = rowParams(top = 0)
            setOnCheckedChangeListener { _, checked -> onSet(checked) }
        })
    }

    private fun button(text: String, onTap: () -> Unit) {
        box.addView(Ui.button(this, Ui.Kind.SECONDARY, text).apply {
            layoutParams = inBox(top = 8).apply { bottomMargin = dp(4) }
            setOnClickListener { onTap() }
        })
    }

    private fun rowParams(top: Int) = LinearLayout.LayoutParams(
        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT,
    ).apply { topMargin = dp(top) }

    private fun dp(v: Int) = Math.round(v * resources.displayMetrics.density)

    // ---------------------------------------------------------------- 쓰던 배경화면 가져오기

    /**
     * 폰에 걸려 있는 배경화면을 한 장 떠 와 배경으로 쓴다.
     *
     * ★ **안드로이드 11 부터는 '모든 파일 접근' 이 있어야 읽힌다** — 없으면
     * `WallpaperManager.getDrawable()` 이 SecurityException 으로 막힌다(13 실기 확인).
     * 그래서 권한이 없으면 **시스템 설정 화면으로 보내고**, 돌아왔을 때 `onResume` 이
     * 다시 떠 온다. 우리가 하는 일은 배경화면 한 장을 뜨는 것뿐이다.
     */
    private fun takeWallpaper() {
        if (!canReadWallpaper()) {
            askAllFiles()
            return
        }
        // 이미 떠 둔 게 있어도 **다시 뜬다** — 바꾼 배경을 따라가라고 누르는 버튼이다
        val uri = WallpaperGrab.ensure(this)
        if (uri.isEmpty()) {
            Toast.makeText(this, "배경화면을 못 가져왔어요", Toast.LENGTH_SHORT).show()
            return
        }
        WallpaperArt.forgetPhoto()
        change(draft.copy(photo = uri, photoX = 0.5f, photoY = 0.5f))
    }

    /** ★ `isExternalStorageManager()` 는 저장소가 없는 환경(테스트·일부 기기)에서 던진다 — 감싼다. */
    private fun canReadWallpaper(): Boolean = try {
        Build.VERSION.SDK_INT < Build.VERSION_CODES.R || Environment.isExternalStorageManager()
    } catch (e: Exception) {
        false
    }

    private fun askAllFiles() {
        val intent = Intent(
            Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
            Uri.parse("package:$packageName"),
        )
        try {
            startActivity(intent)
        } catch (e: Exception) {
            try {
                startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION))
            } catch (e2: Exception) {
                Toast.makeText(this, "권한 화면을 열 수 없어요", Toast.LENGTH_SHORT).show()
            }
        }
    }

    // ---------------------------------------------------------------- 사진 고르기

    private fun pickPhoto() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "image/*"
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
        }
        try {
            startActivityForResult(intent, REQ_PHOTO)
        } catch (e: Exception) {
            Toast.makeText(this, "사진을 고를 앱이 없어요", Toast.LENGTH_SHORT).show()
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQ_PHOTO || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        // 앱을 껐다 켜도 계속 읽을 수 있게 — 안 잡아 두면 다음 부팅에 사진이 사라진다
        try {
            contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        } catch (e: Exception) {
            // 임시 권한만 받은 경우 — 이번 세션에서는 보인다
        }
        WallpaperArt.forgetPhoto()
        change(draft.copy(photo = uri.toString(), photoX = 0.5f, photoY = 0.5f))
    }

    private companion object {
        const val REQ_PHOTO = 7

        /** 이보다 낮은 화면은 미리보기를 고정하지 않고 전체를 스크롤한다(설계 4-6). */
        const val LOW_DP = 560
    }
}
