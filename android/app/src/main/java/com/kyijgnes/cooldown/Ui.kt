package com.kyijgnes.cooldown

import android.app.Activity
import android.content.Context
import android.os.Build
import android.view.ContextThemeWrapper
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

/**
 * 새 화면 뼈대용 공용 부품 도우미 (docs/모바일 UI 설계.md 7절).
 * 모양은 `styles.xml` 이 정하고, 여기는 코드로 만들어야 할 때 쓰는 입구다.
 */
object Ui {

    enum class Kind { PRIMARY, SECONDARY, TEXT }

    /** [Chips.dp] 와 같은 값. */
    fun dp(ctx: Context, v: Int): Int = Chips.dp(ctx, v)

    /** 스타일 `Btn.*` 가 입혀진 단추. 높이 48dp 이상. */
    fun button(ctx: Context, kind: Kind, text: String): Button {
        val style = when (kind) {
            Kind.PRIMARY -> R.style.Btn_Primary
            Kind.SECONDARY -> R.style.Btn_Secondary
            Kind.TEXT -> R.style.Btn_Text
        }
        return Button(ContextThemeWrapper(ctx, style), null, 0, style).apply { this.text = text }
    }

    /**
     * 시스템 바 인셋을 [root] 의 패딩에 더한다.
     * targetSdk 36 이라 안드로이드 15(API 35) 이상은 화면이 바 밑까지 깔리므로 그때만 더한다.
     * 그 아래는 시스템이 이미 비켜 주므로 아무것도 안 한다.
     */
    fun fitBars(root: View) {
        if (Build.VERSION.SDK_INT < 35) return
        val l = root.paddingLeft
        val t = root.paddingTop
        val r = root.paddingRight
        val b = root.paddingBottom
        root.setOnApplyWindowInsetsListener { v, insets ->
            val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            v.setPadding(l + bars.left, t + bars.top, r + bars.right, b + bars.bottom)
            insets
        }
        root.requestApplyInsets()
    }

    /**
     * 머리 줄(뒤로 + 제목)을 만들어 돌려준다. 뒤로는 `finish()`.
     * 화면 뿌리 맨 위에 addView 한다. 높이 56dp, 뒤로 누르는 면 48dp.
     */
    fun header(activity: Activity, title: String): LinearLayout {
        val ctx: Context = activity
        return LinearLayout(ctx).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(ctx, 56)
            addView(ImageView(ctx).apply {
                setImageResource(R.drawable.ic_back)
                contentDescription = "뒤로"
                scaleType = ImageView.ScaleType.CENTER
                foreground = ctx.obtainStyledAttributes(intArrayOf(android.R.attr.selectableItemBackgroundBorderless))
                    .let { a -> a.getDrawable(0).also { a.recycle() } }
                setOnClickListener { activity.finish() }
                layoutParams = LinearLayout.LayoutParams(dp(ctx, 48), dp(ctx, 48))
                    .apply { marginStart = -dp(ctx, 12) }
            })
            addView(TextView(ctx).apply {
                text = title
                setTextColor(ctx.getColor(R.color.title))
                textSize = 22f
                setTypeface(typeface, android.graphics.Typeface.BOLD)
                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply { marginStart = dp(ctx, 4) }
            })
        }
    }
}
