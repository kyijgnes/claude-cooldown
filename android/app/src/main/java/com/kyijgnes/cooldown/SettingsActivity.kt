package com.kyijgnes.cooldown

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.CompoundButton
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import com.kyijgnes.cooldown.update.NewVersion
import com.kyijgnes.cooldown.update.UpdateWorker

/**
 * 설정 (docs/모바일 UI 설계.md 4-5).
 *
 * 다른 화면으로 가는 행 둘(`PC 연결` → [ConnectActivity], `캐릭터` → [BuddyActivity])과
 * 클로드 코드 원격 스위치, 버전만 둔다. 연결 입력·알림·위젯·배경화면은 홈과 연결 화면이,
 * 캐릭터 고르기·가져오기·빼기는 캐릭터 화면이 맡는다.
 */
class SettingsActivity : Activity() {

    private lateinit var pairValue: TextView
    private lateinit var buddyValue: TextView
    private lateinit var remote: Switch
    private lateinit var remoteState: TextView
    // 화면이 보여 주고 있는 값으로 스위치를 맞출 때는 리스너가 돌면 안 된다.
    // 안 그러면 '읽어서 맞춘 것' 이 '사람이 누른 것' 으로 처리돼 서버에 도로 쓴다.
    private var remoteQuiet = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)

        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "설정"), 0)

        pairValue = findViewById(R.id.pair_value)
        buddyValue = findViewById(R.id.buddy_value)
        remote = findViewById(R.id.remote)
        remoteState = findViewById(R.id.remote_state)

        findViewById<LinearLayout>(R.id.pair_row).setOnClickListener {
            startActivity(Intent(this, ConnectActivity::class.java))
        }
        findViewById<LinearLayout>(R.id.buddy_row).setOnClickListener {
            startActivity(Intent(this, BuddyActivity::class.java))
        }

        findViewById<TextView>(R.id.version).text = "버전 ${NewVersion.mine(this)}"
        findViewById<Button>(R.id.check_update).setOnClickListener { checkUpdate() }

        remote.setOnCheckedChangeListener { _: CompoundButton, on: Boolean ->
            if (remoteQuiet) return@setOnCheckedChangeListener
            setRemote(on)
        }
    }

    override fun onResume() {
        super.onResume()
        show()
        askRemote()
    }

    /** 연결·캐릭터 화면에서 돌아올 때마다 값을 다시 맞춘다. */
    private fun show() {
        val paired = Store.paired(this)
        pairValue.text = if (paired) "연결됨" else "연결 전"
        pairValue.setTextColor(getColor(if (paired) R.color.green else R.color.red))
        buddyValue.text = BuddyPack.active(this) ?: BuddyPack.CLAUDI
        // 연결 전에는 원격 스위치를 못 누른다. 까닭은 상태 줄 `PC 연결 전` 이 말한다.
        remote.isEnabled = paired
    }

    // ---------------------------------------------------------------- 클로드 코드 원격

    /**
     * PC 위젯이 `claude rc` 를 들고 있어야 폰에서 새 세션이 열린다. 그걸 여기서 켜고 끈다.
     *
     * ★ **곧바로 켜지지 않는다.** 우리는 릴레이에 '이렇게 해 달라' 를 적어 둘 뿐이고,
     *   PC 위젯이 2분마다 그걸 읽어 따라간다. 그래서 누른 직후 상태 줄은 `PC 에 전하는 중`
     *   이고, 실제로 켜지면 그때 `PC 대기 중` 으로 바뀐다. 거짓말을 하지 않으려는 것이다.
     */
    private fun setRemote(on: Boolean) {
        if (!Store.paired(this)) {
            // 스위치가 꺼져 있어 여기 올 일은 없지만, 오면 화면만 되돌린다
            showRemote(null, sending = false)
            return
        }
        val base = Store.url(this)
        val k = Store.key(this)
        showRemote(null, sending = true)
        Thread {
            val ok = RemoteRelay.setWant(base, k, on)
            runOnUiThread { if (!ok) toast("PC 에 전하지 못했어요") }
            if (ok) askRemote() else askRemoteNow(base, k)
        }.start()
    }

    /** 릴레이에서 지금 상태를 읽어 스위치·상태 줄을 맞춘다. */
    private fun askRemote() {
        if (!Store.paired(this)) {
            showRemote(null, sending = false)
            return
        }
        val base = Store.url(this)
        val k = Store.key(this)
        Thread { askRemoteNow(base, k) }.start()
    }

    /** 일하는 스레드에서 부른다. */
    private fun askRemoteNow(base: String, k: String) {
        val st = RemoteRelay.fetch(base, k)
        runOnUiThread { if (!isFinishing) showRemote(st, sending = false) }
    }

    private fun showRemote(st: RemoteRelay.Status?, sending: Boolean) {
        remoteQuiet = true
        remote.isChecked = st?.want == "on"
        remoteQuiet = false

        // 상태 줄은 **한 줄 명사형**. 무엇이 잘못됐나가 아니라 지금 어떤가를 적는다.
        val fail = !sending && st != null && st.state == "fail"
        remoteState.text = when {
            sending -> "PC 에 전하는 중"
            st == null -> if (Store.paired(this)) "PC 상태 모름" else "PC 연결 전"
            st.state == "fail" -> "PC 에서 켜기 실패"
            st.stale -> "PC 응답 없음 · PC 쿨다운 꺼짐"
            st.state == "on" -> "PC 대기 중"
            st.want == "on" -> "PC 에 전하는 중"  // 원하는 건 켜기인데 PC 가 아직 안 따라왔다
            else -> "꺼짐"
        }
        remoteState.setTextColor(getColor(if (fail) R.color.red else R.color.label))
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
