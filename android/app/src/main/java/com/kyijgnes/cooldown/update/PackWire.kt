package com.kyijgnes.cooldown.update

import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * 비공개 저장소와 주고받는 한 곳. 읽기만 한다.
 *
 * ★ 토큰은 `api.github.com` 에만 붙인다. 첨부는 다른 주소로 넘겨 주는데, 자동 따라가기에 맡기면 머리글이
 *   딸려 갈 수 있어 **한 걸음씩 새로 연결하고** 주소가 다르면 토큰을 안 붙인다. https 가 아니면 안 연다.
 */
internal class PackWire(private val token: String, private val api: String = API) {

    /** 서버가 답한 200 아닌 코드. `limited` 는 잠깐 많이 물어 막힌 것(연결이 풀린 것이 아니다). */
    class Refused(val code: Int, val limited: Boolean) : IOException("HTTP $code") {
        /** 토큰이 만료·취소됐거나 저장소가 안 보인다. */
        val relink: Boolean get() = !limited && (code == 401 || code == 403 || code == 404)
    }

    /** `path` 의 JSON 본문. */
    fun text(path: String): String {
        val conn = open(URL(api + path), "application/vnd.github+json")
        try {
            val out = ByteArrayOutputStream()
            conn.inputStream.use { copy(it, MAX_TEXT) { b, n -> out.write(b, 0, n) } }
            return out.toString("UTF-8")
        } finally {
            conn.disconnect()
        }
    }

    /** 첨부 하나를 받아 조각마다 `sink` 에 넘긴다. `max` 를 넘으면 그만둔다. */
    fun file(path: String, max: Long, sink: (ByteArray, Int) -> Unit) {
        val conn = open(URL(api + path), "application/octet-stream")
        try {
            conn.inputStream.use { copy(it, max, sink) }
        } finally {
            conn.disconnect()
        }
    }

    private fun copy(input: java.io.InputStream, max: Long, sink: (ByteArray, Int) -> Unit) {
        val buf = ByteArray(64 * 1024)
        var got = 0L
        while (true) {
            val n = input.read(buf)
            if (n < 0) return
            got += n
            if (got > max) throw IOException("too long")
            sink(buf, n)
        }
    }

    private fun open(start: URL, accept: String): HttpURLConnection {
        var url = start
        repeat(MAX_HOPS) {
            if (url.protocol != "https") throw IOException("not https")
            val conn = url.openConnection() as HttpURLConnection
            try {
                conn.instanceFollowRedirects = false
                conn.connectTimeout = 15_000
                conn.readTimeout = 30_000
                conn.setRequestProperty("Accept", accept)
                conn.setRequestProperty("Accept-Encoding", "identity")
                conn.setRequestProperty("User-Agent", "claude-cooldown")
                if (sameHost(url, URL(api))) conn.setRequestProperty("Authorization", "Bearer $token")
                val code = conn.responseCode
                if (code == 200) return conn
                if (code !in 300..399) {
                    val limited = code == 429 || code == 403 && (conn.getHeaderField("X-RateLimit-Remaining") == "0" ||
                        conn.getHeaderField("Retry-After") != null)
                    throw Refused(code, limited)
                }
                url = URL(url, conn.getHeaderField("Location") ?: throw IOException("no location"))
            } catch (e: Throwable) {
                conn.disconnect()
                throw e
            }
            conn.disconnect()
        }
        throw IOException("too many hops")
    }

    companion object {
        const val API = "https://api.github.com"
        private const val MAX_TEXT = 2L * 1024 * 1024
        private const val MAX_HOPS = 4

        internal fun sameHost(a: URL, b: URL): Boolean =
            a.protocol == b.protocol && a.host.equals(b.host, ignoreCase = true) && port(a) == port(b)

        private fun port(u: URL) = if (u.port >= 0) u.port else u.defaultPort
    }
}
