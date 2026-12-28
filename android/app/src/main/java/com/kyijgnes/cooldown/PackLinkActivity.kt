package com.kyijgnes.cooldown

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.kyijgnes.cooldown.update.PackSync
import com.kyijgnes.cooldown.update.PackWorker
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * PC 에서 자동으로 받기. PC 가 올리는 내 비공개 저장소를 한 번 이어 두는 자리다(`PackSync`).
 *
 * - 연결 전: [깃허브에서 토큰 만들기]가 이름·기한·권한이 채워진 만들기 화면을 연다. 만든 토큰을 붙여 넣고 [연결].
 *   저장소 이름은 토큰으로 찾는다. 못 찾았을 때만 이름 칸이 나온다.
 * - 연결 뒤: 상태 · 마지막으로 받은 때 · 저장소, [지금 받기] · [연결 끊기]. 토큰이 만료됐으면 붙여 넣는 칸이 다시 나온다.
 * - ★ 토큰은 칸에서 바로 넘기고 비운다. 화면·로그·저장된 화면 상태 어디에도 안 남긴다.
 */
class PackLinkActivity : Activity() {

    private lateinit var token: EditText
    private lateinit var repoName: EditText
    private lateinit var connect: Button
    private lateinit var now: Button
    private var connecting = false
    private val tick = Runnable { show() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_pack_link)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, getString(R.string.pack_title)), 0)

        token = findViewById(R.id.token)
        token.typeface = Typeface.DEFAULT   // 비밀번호 칸은 안내 글자까지 고정폭으로 나온다
        repoName = findViewById(R.id.repo_name)
        connect = findViewById(R.id.connect)
        now = findViewById(R.id.now)
        findViewById<Button>(R.id.make).setOnClickListener { openGithub() }
        connect.setOnClickListener { link() }
        now.setOnClickListener { pull(manual = true) }
        findViewById<Button>(R.id.cut).setOnClickListener {
            AlertDialog.Builder(this).setMessage(R.string.pack_cut_ask)
                .setPositiveButton(R.string.pack_cut) { _, _ -> cut() }
                .setNegativeButton(R.string.pack_cancel, null).show()
        }
    }

    override fun onResume() {
        super.onResume()
        show()
    }

    override fun onPause() {
        super.onPause()
        now.removeCallbacks(tick)
    }

    private fun show() {
        now.removeCallbacks(tick)
        val v = PackSync.view(this)
        val (text, color) = status(this)
        findViewById<TextView>(R.id.state).apply { this.text = text; setTextColor(getColor(color)) }
        line(R.id.time, v?.let { if (it.at > 0) getString(R.string.pack_at, timeText(it.at)) else getString(R.string.pack_never) }
            ?.takeIf { it != text })
        line(R.id.repo, v?.repo)
        val form = v == null || v.trouble == PackSync.Trouble.RELINK && !PackSync.busy
        findViewById<View>(R.id.form).visibility = if (form) View.VISIBLE else View.GONE
        findViewById<View>(R.id.cut).visibility = if (v != null) View.VISIBLE else View.GONE
        now.visibility = if (v != null && !form) View.VISIBLE else View.GONE
        enable(now, !PackSync.busy)
        enable(connect, !connecting)
        connect.setText(if (connecting) R.string.pack_connecting else R.string.pack_connect)
        if (PackSync.busy) now.postDelayed(tick, 300)
    }

    private fun line(id: Int, text: String?) = findViewById<TextView>(id).run {
        this.text = text ?: ""
        visibility = if (text.isNullOrEmpty()) View.GONE else View.VISIBLE
    }

    private fun enable(b: Button, on: Boolean) {
        b.isEnabled = on
        b.alpha = if (on) 1f else BuddyActivity.DISABLED_ALPHA
    }

    // ---------------------------------------------------------------- 하는 일

    private fun link() {
        val typed = token.text.toString()
        val name = repoName.text.toString()
        connecting = true
        line(R.id.note, null)
        show()
        val app = applicationContext
        Thread {
            val got = PackSync.connect(app, typed, name)
            runOnUiThread {
                connecting = false
                if (!isFinishing) linked(got)
            }
        }.start()
    }

    internal fun linked(got: PackSync.Linked) {
        if (got == PackSync.Linked.NO_REPO) repoName.visibility = View.VISIBLE   // 토큰은 맞으니 칸에 그대로 둔다
        line(R.id.note, when (got) {
            PackSync.Linked.OK -> null
            PackSync.Linked.NOT_TOKEN -> getString(R.string.pack_err_token)
            PackSync.Linked.REFUSED -> getString(R.string.pack_err_refused)
            PackSync.Linked.NO_REPO -> getString(R.string.pack_err_repo)
            PackSync.Linked.NET -> getString(R.string.pack_net)
            PackSync.Linked.NO_KEY -> getString(R.string.pack_err_key)
        })
        if (got == PackSync.Linked.OK) {
            token.text.clear()
            repoName.text.clear()
            repoName.visibility = View.GONE
            pull(manual = true)
        } else show()
    }

    private fun pull(manual: Boolean) {
        val app = applicationContext
        val t = Thread {
            if (!PackSync.run(app, manual)) PackWorker.start(app)
            runOnUiThread { if (!isFinishing) show() }
        }
        t.start()
        now.postDelayed(tick, 100)
    }

    private fun cut() {
        PackSync.disconnect(this)
        PackWorker.cancel(this)
        show()
    }

    private fun openGithub() {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(MAKE_TOKEN)))
        } catch (e: Exception) {
            Toast.makeText(this, "브라우저를 못 열었어요", Toast.LENGTH_SHORT).show()
        }
    }

    companion object {
        /** 이름·기한(1년)·Contents 읽기가 채워진 만들기 화면. 저장소만 사람이 고른다. ★ 기한은 365 까지다. 넘으면 깃허브가 물리고 30일로 바꾼다. */
        const val MAKE_TOKEN =
            "https://github.com/settings/personal-access-tokens/new?name=cooldown-phone&expires_in=365&contents=read"

        private fun timeText(at: Long): String = SimpleDateFormat("M월 d일 HH:mm", Locale.KOREA).format(Date(at))

        /** 지금 상태 한 줄과 색. 캐릭터 화면의 줄도 같은 글을 쓴다. */
        fun status(ctx: Context): Pair<String, Int> {
            val v = PackSync.view(ctx) ?: return ctx.getString(R.string.pack_off) to R.color.label
            if (PackSync.busy) {
                val p = PackSync.progress
                return when {
                    p < 0 -> ctx.getString(R.string.pack_checking)
                    p < 100 -> ctx.getString(R.string.pack_getting, p)
                    else -> ctx.getString(R.string.pack_unpacking)
                } to R.color.title
            }
            return when {
                v.trouble == PackSync.Trouble.RELINK -> ctx.getString(R.string.pack_relink) to R.color.red
                v.waiting -> ctx.getString(R.string.pack_wait) to R.color.title
                v.trouble == PackSync.Trouble.PACK -> ctx.getString(R.string.pack_failed, v.why) to R.color.red
                v.trouble == PackSync.Trouble.NO_PACK -> ctx.getString(R.string.pack_none) to R.color.title
                v.trouble == PackSync.Trouble.NET -> ctx.getString(R.string.pack_net) to R.color.red
                v.at > 0 -> ctx.getString(R.string.pack_at, timeText(v.at)) to R.color.green
                else -> ctx.getString(R.string.pack_on) to R.color.green
            }
        }
    }
}
