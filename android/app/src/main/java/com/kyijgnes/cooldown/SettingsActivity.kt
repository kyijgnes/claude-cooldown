package com.kyijgnes.cooldown

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.kyijgnes.cooldown.update.NewVersion
import com.kyijgnes.cooldown.update.UpdateWorker

/**
 * 설정 (docs/모바일 UI 설계.md 4-5).
 *
 * 다른 화면으로 가는 행 둘(`사용량 연결` → [ConnectActivity], `캐릭터` → [BuddyActivity])과
 * 버전만 둔다. PC 원격 대기는 PC 위젯에서 켜고 끈다(2026-12-21 폰 스위치 뺌). 연결 입력·알림·위젯·배경화면은 홈과 연결 화면이,
 * 캐릭터 고르기·가져오기·빼기는 캐릭터 화면이 맡는다.
 */
class SettingsActivity : Activity() {

    private lateinit var pairValue: TextView
    private lateinit var buddyValue: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)

        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "설정"), 0)

        pairValue = findViewById(R.id.pair_value)
        buddyValue = findViewById(R.id.buddy_value)

        findViewById<LinearLayout>(R.id.pair_row).setOnClickListener {
            startActivity(Intent(this, ConnectActivity::class.java))
        }
        findViewById<LinearLayout>(R.id.buddy_row).setOnClickListener {
            startActivity(Intent(this, BuddyActivity::class.java))
        }

        findViewById<TextView>(R.id.version).text = "버전 ${NewVersion.mine(this)}"
        findViewById<Button>(R.id.check_update).setOnClickListener { checkUpdate() }
    }

    override fun onResume() {
        super.onResume()
        show()
    }

    /** 연결·캐릭터 화면에서 돌아올 때마다 값을 다시 맞춘다. */
    private fun show() {
        pairValue.text = when {
            Store.widgetId(this) != 0 -> "클로드 앱"
            Store.paired(this) -> "PC"
            else -> "연결 전"
        }
        pairValue.setTextColor(getColor(if (Store.linked(this)) R.color.green else R.color.red))
        buddyValue.text = BuddyPack.active(this) ?: BuddyPack.CLAUDI
    }

    // ---------------------------------------------------------------- 새 버전

    /** 지금 묻는다. 새 버전이 있으면 첫 화면으로 가서 바로 받는다(`Updater`). */
    private fun checkUpdate() {
        Thread {
            val ok = NewVersion.refresh(this, force = true)
            runOnUiThread {
                if (isFinishing) return@runOnUiThread
                val ver = NewVersion.pending(this)
                when {
                    ver != null -> startActivity(
                        Intent(this, MainActivity::class.java)
                            .setAction(UpdateWorker.ACTION)
                            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                    )
                    ok -> toast("최신 버전이에요")
                    else -> toast("확인하지 못했어요")
                }
            }
        }.start()
    }

    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()
}
