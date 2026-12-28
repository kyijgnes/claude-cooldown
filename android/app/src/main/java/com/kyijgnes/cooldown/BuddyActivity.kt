package com.kyijgnes.cooldown

import android.app.Activity
import android.content.Intent
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CompoundButton
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import com.kyijgnes.cooldown.dino.DinoView
import com.kyijgnes.cooldown.sense.Haptic
import com.kyijgnes.cooldown.widget.WidgetClaudi

/**
 * 캐릭터 화면 (2026-12-02, `docs/모바일 캐릭터 설계.md` 3·6절, 확정 결정).
 *
 * 위에서부터 **놀이터**(`BuddyStageView`) · **놀이 칸**(해 본 놀이는 칩이 채워지고, 누르면 그 놀이를 한 번 보여 줌) ·
 * **캐릭터 고르기**(가져온 캐릭터, 가져오기·빼기) · **반응** 스위치 하나(`진동` 기본 끔).
 *
 * - 가져온 캐릭터가 하나라도 있으면 고르는 칸에 클로디가 없다. 팩을 가져오면 바로 그 캐릭터가 서고,
 *   마지막 팩을 빼면 클로디로 돌아온다(12-28 사용자).
 * - 놀이터의 물건과 옷장은 이스터에그다. 칩·안내 문구·설정으로 알리지 않는다.
 * - 끌며 흔들거나 마구 두드려 기절하면 알이 나오고, 깨면 놀이터 자리가 공룡 점프 판이 된다(첫 화면과 같은 길).
 */
class BuddyActivity : Activity() {

