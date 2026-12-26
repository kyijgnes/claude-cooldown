package com.kyijgnes.cooldown.update

/**
 * 버전 번호 다루기 — 안드로이드를 안 쓰는 순수 함수만 둔다(`VersionsTest` 가 그대로 시험한다).
 */
object Versions {

    /**
     * `latest` 가 `mine` 보다 새로우면 true. 숫자 마디끼리 차례로 비교한다(`0.10` > `0.9`).
     * 모자란 마디는 0 으로 친다(`0.45` = `0.45.0`). 어느 쪽이든 비었거나 숫자가 없으면 false
     * (모르면 업데이트하라고 하지 않는다).
     */
    fun isNewer(latest: String, mine: String): Boolean {
        val a = parts(latest)
        val b = parts(mine)
        if (a.isEmpty() || b.isEmpty()) return false
        for (i in 0 until maxOf(a.size, b.size)) {
            val x = a.getOrElse(i) { 0 }
            val y = b.getOrElse(i) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    /**
     * 릴리스 자산(이름, 받는 주소) 가운데 폰에 깔 APK 의 (버전, 주소). 없으면 null.
     * 워크플로가 붙이는 `claude-cooldown-v0.46.apk` 꼴만 본다. 버전을 못 읽는 이름은 없는 것으로 친다.
     */
    fun pickApk(assets: List<Pair<String, String>>): Pair<String, String>? {
        var best: Pair<String, String>? = null
        for ((name, url) in assets) {
            val ver = APK_NAME.matchEntire(name)?.groupValues?.get(1) ?: continue
            if (!url.startsWith("https://")) continue
            if (best == null || isNewer(ver, best.first)) best = ver to url
        }
        return best
    }

    private val APK_NAME = Regex("claude-cooldown-v(\\d+(?:\\.\\d+)*)\\.apk")

    private fun parts(v: String): List<Int> =
        Regex("\\d+").findAll(v).mapNotNull { it.value.toIntOrNull() }.toList()
}
