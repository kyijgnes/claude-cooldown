package com.kyijgnes.cooldown.update

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import com.kyijgnes.cooldown.BuddyPack
import com.kyijgnes.cooldown.Refresher
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.security.MessageDigest
import java.util.concurrent.atomic.AtomicBoolean

/**
 * PC 가 비공개 저장소에 올린 폰팩을 알아서 받는다. 올리는 쪽은 `pc/cooldown_pack_sync.py`.
 *
 * - 저장소의 `pack` 릴리스 본문(표시)만 읽고, 해시가 지난번과 다를 때만 첨부를 받는다.
 * - 하루 한 번 [UpdateWorker] 가 부른다. 요금 없는 망이 아니면 안 받고, 그 망이 잡힐 때 [PackWorker] 가 받는다.
 * - 크기·해시가 맞아야 `BuddyPack.install` 로 넘긴다. 거기서 하나라도 틀리면 지금 팩이 그대로 남는다.
 * - **PC 에서 뺀 캐릭터**는 여기로 받은 것만 뺀다. 손으로 가져온 캐릭터는 안 뺀다(이름이 같으면 PC 것으로 바뀐다).
 *   폰에서 뺀 캐릭터는 저절로 되살리지 않고, 「지금 받기」를 누르면 다 받는다.
 */
object PackSync {

    enum class Trouble { NONE, RELINK, NO_PACK, NET, PACK }

    enum class Linked { OK, NOT_TOKEN, REFUSED, NO_REPO, NET, NO_KEY }

    /** 화면이 읽는 지금 상태. `at` 은 마지막으로 받은 때(없으면 0). */
    data class View(val repo: String, val at: Long, val trouble: Trouble, val why: String, val waiting: Boolean)

    internal data class Mark(val asset: Long, val size: Long, val sha: String)

    /** 받는 중이면 0..100, 푸는 중이면 100, 아니면 -1. */
    @Volatile
    var progress = -1
        private set

    private val running = AtomicBoolean(false)
    val busy: Boolean get() = running.get()

    internal var wire: (String) -> PackWire = { PackWire(it) }
    internal var later: (Context) -> Unit = PackWorker::start

    private const val PREFS = "packsync"
    private const val REPO = "repo"
    private const val SHA = "sha"
    private const val AT = "at"
    private const val TROUBLE = "trouble"
    private const val WHY = "why"
    private const val WAITING = "waiting"
    private const val BAD = "bad_sha"           // 받아 보니 못 쓰는 팩. 저절로는 다시 안 받는다
    private const val NAMES = "names"           // 마지막 팩에 든 캐릭터들
    private const val MINE = "from_pc"          // 그 가운데 여기로 받아 들어온 것
    private const val LEFT_OUT = "left_out"     // 폰에서 뺀 것
    private const val MAX_SIZE = 160L * 1024 * 1024
    private const val MAX_LOOK = 20

    private val REPO_NAME = Regex("[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}")
    private val TOKEN = Regex("github_pat_[A-Za-z0-9_]{1,300}")
    private val SHA256 = Regex("[0-9a-f]{64}")
    private val FILE = Regex("pack-[0-9a-f]{16}\\.zip")

    private fun prefs(ctx: Context) = ctx.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun names(ctx: Context, key: String): Set<String> = prefs(ctx).getStringSet(key, null)?.toSet() ?: emptySet()

    /** 연결 상태. 연결 전이면 null. */
    fun view(ctx: Context): View? {
        val p = prefs(ctx)
        val repo = p.getString(REPO, null) ?: return null
        val trouble = Trouble.entries.firstOrNull { it.name == p.getString(TROUBLE, null) } ?: Trouble.NONE
        return View(repo, p.getLong(AT, 0L), trouble, p.getString(WHY, "") ?: "", p.getBoolean(WAITING, false))
    }

    // ---------------------------------------------------------------- 연결

