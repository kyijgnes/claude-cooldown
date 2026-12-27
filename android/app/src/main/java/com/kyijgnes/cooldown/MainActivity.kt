package com.kyijgnes.cooldown

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.text.format.DateFormat
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.TextView
import com.kyijgnes.cooldown.dino.DinoView
import com.kyijgnes.cooldown.update.NewVersion
import com.kyijgnes.cooldown.update.UpdateWorker
import com.kyijgnes.cooldown.update.Updater
import com.kyijgnes.cooldown.wallpaper.WallpaperArt
import com.kyijgnes.cooldown.widget.WidgetClaudi
import com.kyijgnes.cooldown.work.RefreshWorker
import com.kyijgnes.cooldown.work.ResetAlarm

/**
 * 홈 (docs/모바일 UI 설계.md 4-1·4-2). 위에서 아래로 지금 값 → 「보이는 곳」(`PlacesSection`) → 설정.
 *
 * ★ **사용량이 연결 안 돼 있으면 그것부터 하게 만든다.** 게이지·상태 줄·보이는 곳 대신
 *   `사용량 연결 전` 카드와 [사용량 연결하기] 가 서고, 앱을 켤 때 한 번은 연결 화면(`ConnectActivity`)으로
 *   곧장 보낸다. 연결 전에는 새로고침할 것도 없다.
 *   예전에 받아 둔 값이 있으면(PC 로만 연결했던 폰) 게이지와 보이는 곳은 그대로 두고 카드만 얹는다.
 * ★ 연결된 뒤 홈으로 돌아오면 시스템 알림 권한 창을 **한 번만** 띄운다(`Store.askedNotify`).
 *   알림 스위치 기본값이 켜짐이라 안 물으면 안드로이드 13+ 에서 상태바에 아무것도 안 뜬다.
 *
 * 제목 옆에 클로디가 산다(`ClaudiView`). **기절시키면 알이 굴러 나오고, 깨면 게이지 자리가
 * 공룡 점프 판이 된다**(새 화면을 띄우지 않는다). ✕ · 뒤로 가기 · 20초 그대로 두면 게이지로 돌아온다.
 * 홈 화면 배경화면에서도 같은 길로 바로 한다(`CooldownWallpaperService`).
 */
class MainActivity : Activity() {

    private lateinit var gauge: ImageView
    private lateinit var status: TextView
    private lateinit var connect: Button
    private lateinit var refresh: Button
    private lateinit var statusRow: View
    private lateinit var unlinked: View
    private lateinit var unlinkedText: TextView
    private lateinit var placesBox: View
    private lateinit var places: PlacesSection
    private lateinit var newVersion: Button
    private lateinit var claudi: ClaudiView
    private lateinit var stage: FrameLayout

    /** 공룡 점프 판 — 떠 있는 동안만 있다 (게이지 자리에 얹힌다). */
    private var board: DinoView? = null

    /** 판이 떠 있는 동안 뒤로 가기를 받는 것 (안드로이드 13+ 의 `OnBackInvokedCallback`). */
    private var backCallback: Any? = null

    /** 이번에 앱을 켠 뒤 연결 화면으로 한 번 보냈나 (계속 튕겨 나가지 않게). */
    private var sentToConnect = false

    /** 새로고침이 도는 중 (단추 글자 `불러오는 중`, 못 누름). */
    private var loading = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        Ui.fitBars(findViewById(R.id.root))

        gauge = findViewById(R.id.gauge)
        status = findViewById(R.id.status)
        connect = findViewById(R.id.connect)
        refresh = findViewById(R.id.refresh)
        claudi = findViewById(R.id.claudi)
        stage = findViewById(R.id.stage)
        statusRow = findViewById(R.id.statusRow)
        unlinked = findViewById(R.id.unlinked)
        unlinkedText = findViewById(R.id.unlinkedText)
        placesBox = findViewById(R.id.places)
        places = PlacesSection(this, placesBox)
        claudi.mascot.onHatch = { startGame() }
        claudi.onTap = { petReload() }

