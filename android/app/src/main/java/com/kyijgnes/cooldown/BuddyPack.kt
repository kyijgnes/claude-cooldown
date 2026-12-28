package com.kyijgnes.cooldown

import android.content.Context
import android.graphics.BitmapFactory
import android.net.Uri
import com.kyijgnes.cooldown.play.PlayData
import com.kyijgnes.cooldown.play.PlayStore
import com.kyijgnes.cooldown.update.PackSync
import com.kyijgnes.cooldown.wallpaper.Buddy
import com.kyijgnes.cooldown.wallpaper.Mascot
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.InputStream
import java.security.MessageDigest
import java.util.zip.ZipInputStream

/**
 * 캐릭터팩 — PC 에서 만든 「폰으로 보낼 캐릭터팩」(zip)을 가져와 **앱 안에만** 둔다(2026-11-22).
 *
 * 그림은 남의 것이라 APK·공개 저장소에 안 들어간다. 사용자가 PC 메인 화면 > 위젯 모양 >
 * 「폰으로 보낼 팩 만들기」로 zip 을 만들고 카톡·USB 로 옮겨 캐릭터 화면 > 「캐릭터팩 가져오기」로 고른다.
 * 내 비공개 저장소를 한 번 이어 두면 `update/PackSync` 가 같은 zip 을 알아서 받아 [install] 로 넣는다.
 * PC 가 효과까지 장면으로 구워 넣으므로(`pc/cooldown_pack_export.py`) 폰은 틀기만 한다.
 *
 *     filesDir/buddy/<캐릭터 열쇠>/캐릭터.json   PC 폰팩.json 의 캐릭터 하나 (그림은 이름 끝의 `<해시>.webp` 로 이 폴더에서 찾는다)
 *     filesDir/buddy/<캐릭터 열쇠>/<해시>.webp    장면 묶음 그림
 *
 * - 고른 캐릭터는 `prefs("buddy").active`. ★ **클로디는 가져온 캐릭터가 하나도 없을 때만 선다**(12-28 사용자, PC 와 같다).
 *   고른 것이 없거나, 클로디로 저장돼 있거나, 없는 이름이면 첫 캐릭터(`active`).
 * - ★ 남이 만든 파일을 받는 길이라 다 의심한다: 아는 이름의 파일만(`c<n>/<16 hex>.webp`·폰팩.json),
 *   크기 한도, 그림은 크기를 열어 보고 적힌 칸 수와 맞는지까지. 하나라도 틀리면 아무것도 안 남긴다.
 * - 동작 이름은 PC 폴더 이름 그대로 읽고, 폰이 모르는 이름은 버린다(`Buddy.MOTIONS`).
 * - 「놀이」 칸이 든 캐릭터는 `캐릭터.json` 에 그 칸까지 남긴다(`PlayData` 가 읽는다). 칸이 깨졌으면 그 캐릭터만 놀이 없이 가져온다.
 */
object BuddyPack {
    const val CLAUDI = "클로디"
    const val MAX_CHARS = 8
    private const val FORMAT = 1
    private const val MANIFEST = "폰팩.json"
    private const val MAX_TOTAL = 150L * 1024 * 1024
    private const val MAX_ENTRY = 24L * 1024 * 1024
    private const val MAX_ENTRIES = 3000
    private const val MAX_SIDE = 4096
    private const val MAX_FRAMES = 96
    private const val MAX_PLAY = 1024 * 1024     // 놀이 칸의 글자 수 (실제 팩이 9만쯤)
    private const val PREFS = "buddy"
    private const val K_ACTIVE = "active"
    private const val K_STAMP = "stamp"
    private val PIC = Regex("""c\d{1,2}/[0-9a-f]{16}\.webp""")

    class PackError(msg: String) : Exception(msg)

    private fun prefs(ctx: Context) = ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun root(ctx: Context): File = File(ctx.applicationContext.filesDir, "buddy")

    /** 넣어 둔 캐릭터 이름들 (이름 순). */
    fun names(ctx: Context): List<String> =
        (root(ctx).listFiles() ?: emptyArray()).filter { it.isDirectory && !it.name.startsWith("_") }
            .mapNotNull { dir -> readChar(dir)?.name }.sorted()

