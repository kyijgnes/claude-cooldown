package com.kyijgnes.cooldown

import android.app.Activity
import android.os.Bundle
import android.widget.LinearLayout

/** 캐릭터 화면 (껍데기: 머리 줄과 뒤로 가기만. 내용은 뒤 덩어리가 채운다). */
class BuddyActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_buddy)
        val root = findViewById<LinearLayout>(R.id.root)
        Ui.fitBars(root)
        root.addView(Ui.header(this, "캐릭터"), 0)
    }
}
