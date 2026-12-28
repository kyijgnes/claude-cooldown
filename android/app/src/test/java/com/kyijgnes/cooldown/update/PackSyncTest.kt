package com.kyijgnes.cooldown.update

import android.graphics.Bitmap
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.view.View
import com.kyijgnes.cooldown.BuddyPack
import com.kyijgnes.cooldown.PackLinkActivity
import com.kyijgnes.cooldown.R
import com.kyijgnes.cooldown.play.PlayStore
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.AfterClass
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.ConscryptMode
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowNetworkCapabilities
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import java.net.URL
import java.security.KeyStore
import java.security.MessageDigest
import java.security.cert.X509Certificate
import java.util.Collections
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import javax.crypto.spec.SecretKeySpec
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.KeyManagerFactory
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager
import kotlin.concurrent.thread

/**
 * 비공개 저장소에서 팩 받기(`PackSync`·`PackWire`·`TokenBox`).
 * 이 PC 안의 가짜 https 서버 둘(api · 첨부 창고)과 가짜 토큰만 쓴다. 실제 연결 코드가 그대로 돈다.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@ConscryptMode(ConscryptMode.Mode.OFF)   // 끼워 넣은 TLS 는 가짜 서버를 못 세운다. JDK 것으로
@Config(sdk = [34])
class PackSyncTest {

    private class Req(val path: String, val auth: String?)

    private class Reply(val code: Int, val body: ByteArray = ByteArray(0), val headers: Map<String, String> = emptyMap(),
                        val claim: Int = body.size)   // claim: 보낸다고 말한 길이. 더 크면 도중에 끊긴 것

    private class Fake(private val server: ServerSocket, private val scheme: String, private val host: String) {
        val seen: MutableList<Req> = Collections.synchronizedList(ArrayList())
        @Volatile var answer: (String) -> Reply = { Reply(404) }
        val url get() = "$scheme://$host:${server.localPort}"

        init {
            thread(isDaemon = true) {
                while (!server.isClosed) try {
                    server.accept().use { s ->
                        s.soTimeout = 5000
                        val r = s.getInputStream().bufferedReader(Charsets.ISO_8859_1)
                        val path = (r.readLine() ?: return@use).split(" ")[1]
                        var auth: String? = null
                        while (true) {
                            val line = r.readLine() ?: break
                            if (line.isEmpty()) break
                            if (line.startsWith("Authorization:", true)) auth = line.substringAfter(":").trim()
                        }
                        seen.add(Req(path, auth))
                        val a = answer(path)
                        val head = "HTTP/1.1 ${a.code} X\r\nContent-Length: ${a.claim}\r\nConnection: close\r\n" +
                            a.headers.entries.joinToString("") { "${it.key}: ${it.value}\r\n" } + "\r\n"
                        s.getOutputStream().run { write(head.toByteArray()); write(a.body); flush() }
                    }
                } catch (_: Exception) { /* 끊긴 손님 하나는 넘어간다 */ }
            }
        }

        fun close() = server.close()
    }

    private val ctx get() = RuntimeEnvironment.getApplication()
    private lateinit var api: Fake
    private lateinit var store: Fake
    private var waits = 0

    /** 저장소에 지금 올라가 있는 것. null 이면 릴리스가 없다. */
    private var zip: ByteArray? = null
    private var said: ByteArray? = null       // 표시에 적을 해시의 주인(다르게 두면 해시가 어긋난다)
    private var repos = listOf(REPO to true)

    @Before
    fun setUp() {
        BuddyPack.root(ctx).deleteRecursively()
        BuddyPack.setActive(ctx, null)
        api = Fake(tls.serverSocketFactory.createServerSocket(0, 50, InetAddress.getByName("127.0.0.1")), "https", "127.0.0.1")
        store = Fake(tls.serverSocketFactory.createServerSocket(0, 50, InetAddress.getByName("127.0.0.1")), "https", "localhost")
        api.answer = ::github
        store.answer = { Reply(200, zip!!) }
        TokenBox.key = { SecretKeySpec(ByteArray(32) { 7 }, "AES") }
        PackSync.wire = { PackWire(it, api.url) }
        PackSync.later = { waits++ }
        wifi(true)
        PackSync.disconnect(ctx)
    }

    @After
    fun tearDown() {
        api.close()
        store.close()
        PackSync.wire = { PackWire(it) }
        PackSync.later = PackWorker::start
    }

    private fun github(path: String): Reply = when {
        path.startsWith("/user/repos") -> json(JSONArray(repos.map { (n, p) -> JSONObject().put("full_name", n).put("private", p) }))
        path == "/repos/$REPO" -> json(JSONObject().put("full_name", REPO).put("private", true))
        path == "/repos/$REPO/releases/tags/pack" -> zip?.let { json(release(it, said ?: it)) } ?: Reply(404)
        path == "/repos/$REPO/releases/assets/7" -> Reply(302, headers = mapOf("Location" to "${store.url}/signed?x=1"))
        else -> Reply(404)
    }

    private fun json(o: Any) = Reply(200, o.toString().toByteArray())

    private fun release(z: ByteArray, said: ByteArray): JSONObject {
        val name = "pack-${sha(said).take(16)}.zip"
        return JSONObject().put("body", JSONObject().put("형식", 1).put("파일", name).put("크기", z.size).put("sha256", sha(said)).toString())
            .put("assets", JSONArray().put(JSONObject().put("id", 7).put("name", name).put("state", "uploaded").put("size", z.size)))
    }

    private fun sha(b: ByteArray) = MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

    private fun wifi(on: Boolean) {
        val cm = ctx.getSystemService(ConnectivityManager::class.java)
        val nc = ShadowNetworkCapabilities.newInstance()
        if (on) shadowOf(nc).addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
        else shadowOf(nc).removeCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
        shadowOf(cm).setNetworkCapabilities(cm.activeNetwork, nc)
    }

    private fun pack(vararg names: String, tone: Int = 0): ByteArray {
        val files = LinkedHashMap<String, ByteArray>()
        val chars = JSONArray()
        names.forEachIndexed { i, name ->
            val pic = "c$i/%016x.webp".format(i * 1000 + tone)
            val bmp = Bitmap.createBitmap(40, 60, Bitmap.Config.ARGB_8888).apply { eraseColor(0xFF336600.toInt() + tone) }
            files[pic] = ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
            chars.put(JSONObject().put("이름", name).put("폴더", "c$i").put("동작", JSONObject().put("서기", JSONArray().put(
                JSONObject().put("그림", pic).put("폭", 40).put("높이", 60).put("열", 1).put("ms", JSONArray().put(100))))))
        }
        val out = ByteArrayOutputStream()
        ZipOutputStream(out).use { z ->
            z.putNextEntry(ZipEntry("폰팩.json")); z.write(JSONObject().put("형식", 1).put("캐릭터", chars).toString().toByteArray())
            for ((n, b) in files) { z.putNextEntry(ZipEntry(n)); z.write(b) }
        }
        return out.toByteArray()
    }

    private fun link() = assertEquals(PackSync.Linked.OK, PackSync.connect(ctx, TOKEN))
    private fun auto() = PackSync.run(ctx, manual = false)
    private fun trouble() = PackSync.view(ctx)!!.trouble
    private fun downloads() = store.seen.size
    private fun names() = BuddyPack.names(ctx)
    private fun pics(name: String) = BuddyPack.root(ctx).walk().filter { it.extension == "webp" }.map { it.name }.toSet().also { assertTrue(name in names()) }

    // ---------------------------------------------------------------- 받기

    /** 깃허브는 366일부터 물리고 기한을 30일로 바꾼다(12-28 화면에서 확인). */
    @Test
    fun `토큰 만들기 단추는 기한 365일과 읽기 권한을 채워 연다`() {
        val a = Robolectric.buildActivity(PackLinkActivity::class.java).setup().get()
        a.findViewById<View>(R.id.make).performClick()
        val to = shadowOf(a).nextStartedActivity.data!!
        assertEquals("https://github.com/settings/personal-access-tokens/new", to.toString().substringBefore('?'))
        assertEquals("365", to.getQueryParameter("expires_in"))
        assertEquals("read", to.getQueryParameter("contents"))
        assertEquals(setOf("name", "expires_in", "contents"), to.queryParameterNames)
    }

    @Test
    fun `바뀌면 받고 안 바뀌면 안 받는다`() {
        zip = pack("가", "나")
        link()
        assertTrue(auto())
        assertEquals(listOf("가", "나"), names())
        assertEquals(PackSync.Trouble.NONE, trouble())
        assertTrue(PackSync.view(ctx)!!.at > 0)
        assertEquals(1, downloads())
        assertTrue(auto())
        PackSync.run(ctx, manual = true)
        assertEquals("그대로면 다시 안 받는다", 1, downloads())
        val before = pics("가")
        zip = pack("가", "나", tone = 5)
        assertTrue(auto())
        assertEquals(2, downloads())
        assertTrue(before.intersect(pics("가")).isEmpty())
        assertFalse(File(ctx.cacheDir, "pack/pack.zip").exists())
    }

    @Test
    fun `토큰은 깃허브 api 에만 간다`() {
        zip = pack("가")
        link()
        auto()
        assertTrue(api.seen.isNotEmpty() && api.seen.all { it.auth == "Bearer $TOKEN" })
        assertEquals(listOf<String?>(null), store.seen.map { it.auth })
        assertFalse(PackWire.sameHost(URL("https://api.github.com.evil.test/"), URL(PackWire.API)))
        assertFalse(PackWire.sameHost(URL("http://api.github.com/"), URL(PackWire.API)))
        assertFalse(PackWire.sameHost(URL("https://api.github.com:444/"), URL(PackWire.API)))
        assertTrue(PackWire.sameHost(URL("https://api.github.com:443/x"), URL(PackWire.API)))
    }

    @Test
    fun `http 로 넘기면 따라가지 않는다`() {
        zip = pack("가")
        link()
        val plain = Fake(ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")), "http", "127.0.0.1")
        try {
            plain.answer = { Reply(200, zip!!) }
            api.answer = { p -> if ("/assets/" in p) Reply(302, headers = mapOf("Location" to "${plain.url}/x")) else github(p) }
            assertFalse(auto())
            assertTrue(plain.seen.isEmpty() && names().isEmpty())
            PackSync.wire = { PackWire(it, plain.url) }   // 첫 주소가 http 여도 안 연다
            assertFalse(auto())
            assertTrue(plain.seen.isEmpty())
        } finally {
            plain.close()
        }
    }

    @Test
    fun `도중에 끊기거나 해시가 다르면 지금 팩을 그대로 쓴다`() {
        zip = pack("가")
        link()
        auto()
        val before = pics("가")
        val at = PackSync.view(ctx)!!.at
        val next = pack("가", "나", tone = 5)
        zip = next
        store.answer = { Reply(200, next.copyOf(next.size / 2), claim = next.size) }
        assertFalse(auto())
        store.answer = { Reply(200, next + 1) }                       // 적힌 크기보다 길다
        assertFalse(auto())
        store.answer = { Reply(200, next.clone().also { it[40]++ }) }   // 크기는 같고 속이 다르다
        assertFalse(auto())
        assertEquals(before, pics("가"))
        assertEquals(listOf("가"), names())
        assertEquals(at, PackSync.view(ctx)!!.at)
        store.answer = { Reply(200, next) }
        assertTrue(auto())
        assertEquals(listOf("가", "나"), names())
    }

    @Test
    fun `못 쓰는 팩은 지금 팩을 안 건드리고 저절로 다시 받지 않는다`() {
        zip = pack("가")
        link()
        auto()
        val before = pics("가")
        for (bad in listOf("zip 아님".toByteArray(), pack(*Array(BuddyPack.MAX_CHARS + 1) { "캐릭터$it" }))) {
            zip = bad
            val n = downloads()
            assertTrue(auto())
            assertEquals(PackSync.Trouble.PACK, trouble())
            assertTrue(PackSync.view(ctx)!!.why.isNotEmpty())
            auto()
            assertEquals(n + 1, downloads())
            assertEquals(PackSync.Trouble.PACK, trouble())
            PackSync.run(ctx, manual = true)
            assertEquals(n + 2, downloads())
            assertEquals(before, pics("가"))
            assertEquals(listOf("가"), names())
        }
    }

    @Test
    fun `와이파이가 아니면 기다렸다 받는다`() {
        zip = pack("가")
        link()
        wifi(false)
        assertTrue(auto())
        PackSync.run(ctx, manual = true)
        assertEquals(0, downloads())
        assertEquals(2, waits)
        assertTrue(PackSync.view(ctx)!!.waiting)
        wifi(true)
        auto()
        assertEquals(listOf("가"), names())
        assertFalse(PackSync.view(ctx)!!.waiting)
    }

    @Test
    fun `토큰이 만료되면 다시 연결하라고 한다`() {
        zip = pack("가")
        link()
        auto()
        for (code in listOf(401, 403, 404)) {
            api.answer = { Reply(code) }
            assertTrue(auto())
            assertEquals("$code", PackSync.Trouble.RELINK, trouble())
        }
        api.answer = { Reply(403, headers = mapOf("X-RateLimit-Remaining" to "0")) }   // 많이 물어 막힌 것은 다르다
        assertFalse(auto())
        assertEquals(PackSync.Trouble.NET, trouble())
        assertEquals(listOf("가"), names())
        api.answer = ::github
        link()                                        // 같은 저장소에 다시 이으면 받은 기록을 이어 간다
        auto()
        assertEquals(1, downloads())
        assertEquals(PackSync.Trouble.NONE, trouble())
    }

    @Test
    fun `아직 안 올렸거나 PC 가 막 바꾼 것은 연결이 풀린 것이 아니다`() {
        link()
        assertTrue(auto())
        assertEquals(PackSync.Trouble.NO_PACK, trouble())
        zip = pack("가")
        api.answer = { p -> if ("/assets/" in p) Reply(404) else github(p) }
        assertFalse(auto())
        assertEquals(PackSync.Trouble.NET, trouble())
    }

    // ---------------------------------------------------------------- 빼기 · 손으로 가져온 것 · 기억

    @Test
    fun `PC 에서 뺀 것만 빼고 손으로 가져온 것은 남긴다`() {
        BuddyPack.importStream(ctx, ByteArrayInputStream(pack("손", "가")))
        zip = pack("가", "나", "다", tone = 1)
        link()
        auto()
        assertEquals(listOf("가", "나", "다", "손"), names())
        BuddyPack.importStream(ctx, ByteArrayInputStream(pack("다", tone = 2)))   // 이제 손으로 가져온 것
        zip = pack("나", tone = 3)
        auto()
        assertEquals(listOf("나", "다", "손"), names())
    }

    @Test
    fun `고른 캐릭터와 놀이 기억이 남는다`() {
        zip = pack("가", "나")
        link()
        auto()
        BuddyPack.setActive(ctx, "나")
        BuddyPack.markPlayed(ctx, "톡")
        PlayStore(ctx, "나").setOutfit("모자")
        zip = pack("가", "나", tone = 4)
        auto()
        assertEquals("나", BuddyPack.active(ctx))
        assertEquals("모자", PlayStore(ctx, "나").outfit())
        assertTrue("톡" in BuddyPack.played(ctx))
        zip = pack("가", tone = 5)                      // 서 있던 캐릭터를 PC 에서 뺐다
        auto()
        assertEquals("가", BuddyPack.active(ctx))
    }

    @Test
    fun `폰에서 뺀 것은 지금 받기를 눌러야 돌아온다`() {
        zip = pack("가", "나")
        link()
        auto()
        BuddyPack.remove(ctx, "나")
        zip = pack("가", "나", tone = 4)
        auto()
        auto()
        assertEquals(listOf("가"), names())
        BuddyPack.remove(ctx, "가")
        PackSync.run(ctx, manual = true)
        assertEquals(listOf("가", "나"), names())
        zip = pack("가", "나", tone = 5)
        auto()
        assertEquals(listOf("가", "나"), names())
    }

    @Test
    fun `하나라도 못 바꾸면 바꾼 것까지 되돌린다`() {
        assumeTrue(System.getProperty("os.name")!!.startsWith("Windows"))   // 열린 파일이 든 폴더는 윈도우에서만 못 옮긴다
        zip = pack("가", "나")
        link()
        auto()
        val before = pics("가")
        val dirs = BuddyPack.root(ctx).listFiles()!!.associateBy { File(it, "캐릭터.json").readText().contains("\"나\"") }
        zip = pack("가", "나", tone = 6)
        dirs[true]!!.listFiles()!!.first { it.extension == "webp" }.inputStream().use {
            auto()
            assertEquals(PackSync.Trouble.PACK, trouble())
        }
        assertEquals(before, pics("나"))
        assertEquals(listOf("가", "나"), names())
    }

    // ---------------------------------------------------------------- 연결 · 보관

    @Test
    fun `저장소를 토큰으로 찾는다`() {
        zip = pack("가")
        repos = listOf("me/public" to false, "me/other" to true, REPO to true)
        link()
        assertEquals(REPO, PackSync.view(ctx)!!.repo)
        PackSync.disconnect(ctx)
        zip = null
        assertEquals("여럿인데 팩이 없으면 이름을 묻는다", PackSync.Linked.NO_REPO, PackSync.connect(ctx, TOKEN))
        assertNull(PackSync.view(ctx))
        assertEquals(PackSync.Linked.OK, PackSync.connect(ctx, TOKEN, "https://github.com/$REPO"))
        PackSync.disconnect(ctx)
        assertEquals(PackSync.Linked.NO_REPO, PackSync.connect(ctx, TOKEN, "me/none"))
        api.answer = { p -> if (p == "/repos/$REPO") json(JSONObject().put("full_name", REPO).put("private", false)) else github(p) }
        assertEquals("공개 저장소는 안 잇는다", PackSync.Linked.NO_REPO, PackSync.connect(ctx, TOKEN, REPO))
        api.answer = { Reply(401) }
        assertEquals(PackSync.Linked.REFUSED, PackSync.connect(ctx, TOKEN))
        val n = api.seen.size
        for (t in listOf("", "ghp_abc", "github_pat_a b", "github_pat_a\nX: y")) {
            assertEquals(PackSync.Linked.NOT_TOKEN, PackSync.connect(ctx, t))
        }
        assertEquals("모양이 다르면 아무 데도 안 보낸다", n, api.seen.size)
        assertFalse(TokenBox.file(ctx).exists())
    }

    @Test
    fun `토큰은 암호화해 백업에서 빠지는 자리에 둔다`() {
        zip = pack("가")
        link()
        auto()
        val f = TokenBox.file(ctx)
        assertEquals(ctx.noBackupFilesDir, f.parentFile)
        assertEquals(TOKEN, TokenBox.load(ctx))
        val home = File(ctx.dataDir.path)
        val leaks = home.walk().filter { it.isFile && String(it.readBytes(), Charsets.ISO_8859_1).contains("github_pat_") }.toList()
        assertTrue("$leaks", leaks.isEmpty())
        TokenBox.key = { SecretKeySpec(ByteArray(32) { 8 }, "AES") }   // 열쇠가 바뀐 폰
        val n = api.seen.size
        auto()
        assertEquals(PackSync.Trouble.RELINK, trouble())
        assertEquals(n, api.seen.size)
        PackSync.disconnect(ctx)
        assertFalse(f.exists())
        assertNull(PackSync.view(ctx))
        assertEquals("끊어도 캐릭터는 남는다", listOf("가"), names())
        auto()
        assertEquals(n, api.seen.size)
    }

    @Test
    fun `저장소에 적힌 엉뚱한 표시는 안 믿는다`() {
        val z = pack("가")
        val good = release(z, z)
        assertEquals(7L, PackSync.readMark(good.toString())!!.asset)
        fun with(k: String, v: Any) = JSONObject(good.toString()).apply { put("body", JSONObject(getString("body")).put(k, v).toString()) }
        for (bad in listOf(with("파일", "../x.zip"), with("sha256", "zz"), with("크기", 1L shl 40), with("크기", 0), with("형식", 2),
            JSONObject(good.toString()).put("body", "글"), JSONObject())) assertNull(PackSync.readMark(bad.toString()))
        assertNull(PackSync.readMark("글"))
    }

    companion object {
        private const val TOKEN = "github_pat_FAKE"
        private const val REPO = "me/box"
        private val oldFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        private val oldVerifier = HttpsURLConnection.getDefaultHostnameVerifier()

        /** 시험 때마다 새로 만드는 자기 서명 인증서. 이 시험 안에서만 믿는다. */
        private val tls: SSLContext by lazy {
            val f = File.createTempFile("packsync", ".p12").apply { delete(); deleteOnExit() }
            val tool = File(System.getProperty("java.home"), "bin/keytool" + if (File.separatorChar == '\\') ".exe" else "")
            val made = ProcessBuilder(tool.path, "-genkeypair", "-alias", "t", "-keyalg", "RSA", "-keysize", "2048", "-storetype", "PKCS12",
                "-keystore", f.path, "-storepass", "testtest", "-dname", "CN=localhost", "-validity", "2")
                .redirectErrorStream(true).start().run { inputStream.readBytes(); waitFor() }
            check(made == 0)
            val ks = KeyStore.getInstance("PKCS12").apply { f.inputStream().use { load(it, "testtest".toCharArray()) } }
            val km = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm()).apply { init(ks, "testtest".toCharArray()) }
            val trust = object : X509TrustManager {
                override fun checkClientTrusted(c: Array<X509Certificate>, a: String) {}
                override fun checkServerTrusted(c: Array<X509Certificate>, a: String) {}
                override fun getAcceptedIssuers() = arrayOf<X509Certificate>()
            }
            SSLContext.getInstance("TLS").apply { init(km.keyManagers, arrayOf(trust), null) }.also {
                HttpsURLConnection.setDefaultSSLSocketFactory(it.socketFactory)
                HttpsURLConnection.setDefaultHostnameVerifier { _, _ -> true }
            }
        }

        @JvmStatic
        @AfterClass
        fun restore() {
            HttpsURLConnection.setDefaultSSLSocketFactory(oldFactory)
            HttpsURLConnection.setDefaultHostnameVerifier(oldVerifier)
        }
    }
}