    /** 세울 캐릭터 이름. null 이면 클로디(가져온 캐릭터가 하나도 없을 때뿐). */
    fun active(ctx: Context): String? {
        val name = prefs(ctx).getString(K_ACTIVE, null)
        if (name != null && name != CLAUDI && readChar(dirOf(ctx, name)) != null) return name
        return names(ctx).firstOrNull()
    }

    fun setActive(ctx: Context, name: String?) {
        prefs(ctx).edit().putString(K_ACTIVE, name ?: CLAUDI).putLong(K_STAMP, System.nanoTime()).apply()
    }

    /** 바뀐 것을 알아채는 지문 — 고르거나 가져오거나 빼면 바뀐다. 그리는 쪽이 매 프레임 본다. */
    fun stamp(ctx: Context): Long = prefs(ctx).getLong(K_STAMP, 0L)

    private fun touch(ctx: Context) = prefs(ctx).edit().putLong(K_STAMP, System.nanoTime()).apply()

    fun remove(ctx: Context, name: String) {
        dirOf(ctx, name).deleteRecursively()
        PackSync.removed(ctx, name)
        if (prefs(ctx).getString(K_ACTIVE, null) == name) setActive(ctx, null) else touch(ctx)
    }

    private fun dirOf(ctx: Context, name: String) = File(root(ctx), keyOf(name))

    private fun keyOf(name: String): String {
        val d = MessageDigest.getInstance("SHA-1").digest(name.toByteArray(Charsets.UTF_8))
        return d.take(8).joinToString("") { "%02x".format(it) }
    }

    // ---------------------------------------------------------------- 읽기

    /** 세울 캐릭터를 읽는다 (없으면 null = 클로디). 같은 지문이면 읽어 둔 것을 쓴다. */
    fun current(ctx: Context): Buddy.Character? {
        val st = stamp(ctx)
        val cached = cache
        if (cached != null && cached.first == st) return cached.second
        val name = active(ctx)
        val got = name?.let { readChar(dirOf(ctx, it)) }
        cache = st to got
        return got
    }

    @Volatile private var cache: Pair<Long, Buddy.Character?>? = null

    private fun readChar(dir: File): Buddy.Character? = try {
        Buddy.Character.parse(JSONObject(File(dir, "캐릭터.json").readText()), dir)
    } catch (e: Exception) {
        null
    }

    /**
     * 그리는 쪽(배경화면·첫 화면·꾸미기·위젯)이 그리기 전에 부른다 — 고른 캐릭터를 클로디 자리에
     * 세우고(클로디면 비우고) 입은 차림과 사용량 기분을 맞춘다. 차림은 한 벌이라 어디서 입혀도 다 같이 바뀐다.
     */
    fun sync(ctx: Context, mascot: Mascot, raw: Snapshot? = null, now: Long = System.currentTimeMillis()) {
        val ch = current(ctx)
        if (mascot.buddy?.character !== ch) mascot.buddy = ch?.let { Buddy(it) }
        mascot.buddy?.let { dress(ctx, it) }
        if (ch != null && (raw != null || now - mascot.moodAt >= MOOD_EVERY_MS || now < mascot.moodAt)) {
            mascot.mood = moodOf(raw ?: Store.snapshot(ctx), now)
            mascot.moodAt = now
        }
    }

    /** 적어 둔 차림을 입힌다. 바뀐 때만 읽는다. */
    private fun dress(ctx: Context, b: Buddy) {
        if (b.character.play == null) return
        val store = PlayStore(ctx, b.character.name)
        val st = store.stamp()
        if (b.wornStamp == st) return
        b.wornStamp = st
        b.wear(store.outfit(), store.stage())
    }

