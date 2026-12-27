package com.kyijgnes.cooldown.update

import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

/** 버전 비교·APK 고르기 (순수 함수) */
class VersionsTest {

    @Test
    fun 새_버전만_새롭다() {
        assertTrue(Versions.isNewer("0.46", "0.45"))
        assertTrue(Versions.isNewer("1.0", "0.99"))
        assertTrue(Versions.isNewer("0.10", "0.9"))      // 글자 순서가 아니라 숫자로
        assertTrue(Versions.isNewer("0.45.1", "0.45"))
        assertFalse(Versions.isNewer("0.45", "0.45"))
        assertFalse(Versions.isNewer("0.45.0", "0.45"))
        assertFalse(Versions.isNewer("0.44", "0.45"))
        assertFalse(Versions.isNewer("0.9", "0.10"))
    }

    @Test
    fun 모르면_새롭지_않다() {
        assertFalse(Versions.isNewer("", "0.45"))
        assertFalse(Versions.isNewer("0.46", ""))
        assertFalse(Versions.isNewer("latest", "0.45"))
        assertFalse(Versions.isNewer("99999999999999", "0.45"))   // 너무 큰 숫자는 못 읽은 것으로
    }

    @Test
    fun 쿨다운_APK를_고른다() {
        val zip = "claude-cooldown-v0.46.zip" to "https://x/zip"
        val apk = "claude-cooldown-v0.46.apk" to "https://x/apk"
        val old = "claude-cooldown-v0.9.apk" to "https://x/old"
        assertEquals("0.46" to "https://x/apk", Versions.pickApk(listOf(zip, old, apk)))   // 여럿이면 높은 것
        assertNull(Versions.pickApk(listOf(zip)))
        assertNull(Versions.pickApk(listOf("claude-cooldown-v0.46.apk" to "http://x/plain")))   // https 만
        for (name in listOf("other.apk", "claude-cooldown.apk", "claude-cooldown-main.apk", "claude-cooldown-v0.46-beta.apk")) {
            assertNull(name, Versions.pickApk(listOf(name to "https://x/apk")))
        }
        assertNull(Versions.pickApk(emptyList()))
    }
}

/** 릴리스 응답 읽기 — org.json 이 있어야 해서 Robolectric 으로 돈다 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class ReleaseParseTest {

    private val ctx: Context get() = RuntimeEnvironment.getApplication()

    private fun body(tag: String, vararg names: String) = """{"tag_name":"$tag","assets":[""" +
        names.joinToString(",") { """{"name":"$it","browser_download_url":"https://github.com/$it"}""" } + "]}"

    /** 폰에 `mine` 이 깔려 있을 때 이 릴리스를 물은 뒤 알릴 버전. */
    private fun told(mine: String, body: String): String? {
        shadowOf(ctx.packageManager).getInternalMutablePackageInfo(ctx.packageName).versionName = mine
        NewVersion.save(ctx, NewVersion.parse(body)!!, 1L)
        assertEquals(NewVersion.pending(ctx), NewVersion.toNotify(ctx))
        return NewVersion.pending(ctx)
    }

    @Test
    fun PC만_바뀐_릴리스는_안_알린다() {
        assertNull(told("0.84", body("v0.85", "claude-cooldown-v0.84.apk", "claude-cooldown-v0.85.zip")))
        assertNull(told("0.84", body("v0.99", "claude-cooldown-v0.99.zip")))              // APK 없음
        assertNull(told("0.84", body("v0.99", "app-release.apk", "claude-cooldown-v0.99.zip")))   // 이름을 못 읽음
    }

    @Test
    fun 폰이_바뀐_릴리스는_알린다() {
        assertEquals("0.86", told("0.84", body("v0.86", "claude-cooldown-v0.86.apk", "claude-cooldown-v0.86.zip")))
        assertEquals("https://github.com/claude-cooldown-v0.86.apk", NewVersion.apkUrl(ctx))
        // 폰이 바뀐 릴리스를 건너뛰고 그 뒤 PC 릴리스를 만나도 폰 버전으로 알린다
        assertEquals("0.86", told("0.84", body("v0.88", "claude-cooldown-v0.86.apk", "claude-cooldown-v0.88.zip")))
    }

    @Test
    fun 옛_앱이_적어_둔_태그_버전은_안_본다() {
        shadowOf(ctx.packageManager).getInternalMutablePackageInfo(ctx.packageName).versionName = "0.84"
        ctx.getSharedPreferences("newver", Context.MODE_PRIVATE).edit()
            .putString("latest", "0.85").putString("apk_url", "https://github.com/a.apk").commit()
        assertNull(NewVersion.pending(ctx))
    }

    @Test
    fun 엉터리는_null() {
        assertNull(NewVersion.parse("not json"))
        assertNull(NewVersion.parse("""{"message":"Not Found"}"""))
    }
}