    /**
     * 토큰이 맞는지 보고 저장한다. **작업 스레드에서** 부를 것. 저장소 이름을 안 주면 토큰이 볼 수 있는
     * 비공개 저장소에서 팩이 올라간 것을 찾는다(하나뿐이면 아직 안 올라갔어도 그것).
     */
    fun connect(ctx: Context, tokenText: String, repoText: String = ""): Linked {
        val token = tokenText.trim()
        if (!TOKEN.matches(token)) return Linked.NOT_TOKEN   // 계정 전체를 여는 옛 토큰은 안 받는다
        val w = wire(token)
        val repo = try {
            if (repoText.isBlank()) find(w) else check(w, repoText)
        } catch (e: PackWire.Refused) {
            return when {
                e.code == 401 -> Linked.REFUSED
                e.relink -> Linked.NO_REPO
                else -> Linked.NET
            }
        } catch (e: IOException) {
            return Linked.NET
        } catch (e: org.json.JSONException) {
            return Linked.NET
        } ?: return Linked.NO_REPO
        try {
            TokenBox.save(ctx, token)
        } catch (e: Exception) {
            return Linked.NO_KEY
        }
        val p = prefs(ctx)
        val edit = p.edit()
        if (p.getString(REPO, null) != repo) edit.clear()   // 같은 저장소면 받은 기록을 이어 간다
        edit.putString(REPO, repo).remove(TROUBLE).remove(WHY).commit()
        return Linked.OK
    }

    /** 토큰과 기록을 지운다. 받은 캐릭터는 남는다. */
    fun disconnect(ctx: Context) {
        TokenBox.clear(ctx)
        prefs(ctx).edit().clear().commit()
    }

    private fun check(w: PackWire, text: String): String? {
        val name = text.trim().removePrefix("https://").removePrefix("github.com/").trimEnd('/').removeSuffix(".git")
        if (!REPO_NAME.matches(name)) return null
        val o = JSONObject(w.text("/repos/$name"))
        return if (o.optBoolean("private")) o.optString("full_name").takeIf { REPO_NAME.matches(it) } else null
    }

    private fun find(w: PackWire): String? {
        val arr = JSONArray(w.text("/user/repos?visibility=private&sort=pushed&per_page=100"))
        val own = (0 until arr.length()).mapNotNull { arr.optJSONObject(it) }
            .filter { it.optBoolean("private") }.map { it.optString("full_name") }.filter { REPO_NAME.matches(it) }
        return own.take(MAX_LOOK).firstOrNull { repo ->
            try {
                mark(w, repo) != null
            } catch (e: PackWire.Refused) {
                if (!e.relink) throw e
                false
            }
        } ?: own.singleOrNull()
    }

    // ---------------------------------------------------------------- 받기

    /**
     * 바뀌었으면 받는다. **작업 스레드에서** 부를 것. `manual` 은 「지금 받기」: 폰에서 뺀 캐릭터와 전에 실패한 팩도 받는다.
     * 다시 해 볼 만한 실패(망이 끊김)면 false.
     */
    fun run(ctx: Context, manual: Boolean, stopped: () -> Boolean = { false }): Boolean {
        val repo = prefs(ctx).getString(REPO, null) ?: return true
        if (!running.compareAndSet(false, true)) return true
        try {
            val token = TokenBox.load(ctx) ?: return end(ctx, repo, Trouble.RELINK)
            return pull(ctx, repo, wire(token), manual, stopped)
        } catch (e: PackWire.Refused) {
            return end(ctx, repo, if (e.relink) Trouble.RELINK else Trouble.NET)
        } catch (e: BuddyPack.PackError) {
            return end(ctx, repo, Trouble.PACK, e.message ?: "")
        } catch (e: Exception) {
            return end(ctx, repo, Trouble.NET)
        } finally {
            progress = -1
            running.set(false)
        }
    }

    private fun pull(ctx: Context, repo: String, w: PackWire, manual: Boolean, stopped: () -> Boolean): Boolean {
        val p = prefs(ctx)
        val mark = try {
            mark(w, repo)
        } catch (e: PackWire.Refused) {
            if (e.code != 404) throw e
            w.text("/repos/$repo")   // 저장소는 보이는데 릴리스만 없으면 아직 안 올린 것이다
            null
        } ?: return end(ctx, repo, Trouble.NO_PACK)
        val have = BuddyPack.names(ctx).toSet()
        if (mark.sha == p.getString(SHA, null) && !(manual && !have.containsAll(names(ctx, NAMES)))) {
            return end(ctx, repo, Trouble.NONE)
        }
        if (!manual && mark.sha == p.getString(BAD, null)) return true
        if (!free(ctx)) {
            p.edit().putBoolean(WAITING, true).remove(TROUBLE).remove(WHY).commit()
            later(ctx)
            return true
        }
        val zip = File(File(ctx.cacheDir, "pack").apply { mkdirs() }, "pack.zip")
        try {
            try {
                download(w, repo, mark, zip, stopped)
            } catch (e: PackWire.Refused) {
                if (e.code != 404) throw e
                throw IOException("replaced")   // 표시를 읽은 사이에 PC 가 새것으로 바꿨다. 연결은 멀쩡하다
            }
            if (p.getString(REPO, null) != repo) return true   // 받는 사이에 연결을 끊었다
            val skip = if (manual) emptySet() else names(ctx, LEFT_OUT)
            val mine = names(ctx, MINE)
            val got = try {
                zip.inputStream().use { BuddyPack.install(ctx, it, skip) { now -> mine - now } }.toSet()
            } catch (e: BuddyPack.PackError) {
                p.edit().putString(BAD, mark.sha).commit()
                throw e
            }
            p.edit().putString(SHA, mark.sha).putLong(AT, System.currentTimeMillis()).remove(BAD)
                .putStringSet(NAMES, HashSet(got - skip)).putStringSet(MINE, HashSet(got - skip))
                .putStringSet(LEFT_OUT, HashSet(skip intersect got)).commit()
        } finally {
            zip.delete()
        }
        end(ctx, repo, Trouble.NONE)
        Refresher.renderAll(ctx)
        return true
    }