    /**
     * 사용량 → 기분 네 단계(+ 축하, 설계 3-5): 한도 다 참(5시간·주간) `잠` · 5시간 80% 이상 `허둥` ·
     * 5시간 50% 이상 `보통` · 그 밖 `여유` · 5시간 한도가 막 풀림 `풀림:<시각>`. 주간은 「잠」에만 쓴다(v0.64).
     * 5시간 한도가 없는 계정은 주간이 그 자리를 다 맡는다(`Snapshot.main`). 한도가 사라진 것은 풀린 게
     * 아니라 축하하지 않는다(초기화 시각이 같이 없어진다).
     */
    fun moodOf(raw: Snapshot, now: Long): String {
        val reset = raw.main.endsBy
        // 폰은 클로드 앱이 새 값을 받을 때까지 지난 창의 값을 들고 있다. 그 창이 끝난 지 10분 안이면 막 풀린 것
        if (reset != null && now >= reset && now - reset <= JUST_RESET_MS && (raw.main.pct ?: 0f) > 0f) {
            return "풀림:$reset"
        }
        val s = raw.settled(now)
        val worst = s.limits.mapNotNull { it.pct }.maxOrNull() ?: 0f
        return when {
            worst >= 99.5f -> "잠"
            (s.main.pct ?: 0f) >= 80f -> "허둥"          // 5시간 한도가 있으면 주간은 높아도 뛰지 않는다
            (s.main.pct ?: 0f) >= 50f -> "보통"
            else -> "여유"
        }
    }

    private const val JUST_RESET_MS = 10 * 60_000L

    // ---------------------------------------------------------------- 새 동작 · 놀이 칸 (2026-12-02)

    /**
     * 옛 팩인가 — 폰이 새로 쓰기 시작한 동작 아홉(`Buddy.NEW_MOTIONS`) 가운데 하나도 없으면 참.
     * 캐릭터 화면이 이름 아래에 `새 동작 그림 9개 없음 · PC 에서 팩 다시 만들기` 한 줄을 둔다. 놀이는 빌린 그림으로 다 된다.
     */
    fun lacksNewMotions(ch: Buddy.Character): Boolean = Buddy.NEW_MOTIONS.none { it in ch.motions }

    /** 놀이 칸 칩 이름 — 칩 이름이 곧 하는 법이다. `Mascot.onPlay` 가 이 이름으로 알린다. */
    val PLAYS = listOf("톡", "두 번 톡", "쓸기", "끌기", "던지기")

    private const val K_PLAYED = "played"

    /** 해 본 놀이 (앱을 다시 켜도 남는다). */
    fun played(ctx: Context): Set<String> =
        prefs(ctx).getStringSet(K_PLAYED, null)?.filter { it in PLAYS }?.toSet() ?: emptySet()

    /** 해 본 놀이 하나를 남긴다. 처음 해 본 것이면 참(칩을 채울 때). */
    fun markPlayed(ctx: Context, play: String): Boolean {
        if (play !in PLAYS) return false
        val now = played(ctx)
        if (play in now) return false
        prefs(ctx).edit().putStringSet(K_PLAYED, HashSet(now + play)).apply()
        return true
    }
    private const val MOOD_EVERY_MS = 5_000L

    // ---------------------------------------------------------------- 가져오기

    /** zip 을 가져온다. 가져온 캐릭터 이름들을 돌려준다(고른 캐릭터는 안 바꾼다. 고른 것이 없었으면 첫 캐릭터가 선다). */
    fun import(ctx: Context, uri: Uri): List<String> {
        val input = ctx.contentResolver.openInputStream(uri) ?: throw PackError("파일을 못 읽음")
        return input.use { importStream(ctx, it) }
    }

    fun importStream(ctx: Context, input: InputStream): List<String> =
        install(ctx, input).also { PackSync.byHand(ctx, it) }

