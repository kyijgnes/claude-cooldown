package com.kyijgnes.cooldown

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

/**
 * 사용량 연결. 폰의 클로드 「사용량」 위젯을 읽게 한다(`ClaudeWidget`). 길은 이것 하나다.
 *
 * - 상태 카드: `클로드 앱 연결 전` · `클로드 앱 연결됨` · 오류 문구.
 * - 단추 하나: [클로드 앱 연결]. 시스템 허락 창에서 한 번 허용하면 끝이다. 클로드 앱이 없거나 위젯이 없는
 *   옛 버전이면 [클로드 앱 설치]·[클로드 앱 업데이트] 로 바뀌어 플레이스토어를 연다. 잘 읽히는 중이면 없다.
 * - ★ **처음 연결에 성공하면 화면을 닫고 홈으로.** 이미 연결돼 있던 사람이 다시 한 것이면
 *   이 화면에 남아 상태 카드만 갱신한다. 홈은 돌아오면서 알림 권한을 한 번 묻는다.
 */
class ConnectActivity : Activity() {

    private lateinit var state: TextView
    private lateinit var stateTime: TextView
    private lateinit var claude: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_connect)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "사용량 연결"), 0)

        state = findViewById(R.id.state)
        stateTime = findViewById(R.id.stateTime)
        claude = findViewById(R.id.claude)
        claude.setOnClickListener {
            if (ClaudeWidget.available(this)) linkClaude() else openStore()
        }
    }

    override fun onResume() {
        super.onResume()
        show()
    }

    private fun show() {
        val linked = Store.linked(this)
        val err = Store.error(this)
        val color = when {
            !linked -> R.color.title
            err.isEmpty() -> R.color.green
            else -> R.color.red
        }
        state.text = if (linked) err.ifEmpty { "클로드 앱 연결됨" } else "클로드 앱 연결 전"
        state.setTextColor(getColor(color))
        // 연결 전이면 예전에 받아 둔 값이 얼마나 됐는지만 (없으면 빈 줄을 남기지 않는다)
        stateTime.text = if (linked) MainActivity.timeLine(this)
            else Store.snapshot(this).ageText(System.currentTimeMillis())
        stateTime.visibility = if (stateTime.text.isEmpty()) View.GONE else View.VISIBLE

        // 잘 읽히면 다시 누를 일이 없다. 오류면 다시 연결할 수 있게 둔다
        claude.visibility = if (linked && err.isEmpty()) View.GONE else View.VISIBLE
        claude.text = when {
            !ClaudeWidget.installed(this) -> "클로드 앱 설치"
            !ClaudeWidget.available(this) -> "클로드 앱 업데이트"
            linked -> "클로드 앱 다시 연결"
            else -> "클로드 앱 연결"
        }
    }

    // ---------------------------------------------------------------- 연결

    private fun openStore() {
        try {
            ClaudeWidget.openStore(this)
        } catch (e: Exception) {   // 브라우저도 없는 기기
            toast("플레이스토어를 못 열었어요")
        }
    }

    private fun linkClaude() {
        val was = Store.linked(this)
        try {
            if (ClaudeWidget.link(this, REQ_CLAUDE)) connected(was)
        } catch (e: Exception) {   // 허락 창이 없는 기기
            toast("이 폰에서는 연결할 수 없어요")
        }
    }

    @Deprecated("프레임워크 Activity 라 결과를 여기로 받는다")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQ_CLAUDE) return
        val was = Store.linked(this)
        if (ClaudeWidget.finishLink(this, resultCode == RESULT_OK)) connected(was)
    }

    /** 연결됐다. 처음이면 닫고 홈으로, 다시 한 것이면 남아서 상태 카드를 갱신한다. */
    private fun connected(wasLinked: Boolean) {
        toast("클로드 앱과 연결됐어요")
        val app = applicationContext
        if (!wasLinked) {
            Thread { Refresher.refresh(app, press = true) }.start()
            finish()
            return
        }
        show()
        Thread {
            Refresher.refresh(app, press = true)
            runOnUiThread { if (!isFinishing) show() }
        }.start()
    }

    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()

    private companion object {
        const val REQ_CLAUDE = 31
    }
}
