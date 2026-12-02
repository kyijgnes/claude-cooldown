package com.kyijgnes.cooldown

import android.app.Activity
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning

/**
 * PC 연결 (docs/모바일 UI 설계.md 4-3·4-4). QR 찍기 · 주소·키 직접 입력 · 연결 상태.
 *
 * - 연결 전: 세 줄 순서(PC 에서 QR 이 어디 있나)와 [QR 찍기] 가 본동작.
 * - 연결됨: 상태 카드(`연결됨` 또는 오류 문구)와 [다른 PC 의 QR 찍기] 곁 단추.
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
    private lateinit var scan: View
    private lateinit var scanAgain: View
    private lateinit var manual: View
    private lateinit var manualArrow: View
    private lateinit var url: EditText
    private lateinit var key: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_connect)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "PC 연결"), 0)

        steps = findViewById(R.id.steps)
        stateCard = findViewById(R.id.stateCard)
        state = findViewById(R.id.state)
        stateTime = findViewById(R.id.stateTime)
        scan = findViewById(R.id.scan)
        scanAgain = findViewById(R.id.scanAgain)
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
        scanAgain.setOnClickListener { scan() }
        findViewById<View>(R.id.save).setOnClickListener { save() }
        findViewById<View>(R.id.manualToggle).setOnClickListener { openManual(manual.visibility != View.VISIBLE) }

        fillFields()
    }

    override fun onResume() {
        super.onResume()
        show()
    }

    private fun show() {
        val paired = Store.paired(this)
        steps.visibility = if (paired) View.GONE else View.VISIBLE
        stateCard.visibility = if (paired) View.VISIBLE else View.GONE
        scan.visibility = if (paired) View.GONE else View.VISIBLE
        scanAgain.visibility = if (paired) View.VISIBLE else View.GONE
        if (paired) {
            val err = Store.error(this)
            state.text = err.ifEmpty { "연결됨" }
            state.setTextColor(getColor(if (err.isEmpty()) R.color.green else R.color.red))
            stateTime.text = MainActivity.timeLine(this)
        }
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
                val was = Store.paired(this)
                if (Store.applyPairUri(this, Uri.parse(raw))) {
                    connected(was)
                } else {
                    toast("클로드 쿨다운 QR 이 아니에요")
                }
            }
            .addOnFailureListener {
                toast("QR 을 못 읽었어요")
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
        val was = Store.paired(this)
        Store.setPair(this, u, k)
        connected(was)
    }

    /** 연결을 넣었다. 처음이면 닫고 홈으로, 다시 한 것이면 남아서 상태 카드를 갱신한다. */
    private fun connected(wasPaired: Boolean) {
        toast("PC 와 연결됐어요")
        val app = applicationContext
        if (!wasPaired) {
            Thread { Refresher.refresh(app) }.start()
            finish()
            return
        }
        fillFields()
        show()
        Thread {
            Refresher.refresh(app)
            runOnUiThread { if (!isFinishing) show() }
        }.start()
    }

    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()
}
