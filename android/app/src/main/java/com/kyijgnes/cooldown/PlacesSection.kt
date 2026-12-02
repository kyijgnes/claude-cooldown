package com.kyijgnes.cooldown

import android.Manifest
import android.app.Activity
import android.app.WallpaperManager
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.provider.Settings
import android.view.View
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import com.kyijgnes.cooldown.notify.NotifyController
import com.kyijgnes.cooldown.widget.SmallWidget
import com.kyijgnes.cooldown.widget.WideWidget

/**
 * 「보이는 곳」 칸 (`section_places.xml`): 상태바·잠금화면·AOD 알림 · 홈 화면 위젯 · 배경화면.
 * 이 앱의 쓸모는 앱 밖에 있어서, 연결 직후 눈앞에 이 세 줄이 있게 홈 게이지 아래에 둔다.
 *
 * 행마다 **이름 옆에 지금 상태**를 적는다(설명 문단 대신).
 * - 알림: 스위치. 켜져 있는데 권한이 없으면(안드로이드 13+) `알림 권한 꺼짐`, 누르면 시스템 알림 설정.
 * - 위젯: 놓인 것이 있으면 `넣음`(넓은 것·작은 것 합쳐 셈). 누르면 런처의 「추가할까요」.
 * - 배경화면: 우리 것이 걸려 있으면 `쓰는 중`. 누르면 꾸미기 화면.
 *
 * 화면은 [show] 를 onResume 때마다, 권한 창 결과 뒤에 부른다.
 */
class PlacesSection(private val activity: Activity, root: View) {

    private val notifySwitch: Switch = root.findViewById(R.id.place_notify_switch)
    private val notifyValue: TextView = root.findViewById(R.id.place_notify_value)
    private val widgetValue: TextView = root.findViewById(R.id.place_widget_value)
    private val wallpaperValue: TextView = root.findViewById(R.id.place_wallpaper_value)

    /** 지금 값으로 스위치를 맞출 때는 리스너가 돌면 안 된다(맞춘 것이 누른 것으로 처리된다). */
    private var quiet = false

    init {
        notifySwitch.setOnCheckedChangeListener { _, on ->
            if (quiet) return@setOnCheckedChangeListener
            Store.setNotifyOn(activity, on)
            if (on) askNotificationPermission(activity)
            NotifyController.update(activity)
            show()
        }
        root.findViewById<View>(R.id.place_notify).setOnClickListener {
            if (notifySwitch.isChecked && !notificationsAllowed(activity)) openNotificationSettings()
            else notifySwitch.toggle()
        }
        root.findViewById<View>(R.id.place_widget).setOnClickListener { pinWidget() }
        // 배경화면은 꾸미기 화면 하나로 간다. 거기서 모양을 보고 저장하면 그때 실제로 걸린다
        root.findViewById<View>(R.id.place_wallpaper).setOnClickListener {
            activity.startActivity(Intent(activity, CustomizeActivity::class.java))
        }
    }

    fun show() {
        val on = Store.notifyOn(activity)
        quiet = true
        notifySwitch.isChecked = on
        quiet = false
        notifyValue.visibility = if (on && !notificationsAllowed(activity)) View.VISIBLE else View.GONE

        widgetValue.text = if (widgetCount() > 0) "넣음" else "없음"
        wallpaperValue.text = if (wallpaperHung()) "쓰는 중" else "안 씀"
    }

    /** 권한 창이 닫힌 뒤 (화면이 넘겨준다). */
    fun onPermissionResult() {
        NotifyController.update(activity)
        show()
    }

    private fun widgetCount(): Int {
        val mgr = activity.getSystemService(AppWidgetManager::class.java) ?: return 0
        return try {
            mgr.getAppWidgetIds(ComponentName(activity, WideWidget::class.java)).size +
                mgr.getAppWidgetIds(ComponentName(activity, SmallWidget::class.java)).size
        } catch (e: Exception) {
            0
        }
    }

    /** `CustomizeActivity.hung()` 과 같은 판정. */
    private fun wallpaperHung(): Boolean = try {
        WallpaperManager.getInstance(activity).wallpaperInfo?.packageName == activity.packageName
    } catch (e: Exception) {
        false
    }

    /**
     * **홈 화면에 위젯을 바로 얹어 준다.** 런처가 「추가할까요」를 묻는 화면을 띄운다.
     * 넣어 주는 건 넓은 게이지(4×1). 작은 것은 위젯 목록에 그대로 있다.
     */
    private fun pinWidget() {
        val mgr = activity.getSystemService(AppWidgetManager::class.java)
        val wide = ComponentName(activity, WideWidget::class.java)
        if (mgr != null && mgr.isRequestPinAppWidgetSupported) {
            mgr.requestPinAppWidget(wide, null, null)
        } else {
            Toast.makeText(activity, "이 런처는 바로 넣기를 지원하지 않아요", Toast.LENGTH_SHORT).show()
        }
    }

    private fun openNotificationSettings() {
        val i = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
            .putExtra(Settings.EXTRA_APP_PACKAGE, activity.packageName)
        try {
            activity.startActivity(i)
        } catch (e: Exception) {
            activity.startActivity(
                Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
                    .setData(android.net.Uri.fromParts("package", activity.packageName, null))
            )
        }
    }

    companion object {
        const val REQ_NOTIFY = 1

        /** 알림을 띄울 수 있나. 13 미만은 권한이 따로 없다. */
        fun notificationsAllowed(activity: Activity): Boolean =
            Build.VERSION.SDK_INT < 33 ||
                activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED

        /** 시스템 알림 권한 창을 띄운다(이미 있으면 아무것도 안 함). 결과는 화면의 onRequestPermissionsResult. */
        fun askNotificationPermission(activity: Activity) {
            if (notificationsAllowed(activity)) return
            activity.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIFY)
        }
    }
}