    /**
     * 팩을 넣고 팩에 든 캐릭터 이름들을 낸다. `skip` 은 안 넣을 이름, `drop` 은 팩에 든 이름들을 받아 뺄 이름을 낸다.
     * ★ 전부 풀고 검사한 뒤에 한꺼번에 바꿔 끼운다. 도중에 틀어지면 지금 팩이 그대로 남는다.
     */
    internal fun install(
        ctx: Context, input: InputStream, skip: Set<String> = emptySet(), drop: (Set<String>) -> Set<String> = { emptySet() },
    ): List<String> = synchronized(lock) {
        val base = root(ctx)
        base.mkdirs()
        base.listFiles { f -> f.name.startsWith(STAGING) }?.forEach { it.deleteRecursively() }   // 넣다가 앱이 죽은 자리
        val tmp = File(base, "$STAGING ${System.nanoTime()}")
        try {
            tmp.mkdirs()
            val manifest = unzip(input, tmp)
            val chars = plan(manifest, tmp)
            val all = chars.map { it.first }
            val gone = drop(all.toSet())
            if ((names(ctx).toSet() - gone + (all - skip)).size > MAX_CHARS) {
                throw PackError("캐릭터는 ${MAX_CHARS}명까지 · 하나 빼고 가져오기")
            }
            val ready = chars.filter { it.first !in skip }.map { (name, obj, pics) ->
                val staging = File(tmp, "_" + keyOf(name))
                staging.mkdirs()
                for (pic in pics) {
                    val src = File(tmp, pic)
                    src.copyTo(File(staging, src.name), overwrite = true)
                }
                File(staging, "캐릭터.json").writeText(obj.toString())
                staging to dirOf(ctx, name)
            }
            swap(ready, tmp)
            for (name in gone) dirOf(ctx, name).deleteRecursively()
            if (prefs(ctx).getString(K_ACTIVE, null) in gone) setActive(ctx, null) else touch(ctx)
            all
        } finally {
            tmp.deleteRecursively()
        }
    }

    /** 같은 이름은 새것으로 바꾼다. 하나라도 못 바꾸면 바꾼 것까지 전부 되돌린다. */
    private fun swap(ready: List<Pair<File, File>>, tmp: File) {
        val done = ArrayList<Pair<File, File>>()   // (제자리, 옛것을 치워 둔 자리)
        for ((staging, final) in ready) {
            val old = File(tmp, "옛 ${final.name}")
            var ok = !final.exists() || final.renameTo(old)
            if (ok) {
                done.add(final to old)
                ok = staging.renameTo(final)
            }
            if (!ok) {
                for ((f, o) in done.asReversed()) {
                    f.deleteRecursively()
                    if (o.exists()) o.renameTo(f)
                }
                throw PackError("저장 못 함")
            }
        }
    }

    private const val STAGING = "_가져오는 중"
    private val lock = Any()

    /** zip 을 풀어 폰팩.json 을 낸다. 모르는 파일·큰 파일이 있으면 거절. */
    private fun unzip(input: InputStream, into: File): JSONObject {
        var manifest: JSONObject? = null
        var total = 0L
        var count = 0
        try {
            ZipInputStream(input.buffered()).use { z ->
                while (true) {
                    val entry = z.nextEntry ?: break
                    if (entry.isDirectory) continue
                    if (++count > MAX_ENTRIES) throw PackError("파일이 너무 많은 팩")
                    val name = entry.name
                    val bytes = readCapped(z)
                    total += bytes.size
                    if (total > MAX_TOTAL) throw PackError("팩이 너무 큼")
                    when {
                        name == MANIFEST -> manifest = try {
                            JSONObject(String(bytes, Charsets.UTF_8))
                        } catch (e: Exception) {
                            throw PackError("팩 정보가 깨짐")
                        }
                        PIC.matches(name) -> File(into, name).apply { parentFile?.mkdirs() }.writeBytes(bytes)
                        name == "팩.json" ->   // PC 끼리 주고받는 캐릭터팩 (그림이 안 구워진 것)
                            throw PackError("PC 의 「폰으로 보낼 팩 만들기」로 만든 파일이 아님")
                        else -> throw PackError("팩 안에 모르는 파일")
                    }
                }
            }
        } catch (e: PackError) {
            throw e
        } catch (e: Exception) {
            throw PackError("캐릭터팩 파일이 아님")
        }
        return manifest ?: throw PackError("PC 의 「폰으로 보낼 팩 만들기」로 만든 파일이 아님")
    }

