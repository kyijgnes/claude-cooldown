package com.kyijgnes.cooldown

import android.app.Activity
import android.content.Intent
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning

/**
 * 사용량 연결. 값을 어디서 받을지 정한다.
 *
 * - 본동작은 [클로드 앱 연결]: 폰의 클로드 「사용량」 위젯을 읽는다(`ClaudeWidget`). 시스템 허락 창에서
 *   한 번 허용하면 끝이고 서버도 PC 도 필요 없다. 클로드 앱이 없으면 단추가 `클로드 앱 설치 필요` 로 멈춘다.
 * - 접힌 칸 `PC 에서 받기`: 세 줄 순서와 [QR 찍기], 주소·키 직접 입력. 클로드 앱이 없으면 펼쳐진 채 선다.
 * - 연결됨: 상태 카드(`클로드 앱 연결됨`·`PC 연결됨` 또는 오류 문구).
 * - ★ **처음 연결에 성공하면 화면을 닫고 홈으로.** 이미 연결돼 있던 사람이 다시 한 것이면
 *   이 화면에 남아 상태 카드만 갱신한다. 홈은 돌아오면서 알림 권한을 한 번 묻는다.
 * - QR 스캐너가 실패하면 토스트 한 줄과 함께 직접 입력 칸이 저절로 펼쳐진다.
 *
 * 폰 기본 카메라로 찍어 들어오는 `claudecooldown://pair` 는 여기가 아니라 `MainActivity` 가 받는다.
 */
class ConnectActivity : Activity() {

    private lateinit var steps: View
    private lateinit var stateCard: View
    private lateinit var state: TextView
    private lateinit var stateTime: TextView
    private lateinit var scan: Button
    private lateinit var claude: Button
    private lateinit var pcBox: View
    private lateinit var pcArrow: View
    private lateinit var manual: View
    private lateinit var manualArrow: View
    private lateinit var url: EditText
    private lateinit var key: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_connect)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "사용량 연결"), 0)

        steps = findViewById(R.id.steps)
        stateCard = findViewById(R.id.stateCard)
        state = findViewById(R.id.state)
        stateTime = findViewById(R.id.stateTime)
        scan = findViewById(R.id.scan)
        claude = findViewById(R.id.claude)
        pcBox = findViewById(R.id.pcBox)
        pcArrow = findViewById(R.id.pcArrow)
        manual = findViewById(R.id.manual)
        manualArrow = findViewById(R.id.manualArrow)
        url = findViewById(R.id.url)
        key = findViewById(R.id.key)

        // 번호는 동그란 칩(sub 바탕). 그림 파일을 더 늘리지 않으려고 코드로 칠한다
        for (id in intArrayOf(R.id.step1, R.id.step2, R.id.step3)) {
            findViewById<View>(id).background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(getColor(R.color.sub))
            }
        }

        scan.setOnClickListener { scan() }
        claude.setOnClickListener { linkClaude() }
        findViewById<View>(R.id.pcToggle).setOnClickListener { openPc(pcBox.visibility != View.VISIBLE) }
        findViewById<View>(R.id.save).setOnClickListener { save() }
        findViewById<View>(R.id.manualToggle).setOnClickListener { openManual(manual.visibility != View.VISIBLE) }

        fillFields()
        if (!ClaudeWidget.available(this)) openPc(true)
    }

    override fun onResume() {
        super.onResume()
        show()
    }

    private fun show() {
        val byApp = Store.widgetId(this) != 0
        val paired = Store.paired(this)
        stateCard.visibility = if (byApp || paired) View.VISIBLE else View.GONE
        if (byApp || paired) {
            val err = Store.error(this)
            state.text = err.ifEmpty { if (byApp) "클로드 앱 연결됨" else "PC 연결됨" }
            state.setTextColor(getColor(if (err.isEmpty()) R.color.green else R.color.red))
            stateTime.text = MainActivity.timeLine(this)
        }
        // 클로드 앱이 붙어 있고 잘 읽히면 다시 누를 일이 없다. 오류면 다시 연결할 수 있게 둔다
        val has = ClaudeWidget.available(this)
        claude.visibility = if (byApp && Store.error(this).isEmpty()) View.GONE else View.VISIBLE
        claude.isEnabled = has
        claude.alpha = if (has) 1f else 0.4f
        claude.text = when {
            !has -> "클로드 앱 설치 필요"
            byApp -> "클로드 앱 다시 연결"
            else -> "클로드 앱 연결"
        }
        steps.visibility = if (paired) View.GONE else View.VISIBLE
        scan.text = if (paired) "다른 PC 의 QR 찍기" else "QR 찍기"
    }

    private fun openPc(open: Boolean) {
        pcBox.visibility = if (open) View.VISIBLE else View.GONE
        pcArrow.rotation = if (open) 270f else 90f
    }

    // ---------------------------------------------------------------- 클로드 앱

    private fun linkClaude() {
        val was = Store.linked(this)
        try {
            if (ClaudeWidget.link(this, REQ_CLAUDE)) connected(was, "클로드 앱과 연결됐어요")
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
        if (ClaudeWidget.finishLink(this, resultCode == RESULT_OK)) connected(was, "클로드 앱과 연결됐어요")
    }

    /** 직접 입력 칸에 지금 값을 넣어 둔다 (연결돼 있으면 펼쳤을 때 그 값이 보인다). */
    private fun fillFields() {
        url.setText(Store.url(this))
        key.setText(Store.key(this))
    }

    private fun openManual(open: Boolean) {
        manual.visibility = if (open) View.VISIBLE else View.GONE
        manualArrow.rotation = if (open) 270f else 90f
    }

    // ---------------------------------------------------------------- 연결

    private fun scan() {
        val options = GmsBarcodeScannerOptions.Builder()
            .setBarcodeFormats(Barcode.FORMAT_QR_CODE)
            .build()
        GmsBarcodeScanning.getClient(this, options).startScan()
            .addOnSuccessListener { code ->
                val raw = code.rawValue ?: return@addOnSuccessListener
                val was = Store.linked(this)
                if (Store.applyPairUri(this, Uri.parse(raw))) {
                    connected(was)
                } else {
                    toast("클로드 쿨다운 QR 이 아니에요")
                }
            }
            .addOnFailureListener {
                toast("QR 을 못 읽었어요")
                openPc(true)
                openManual(true)
            }
    }

    private fun save() {
        val u = Store.normalizeUrl(url.text.toString())
        val k = key.text.toString().trim()
        if (u.isEmpty()) {
            toast("서버 주소를 알아볼 수 없어요")
            return
        }
        if (k.length != 32) {
            toast("키는 32자리예요")
            return
        }
        val was = Store.linked(this)
        Store.setPair(this, u, k)
        connected(was)
    }

    /** 연결을 넣었다. 처음이면 닫고 홈으로, 다시 한 것이면 남아서 상태 카드를 갱신한다. */
    private fun connected(wasPaired: Boolean, said: String = "PC 와 연결됐어요") {
        toast(said)
        val app = applicationContext
        if (!wasPaired) {
            Thread { Refresher.refresh(app, press = true) }.start()
            finish()
            return
        }
        fillFields()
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