    /** 결과를 적는다. 망이 끊긴 것만 다시 해 볼 만하다(false). */
    private fun end(ctx: Context, repo: String, trouble: Trouble, why: String = ""): Boolean {
        val p = prefs(ctx)
        if (p.getString(REPO, null) == repo) {   // 그 사이에 연결을 끊었으면 안 적는다
            p.edit().putString(TROUBLE, trouble.name).putString(WHY, why).remove(WAITING).commit()
        }
        return trouble != Trouble.NET
    }

    private fun download(w: PackWire, repo: String, mark: Mark, to: File, stopped: () -> Boolean) {
        progress = 0
        val sha = MessageDigest.getInstance("SHA-256")
        var got = 0L
        to.outputStream().use { out ->
            w.file("/repos/$repo/releases/assets/${mark.asset}", mark.size) { b, n ->
                if (stopped()) throw IOException("stopped")
                out.write(b, 0, n)
                sha.update(b, 0, n)
                got += n
                progress = (got * 100 / mark.size).toInt()
            }
        }
        val hex = sha.digest().joinToString("") { "%02x".format(it) }
        if (got != mark.size || hex != mark.sha) throw IOException("hash")
    }

    private fun mark(w: PackWire, repo: String): Mark? = readMark(w.text("/repos/$repo/releases/tags/pack"))

    /** 릴리스 응답 → 받을 첨부. 표시가 없거나 표시와 첨부가 안 맞으면 null. */
    internal fun readMark(body: String): Mark? = try {
        val rel = JSONObject(body)
        val m = JSONObject(rel.optString("body"))
        val name = m.optString("파일")
        val size = m.optLong("크기")
        val sha = m.optString("sha256")
        val list = rel.optJSONArray("assets") ?: JSONArray()
        val asset = (0 until list.length()).mapNotNull { list.optJSONObject(it) }.firstOrNull {
            it.optString("name") == name && it.optString("state") == "uploaded" && it.optLong("size") == size
        }
        if (asset == null || m.optInt("형식") != 1 || !FILE.matches(name) || !SHA256.matches(sha) ||
            size !in 1..MAX_SIZE || asset.optLong("id") <= 0
        ) null else Mark(asset.optLong("id"), size, sha)
    } catch (e: org.json.JSONException) {
        null
    }

    /** 요금 없는 망(와이파이)인가. */
    internal fun free(ctx: Context): Boolean {
        val cm = ctx.getSystemService(ConnectivityManager::class.java) ?: return false
        val caps = cm.getNetworkCapabilities(cm.activeNetwork ?: return false) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
    }

    // ---------------------------------------------------------------- 손으로 한 것 (BuddyPack 이 알린다)

    /** 손으로 가져온 캐릭터는 PC 에서 빼도 안 뺀다. */
    internal fun byHand(ctx: Context, got: Collection<String>) {
        val p = prefs(ctx)
        if (!p.contains(REPO)) return
        p.edit().putStringSet(MINE, HashSet(names(ctx, MINE) - got.toSet()))
            .putStringSet(LEFT_OUT, HashSet(names(ctx, LEFT_OUT) - got.toSet())).commit()
    }

    /** 폰에서 뺀 캐릭터는 저절로 되살리지 않는다. */
    internal fun removed(ctx: Context, name: String) {
        val p = prefs(ctx)
        if (!p.contains(REPO)) return
        p.edit().putStringSet(MINE, HashSet(names(ctx, MINE) - name))
            .putStringSet(LEFT_OUT, HashSet(names(ctx, LEFT_OUT) + name)).commit()
    }
}