    private fun readCapped(z: ZipInputStream): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        val buf = ByteArray(64 * 1024)
        var left = MAX_ENTRY
        while (true) {
            val n = z.read(buf)
            if (n < 0) break
            left -= n
            if (left < 0) throw PackError("그림 한 장이 너무 큼")
            out.write(buf, 0, n)
        }
        return out.toByteArray()
    }

    /** 폰팩.json 을 걸러 [(이름, 캐릭터 JSON, 쓰는 그림들)] 을 낸다. 그림은 크기까지 맞는지 본다. */
    private fun plan(m: JSONObject, dir: File): List<Triple<String, JSONObject, Set<String>>> {
        val fmt = m.optInt("형식", -1)
        if (fmt < 1) throw PackError("팩 정보가 깨짐")
        if (fmt > FORMAT) throw PackError("더 새 버전에서 만든 팩 · 앱 업데이트 필요")
        val arr = m.optJSONArray("캐릭터") ?: throw PackError("팩 정보가 깨짐")
        val out = ArrayList<Triple<String, JSONObject, Set<String>>>()
        for (i in 0 until arr.length()) {
            val c = arr.optJSONObject(i) ?: continue
            val name = c.optString("이름").trim().filter { it.code >= 32 && it !in "\\/:*?\"<>|" }.trim()
            if (name.isEmpty() || name == CLAUDI || name.startsWith("_")) continue
            val folder = c.optString("폴더")
            val motions = c.optJSONObject("동작") ?: continue
            val keep = JSONObject()
            val pics = LinkedHashSet<String>()
            for (mo in motions.keys()) {
                if (mo !in Buddy.MOTIONS) continue   // 폰이 모르는 동작은 버린다
                val list = motions.optJSONArray(mo) ?: continue
                val good = JSONArray()
                for (k in 0 until list.length()) {
                    val e = list.optJSONObject(k) ?: continue
                    if (!checkClip(e, folder, dir)) continue
                    pics.add(e.getString("그림"))
                    good.put(e)
                }
                if (good.length() > 0) keep.put(mo, good)
            }
            if (keep.length() == 0) continue
            val ch = JSONObject().put("이름", name)
                .put("보는 쪽", if (c.optString("보는 쪽") == "왼쪽") "왼쪽" else "오른쪽").put("동작", keep)
            playPics(c, ch, folder, dir)?.let { pics.addAll(it) }
            out.add(Triple(name, ch, pics))
        }
        if (out.isEmpty()) throw PackError("그림 없는 팩")
        if (out.map { it.first }.toSet().size != out.size) throw PackError("이름이 겹치는 캐릭터가 든 팩")
        return out
    }

    /** 놀이 칸이 쓸 만하면 `ch` 에 옮겨 담고 그 칸이 쓰는 그림들을 준다. 없거나 깨졌으면 아무것도 안 하고 null. */
    private fun playPics(c: JSONObject, ch: JSONObject, folder: String, dir: File): Set<String>? {
        val play = c.optJSONObject(PlayData.KEY) ?: return null
        if (play.toString().length > MAX_PLAY) return null
        val pics = LinkedHashSet<String>()
        ch.put(PlayData.KEY, play)
        PlayData.read(ch, File(dir, folder)) { e ->
            pics.add(e.optString("그림"))
            if (e.has("ms")) checkClip(e, folder, dir) else checkStill(e, folder, dir)
        }?.let { return pics }
        ch.remove(PlayData.KEY)
        return null
    }

    /** 한 장짜리 그림(물건·옷장). */
    private fun checkStill(e: JSONObject, folder: String, dir: File): Boolean =
        checkClip(JSONObject().put("그림", e.optString("그림")).put("폭", e.optInt("폭")).put("높이", e.optInt("높이"))
            .put("열", 1).put("ms", JSONArray().put(100)), folder, dir)

    private fun checkClip(e: JSONObject, folder: String, dir: File): Boolean {
        val pic = e.optString("그림")
        if (!PIC.matches(pic) || !pic.startsWith("$folder/")) return false
        val w = e.optInt("폭"); val h = e.optInt("높이"); val cols = e.optInt("열")
        val ms = e.optJSONArray("ms") ?: return false
        val n = ms.length()
        if (w !in 1..MAX_SIDE || h !in 1..MAX_SIDE || cols !in 1..MAX_FRAMES || n !in 1..MAX_FRAMES) return false
        for (k in 0 until n) if (ms.optInt(k, -1) !in 1..60_000) return false
        val loop = e.optInt("되감기", 0)
        if (loop !in 0 until n) e.put("되감기", 0)
        val f = File(dir, pic)
        if (!f.isFile) return false
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(f.path, o)
        val rows = (n + cols - 1) / cols
        return o.outWidth >= w * minOf(cols, n) && o.outHeight >= h * rows
    }
}