        connect.setOnClickListener { openConnect() }
        refresh.setOnClickListener { reload(press = true) }
        // 오류일 때 상태 줄을 누르면 연결 화면으로 (그때만 누를 수 있다. showValues)
        status.setOnClickListener { openConnect() }
        findViewById<View>(R.id.options).setOnClickListener { openOptions() }
        newVersion = findViewById(R.id.newVersion)
        newVersion.setOnClickListener { startUpdate() }

        Store.dropOldPair(this)
        RefreshWorker.schedule(this)
        ResetAlarm.schedule(this)
        UpdateWorker.schedule(this)
        // 새 버전 알림을 눌러 왔다 (화면을 돌려 다시 만들어질 때는 또 하지 않는다)
        if (savedInstanceState == null && intent?.action == UpdateWorker.ACTION) startUpdate()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        showValues()
        if (intent.action == UpdateWorker.ACTION) startUpdate()
    }

    override fun onPause() {
        super.onPause()
        claudi.pause()
        board?.pause()
        WidgetClaudi.follow(this)   // 파먹거나 벗고 나가면 위젯도 바로
    }

    override fun onResume() {
        super.onResume()
        if (board == null) claudi.resume() else board?.resume()
        // ★ **켤 때마다** 쓰던 배경화면을 다시 뜬다. onCreate 에서만 하면 앱이 뒤에 살아
        //   있을 때 배경을 바꿔도 안 따라온다(실제로 옛 그림이 남았다).
        seedWallpaper()
        showValues()
        Updater.resume(this)   // 「출처를 알 수 없는 앱」 허용하고 돌아왔으면 설치를 이어 간다
        Thread {   // 쿨다운 새 버전 — 켤 때는 한 시간에 한 번만 묻는다
            if (NewVersion.refresh(this)) runOnUiThread { if (!isFinishing) showValues() }
            if (NewVersion.pending(this) == null) {
                Updater.cleanup(this)
                UpdateWorker.clear(this)
            }
        }.start()
        if (!Store.linked(this)) {
            if (!sentToConnect) {
                sentToConnect = true
                openConnect()
            }
            return
        }
        askNotifyOnce()
        reload(press = ClaudeWidget.oldEnough(this))
    }

    /**
     * 연결된 상태로 홈에 왔을 때 시스템 알림 권한 창을 한 번 (앱 문구 없음).
     * 안드로이드 13+ · 알림 스위치 켜짐 · 권한 없음 · 아직 안 물어봄, 넷 다일 때만.
     */
    private fun askNotifyOnce() {
        if (Build.VERSION.SDK_INT < 33) return
        if (!Store.notifyOn(this) || Store.askedNotify(this)) return
        if (PlacesSection.notificationsAllowed(this)) return
        Store.setAskedNotify(this)
        PlacesSection.askNotificationPermission(this)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray,
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == PlacesSection.REQ_NOTIFY) places.onPermissionResult()
    }

    // ---------------------------------------------------------------- 공룡 점프

    /**
     * 알이 깨졌다 — **게이지 자리가 판이 된다.** 게이지는 자리만 지키고(INVISIBLE)
     * 판이 그 크기를 그대로 쓴다(판은 세로 가운데). 연결 전이라 게이지가 없으면 판 비율대로 선다.
     * 클로디는 판 속으로 들어갔으니 제목 옆에서는 숨는다.
     */
    private fun startGame() {
        if (board != null) return
        val prefs = getSharedPreferences(DINO_PREFS, MODE_PRIVATE)
        val v = DinoView(this, prefs.getInt(DINO_BEST, 0))
        v.board.onBest = { best -> prefs.edit().putInt(DINO_BEST, best).apply() }
        v.board.onExit = { stage.post { endGame() } }   // 그리는 중에 판을 치우지 않게 한 박자 뒤로
        // 알에서 깬 공룡이 제목 옆에서 게이지 자리의 판으로 폴짝 — 그 자리를 화면 좌표로 넘긴다
        val from = claudi.mascot.hatchPoint()
        val at = IntArray(2)
        claudi.getLocationOnScreen(at)
        v.introFromScreen = floatArrayOf(from[0] + at[0], from[1] + at[1], from[2])
        board = v
        claudi.pause()
        claudi.visibility = View.INVISIBLE
        stage.addView(v, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
        showValues()
        v.resume()
        holdBack(true)
    }

    /** 판을 접고 게이지로 — 클로디가 펑 하고 돌아온다. */
    private fun endGame() {
        val v = board ?: return
        board = null
        v.pause()
        stage.removeView(v)
        claudi.visibility = View.VISIBLE
        claudi.resume()
        claudi.mascot.unmorph()
        showValues()
        holdBack(false)
    }

    /**
     * 뒤로 가기로 판을 닫는다. ★ **안드로이드 16(API 36)+ 에 targetSdk 36 이면 뒤로 가기 제스처가
     * `onBackPressed` 를 부르지 않는다**(예측형 뒤로 가기가 기본으로 켜진다). 그래서 판이 떠 있는
     * 동안만 `OnBackInvokedCallback` 을 걸어 둔다(없으면 앱이 통째로 닫힌다. 릴리스 린트가 잡았다).
     * 13~15 에서 따로 켜지 않은 앱은 그 콜백 대신 아래 `onBackPressed` 가 불린다.
     */
    private fun holdBack(on: Boolean) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return
        val dispatcher = onBackInvokedDispatcher
        if (on && backCallback == null) {
            val cb = android.window.OnBackInvokedCallback { endGame() }
            dispatcher.registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, cb)
            backCallback = cb
        } else if (!on) {
            (backCallback as? android.window.OnBackInvokedCallback)?.let {
                dispatcher.unregisterOnBackInvokedCallback(it)
            }
            backCallback = null
        }
    }

    /** 안드로이드 12 이하와, 13~15 에서 예측형 뒤로 가기를 안 켠 경우 — 여기로 온다. */
    @SuppressLint("GestureBackNavigation")   // 16+ 는 위 holdBack 이 받는다
    @Deprecated("16+ 는 holdBack 의 OnBackInvokedCallback 이 받는다")
    override fun onBackPressed() {
        if (board != null) endGame() else @Suppress("DEPRECATION") super.onBackPressed()
    }

    /** 새 버전 APK 를 받아 설치 화면까지 (`Updater`). */
    private fun startUpdate() {
        if (NewVersion.pending(this) == null) return
        UpdateWorker.clear(this)
        Updater.start(this) { if (!isFinishing) showValues() }
    }

    private fun openOptions() {
        startActivity(Intent(this, SettingsActivity::class.java))
    }

    private fun openConnect() {
        startActivity(Intent(this, ConnectActivity::class.java))
    }

    // ---------------------------------------------------------------- 화면

    private fun showValues() {
        val linked = Store.linked(this)
        val snap = Store.snapshot(this)
        val has = linked || snap.updatedAt > 0   // 보여 줄 값이 있나
        unlinked.visibility = if (linked) View.GONE else View.VISIBLE
        statusRow.visibility = if (linked) View.VISIBLE else View.GONE
        placesBox.visibility = if (has) View.VISIBLE else View.GONE
        gauge.visibility = when {
            board != null -> if (has) View.INVISIBLE else View.GONE   // 판이 그 자리를 쓰는 중
            has -> View.VISIBLE
            else -> View.GONE
        }

        if (has) {
            drawGauge()
            places.show()
        }
        if (!linked) {
            val age = snap.ageText(System.currentTimeMillis())
            unlinkedText.text = if (age.isEmpty()) "사용량 연결 전" else "사용량 연결 전 · $age"
        }
        if (linked) {
            val err = Store.error(this).isNotEmpty()
            status.text = statusLine(this)
            status.setTextColor(getColor(if (err) R.color.red else R.color.label))
            status.isClickable = err
        }
        refresh.isEnabled = !loading
        refresh.alpha = if (loading) 0.4f else 1f
        refresh.text = if (loading) "불러오는 중" else "새로고침"

        val ver = NewVersion.pending(this)
        newVersion.visibility = if (ver != null) View.VISIBLE else View.GONE
        if (ver != null) {
            newVersion.text = Updater.label(ver)
            // 연결 전에는 [사용량 연결하기] 가 본동작이다. 채운 단추는 한 화면에 하나만
            newVersion.setBackgroundResource(if (linked) R.drawable.btn_primary else R.drawable.btn_secondary)
            newVersion.setTextColor(getColor(if (linked) R.color.bg else R.color.title))
        }
    }

    private fun drawGauge() {
        val w = gauge.width
        if (w == 0) {
            gauge.post { drawGauge() }
            return
        }
        val now = System.currentTimeMillis()
        val snap = Store.snapshot(this).settled(now)
        gauge.setImageBitmap(GaugeRenderer.wide(this, w, (w * 0.32f).toInt(), snap, now, card = false, trim = true))
    }

    // ---------------------------------------------------------------- 동작

    private fun reload(press: Boolean = false) {
        if (loading) return
        loading = true
        showValues()
        Thread {
            Refresher.refresh(this, press)
            runOnUiThread {
                loading = false
                if (!isFinishing) showValues()
            }
        }.start()
    }

    /** 캐릭터를 눌렀다. 새로고침 단추를 누른 것과 같되 연달아 눌러도 한 번이고 오류를 안 띄운다(`PetRefresh`). */
    private fun petReload() {
        if (loading) return
        loading = PetRefresh.tap(this, PetRefresh.Place.APP) {
            loading = false
            if (!isFinishing) showValues()
        }
        if (loading) showValues()
    }

    /**
     * 기본 배경은 **쓰던 배경화면 + 미터기**다. 그러려면 우리 라이브 배경화면이 걸리기 전에
     * 지금 배경화면을 떠 놔야 한다 — 걸린 뒤엔 '지금 배경화면'이 우리다.
     * 못 떠 와도 그만이다(상어로 내려간다).
     *
     * ★ **직접 고른 사진은 건드리지 않는다.** 떠 둔 배경화면을 쓰는 중일 때만 새 그림으로
     *   바꿔 끼운다(주소는 그대로라 그림 캐시를 비워 줘야 새 배경이 보인다).
     */
    private fun seedWallpaper() {
        Thread {
            val uri = WallpaperGrab.ensure(this)
            if (uri.isEmpty()) return@Thread
            val look = Look.read(this)
            if (look.photo.isNotEmpty() && look.photo != uri) return@Thread   // 고른 사진
            if (look.photo.isEmpty()) Look.write(this, look.copy(photo = uri))
            WallpaperArt.forgetPhoto()
        }.start()
    }

    companion object {
        private const val DINO_PREFS = "dino"
        private const val DINO_BEST = "best"

        /**
         * 상태 줄 한 줄. 평소 `12:30 갱신 · 마지막 값 3시간 전`, 오류면 `클로드 앱 로그인 필요 · 12:30 시도`.
         * 홈과 연결 화면이 같이 쓴다.
         */
        fun statusLine(ctx: android.content.Context): String {
            val err = Store.error(ctx)
            return if (err.isNotEmpty()) "$err · ${timeLine(ctx)}" else timeLine(ctx)
        }

        /** 오류 문구를 뺀 시각 줄: `12:30 갱신 · 마지막 값 3시간 전`, 오류면 `12:30 시도`. */
        fun timeLine(ctx: android.content.Context): String {
            // 값은 읽은 때가 아니라 클로드 앱이 받은 때를 적는다
            val snap = Store.snapshot(ctx)
            val err = Store.error(ctx).isNotEmpty()
            val at = if (err) Store.fetchedAt(ctx) else snap.updatedAt
            val clock = if (at > 0) DateFormat.getTimeFormat(ctx).format(at) else "--:--"
            if (err) return "$clock 시도"
            val head = "$clock 갱신"
            val age = snap.ageText(System.currentTimeMillis())
            return if (age.isEmpty()) head else "$head · $age"
        }
    }
}