    private lateinit var stage: BuddyStageView
    private lateinit var stageBox: FrameLayout
    private lateinit var plays: LinearLayout
    private lateinit var haptic: Switch
    private var board: DinoView? = null
    private var backCallback: Any? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_buddy)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, getString(R.string.buddy_title)), 0)

        stage = findViewById(R.id.stage)
        stageBox = findViewById(R.id.stage_box)
        stageBox.layoutParams.height = Ui.dp(this, stageHeight(resources.configuration.screenWidthDp))
        plays = findViewById(R.id.plays)
        haptic = findViewById(R.id.sw_haptic)

        stage.onNewPlay = { showPlays() }
        stage.mascot.onHatch = { startGame() }
        stage.onTap = { PetRefresh.tap(this, PetRefresh.Place.APP) }

        haptic.setOnCheckedChangeListener { _: CompoundButton, on: Boolean -> Haptic.setEnabled(this, on) }

        findViewById<Button>(R.id.buddy_import).setOnClickListener { pickPack() }
        findViewById<LinearLayout>(R.id.pack_row).setOnClickListener {
            startActivity(Intent(this, PackLinkActivity::class.java))
        }
        findViewById<Button>(R.id.buddy_remove).setOnClickListener {
            BuddyPack.active(this)?.let { name ->
                BuddyPack.remove(this, name)
                buddyChanged(getString(R.string.buddy_removed, name))
            }
        }
    }

    override fun onResume() {
        super.onResume()
        haptic.isChecked = Haptic.enabled(this)
        showPlays()
        showBuddy()
        val (text, color) = PackLinkActivity.status(this)
        findViewById<TextView>(R.id.pack_value).apply { this.text = text; setTextColor(getColor(color)) }
        val b = board
        if (b == null) stage.resume() else b.resume()
    }

    override fun onPause() {
        super.onPause()
        stage.pause()
        board?.pause()
        WidgetClaudi.follow(this)   // 갈아입고 나가면 위젯도 바로
    }

    // ---------------------------------------------------------------- 놀이 칸

    /** 놀이 이름 칩 다섯, 한 줄. 해 본 놀이는 채우고(`isSelected`), 안 해 본 놀이는 테두리만. */
    fun showPlays() {
        val done = BuddyPack.played(this)
        plays.removeAllViews()
        BuddyPack.PLAYS.forEachIndexed { i, play -> plays.addView(playChip(play, play in done, i > 0)) }
    }

    private fun playChip(play: String, done: Boolean, gap: Boolean) = TextView(this).apply {
        text = play
        tag = play
        isSelected = done
        gravity = Gravity.CENTER
        textSize = 14f
        setTextColor(getColor(if (done) R.color.bg else R.color.title))
        setPadding(Ui.dp(context, 6), Ui.dp(context, 12), Ui.dp(context, 6), Ui.dp(context, 12))
        background = GradientDrawable().apply {
            cornerRadius = Ui.dp(context, 12).toFloat()
            if (done) setColor(getColor(R.color.sub))
            else setStroke(Ui.dp(context, 1), getColor(R.color.faint))
        }
        foreground = obtainStyledAttributes(intArrayOf(android.R.attr.selectableItemBackground))
            .let { a -> a.getDrawable(0).also { a.recycle() } }
        setOnClickListener { if (board == null) stage.demo(play) }
        // 이름이 긴 칩이 조금 더 넓게 (글자를 키운 폰에서도 한 줄에 들어가게)
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            .apply { if (gap) marginStart = Ui.dp(context, 8) }
    }

    // ---------------------------------------------------------------- 캐릭터 고르기 (BuddyPack)

    /** 고르는 칸: 가져온 캐릭터들(하나도 없을 때만 클로디), 한 줄에 셋씩. 빼기 단추는 캐릭터를 골랐을 때만 눌린다. */
    private fun showBuddy() {
        val rows = findViewById<LinearLayout>(R.id.buddy_rows)
        rows.removeAllViews()
        val names = BuddyPack.names(this).ifEmpty { listOf(BuddyPack.CLAUDI) }
        val chosen = BuddyPack.active(this) ?: BuddyPack.CLAUDI
        names.chunked(3).forEachIndexed { i, part ->
            val row = LinearLayout(this)
            row.layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT,
            ).apply { if (i > 0) topMargin = Ui.dp(this@BuddyActivity, 8) }
            // 끝 줄이 덜 찼어도 칸 너비는 같게 (빈 칸을 채운다)
            val items = part.map { it to it } + List(3 - part.size) { "" to "" }
            Chips.fill(row, items, chosen) { pick ->
                if (pick.isEmpty()) return@fill
                BuddyPack.setActive(this, pick.takeIf { it != BuddyPack.CLAUDI })
                buddyChanged(null)
            }
            for (k in part.size until 3) row.getChildAt(k).visibility = View.INVISIBLE
            rows.addView(row)
        }
        val now = BuddyPack.active(this)
        val remove = findViewById<Button>(R.id.buddy_remove)
        remove.isEnabled = now != null
        remove.alpha = if (now != null) 1f else DISABLED_ALPHA
        remove.text = if (now != null) getString(R.string.buddy_remove, now) else getString(R.string.buddy_remove_none)
        val lacks = BuddyPack.current(this)?.let { BuddyPack.lacksNewMotions(it) } ?: false
        findViewById<TextView>(R.id.buddy_lacks).visibility = if (lacks) View.VISIBLE else View.GONE
    }

    private fun buddyChanged(note: String?, bad: Boolean = false) {
        val v = findViewById<TextView>(R.id.buddy_note)
        v.visibility = if (note == null) View.GONE else View.VISIBLE
        v.text = note ?: ""
        v.setTextColor(getColor(if (bad) R.color.red else R.color.label))
        showBuddy()
        Thread { Refresher.renderAll(this) }.start()   // 위젯 클로디 칸도 다시
    }

    @Deprecated("startActivityForResult 로 파일 고르기")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK_PACK || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        buddyChanged(getString(R.string.buddy_importing))
        Thread {
            val note = try {
                val was = BuddyPack.active(this)
                val got = BuddyPack.import(this, uri)
                if (was !in got) BuddyPack.setActive(this, got[0])   // 서 있던 캐릭터가 든 팩이면(새로 구운 팩) 그대로 둔다
                (if (got.size == 1) getString(R.string.buddy_got_one, got[0])
                else getString(R.string.buddy_got_many, got[0], got.size)) to false
            } catch (e: BuddyPack.PackError) {
                getString(R.string.buddy_import_failed, e.message ?: getString(R.string.buddy_not_pack)) to true
            } catch (e: Exception) {
                getString(R.string.buddy_import_failed, getString(R.string.buddy_not_pack)) to true
            }
            runOnUiThread { if (!isFinishing) buddyChanged(note.first, note.second) }
        }.start()
    }

    /** 파일 고르기 — 카톡·내 파일·드라이브 어디서 받은 zip 이든. */
    private fun pickPack() {
        val pick = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
        try {
            @Suppress("DEPRECATION")
            startActivityForResult(pick, PICK_PACK)
        } catch (e: Exception) {
            Toast.makeText(this, R.string.buddy_no_picker, Toast.LENGTH_SHORT).show()
        }
    }

    // ---------------------------------------------------------------- 공룡 점프 (알을 깨면)

    /** 알에서 깬 공룡이 놀이터 자리의 판으로 폴짝 — 첫 화면(`MainActivity.startGame`)과 같은 길. */
    private fun startGame() {
        if (board != null) return
        val prefs = getSharedPreferences(DINO_PREFS, MODE_PRIVATE)
        val v = DinoView(this, prefs.getInt(DINO_BEST, 0))
        v.board.onBest = { best -> prefs.edit().putInt(DINO_BEST, best).apply() }
        v.board.onExit = { stageBox.post { endGame() } }   // 그리는 중에 판을 치우지 않게 한 박자 뒤로
        val from = stage.mascot.hatchPoint()
        val at = IntArray(2)
        stage.getLocationOnScreen(at)
        v.introFromScreen = floatArrayOf(from[0] + at[0], from[1] + at[1], from[2])
        board = v
        stage.pause()
        stage.visibility = View.INVISIBLE
        stageBox.addView(v, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
        v.resume()
        holdBack(true)
    }

    /** 판을 접고 놀이터로 — 캐릭터가 펑 하고 돌아온다. */
    private fun endGame() {
        val v = board ?: return
        board = null
        v.pause()
        stageBox.removeView(v)
        stage.visibility = View.VISIBLE
        stage.resume()
        stage.mascot.unmorph()
        holdBack(false)
    }

    /** 판이 떠 있는 동안만 뒤로 가기가 판을 닫는다 (안드로이드 13 이상은 콜백, 그 아래는 `onBackPressed`). */
    private fun holdBack(on: Boolean) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return
        val dispatcher = onBackInvokedDispatcher
        if (on && backCallback == null) {
            val cb = android.window.OnBackInvokedCallback { endGame() }
            dispatcher.registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, cb)
            backCallback = cb
        } else if (!on) {
            (backCallback as? android.window.OnBackInvokedCallback)?.let { dispatcher.unregisterOnBackInvokedCallback(it) }
            backCallback = null
        }
    }

    @android.annotation.SuppressLint("GestureBackNavigation")   // 16+ 는 위 holdBack 이 받는다
    @Deprecated("안드로이드 12 이하 뒤로 가기")
    override fun onBackPressed() {
        if (board != null) { endGame(); return }
        @Suppress("DEPRECATION")
        super.onBackPressed()
    }

    companion object {
        const val PICK_PACK = 7

        /**
         * 놀이터 높이(dp). 캐릭터 칸이 화면 폭을 따라 커지므로 높이도 같이 키운다: 열린 옷장이 캐릭터 머리 위에 들어간다.
         * 넓은 화면은 옷장 옆에 캐릭터 자리가 있어 낮은 채로 둔다.
         */
        fun stageHeight(widthDp: Int): Int = if (widthDp in 361 until 520) widthDp * 300 / 360 else 300

        const val DISABLED_ALPHA = 0.4f
        const val DINO_PREFS = "dino"   // 배경화면·첫 화면과 같은 최고 기록
        const val DINO_BEST = "best"
    }
}
