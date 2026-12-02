package com.kyijgnes.cooldown

import android.app.Activity
import android.os.Bundle
import android.widget.LinearLayout

/** PC 연결 화면 (껍데기: 머리 줄과 뒤로 가기만. 내용은 뒤 덩어리가 채운다). */
class ConnectActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_connect)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "PC 연결"), 0)
    }
}
