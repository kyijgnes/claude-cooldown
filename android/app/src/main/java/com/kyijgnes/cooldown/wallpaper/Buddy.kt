package com.kyijgnes.cooldown.wallpaper

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.BitmapRegionDecoder
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import com.kyijgnes.cooldown.play.Play
import com.kyijgnes.cooldown.play.PlayData
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * 클로디 자리에 서는 **캐릭터팩 캐릭터**를 틀고 그린다(2026-11-22). 가져오기·고르기는 `BuddyPack`.
 *
 * 노는 규칙은 클로디(`Mascot`) 것을 그대로 쓴다 — 누르기·박자·꾹·기절(→ 공룡알)·딴짓·자리 비움이 같은 때 일어나고,
 * `Mascot` 이 지금 무엇을 하는지(`Mascot.buddyMotion`)를 동작 이름으로 넘기면 여기서 그 동작 그림을 튼다.
 *
 * - ★ **1모션 원칙(PC 바 캐릭터와 같다):** 상호작용 하나 동안 그림 하나. 같은 동작이 이어지는 동안 그림을
 *   안 바꾸고, 자꾸 눌러 단계가 오를 때(놀람 → 짜증 → 화남 → 포기)만 바꾼다. 상호작용 그림은 끝까지
 *   한 번은 다 틀고(`HOLD_MAX_MS` 까지) 평소 동작으로 돌아간다. 같은 동작을 또 누르면 처음부터(`seq`).
 * - 그림은 PC 가 장면으로 구워 보낸다(효과·빌려 온 그림·장면 길이까지). 여기는 장면 길이(ms)대로 넘길 뿐이다.
 *   `되감기` 가 있으면 끝까지 튼 뒤 그 장면부터 되풀이한다. 한 번만 트는 동작(`ONCE`)은 끝 장면에 멈춘다.
 * - 시간은 `Mascot` 의 프레임(30fps)으로 센다 — 폰 없이 뽑는 미리보기가 돌릴 때마다 같다.
 * - 놀이가 있는 캐릭터는 **입은 차림**(`wear`)의 표에서만 동작을 찾고, 놀이 장면은 무대가 `play` 로 한 장씩 튼다.
 */
class Buddy(val character: Character) {

    /** `faces` 는 그림이 보는 쪽(오른쪽·왼쪽·정면, 빈 값이면 캐릭터를 따름), `size` 는 캐릭터 키의 몇 배로 그리나. */
    class Clip(val file: File, val w: Int, val h: Int, val cols: Int, val ms: IntArray, val loopFrom: Int,
               val faces: String = "", val size: Float = 1f) {
        val total = ms.sum()
        private val loopStart = ms.take(loopFrom).sum()

        /** `elapsed` ms 에 보일 장면 번호. `once` 면 끝 장면에 멈춘다. */
        fun frameAt(elapsed: Long, once: Boolean): Int {
            var t = elapsed
            if (t >= total) {
                if (once) return ms.size - 1
                val span = total - loopStart
                t = if (span <= 0) total - 1L else loopStart + (t - loopStart) % span
            }
            var acc = 0L
            for (i in ms.indices) {
                acc += ms[i]
                if (t < acc) return i
            }
            return ms.size - 1
        }

        fun cell(i: Int): Rect {
            val x = (i % cols) * w
            val y = (i / cols) * h
            return Rect(x, y, x + w, y + h)
        }

        /** 이 그림이 `dir`(-1 왼쪽 / 1 오른쪽)을 보게 하려면 좌우를 뒤집어야 하나. PC `cooldown_pack.flips` 와 같다. */
        fun flips(dir: Int, charRight: Boolean): Boolean =
            faces != FRONT && (dir > 0) != (if (faces.isEmpty()) charRight else faces == "오른쪽")

        companion object {
            /** 폰팩의 장면 칸 하나. 그림은 `dir` 바로 아래에서 찾는다(놀이 칸에는 `c0/` 가 앞에 붙은 채 남아 있다). */
            fun read(e: JSONObject, dir: File): Clip {
                val list = e.getJSONArray("ms")
                val size = e.optDouble("크기", 1.0)
                return Clip(file(e, dir), e.getInt("폭"), e.getInt("높이"), e.getInt("열"),
                    IntArray(list.length()) { list.getInt(it) }, e.optInt("되감기", 0).takeIf { it in 0 until list.length() } ?: 0,
                    e.optString("보는 쪽").takeIf { it in FACES } ?: "", if (size.isNaN()) 1f else size.coerceIn(0.5, 3.0).toFloat())
            }

            fun file(e: JSONObject, dir: File) = File(dir, e.getString("그림").substringAfterLast('/'))
        }
    }

    /** `play` 는 놀이 자료. 없는 캐릭터가 더 많다(그러면 아무것도 달라지지 않는다). */
    class Character(val name: String, val facesRight: Boolean, val motions: Map<String, List<Clip>>, val play: Play? = null) {
        companion object {
            fun parse(o: JSONObject, dir: File) = Character(o.getString("이름"), o.optString("보는 쪽") != "왼쪽",
                table(o.getJSONObject("동작"), dir), PlayData.read(o, dir))

            /** 동작 이름 → 후보들. */
            fun table(ms: JSONObject, dir: File): Map<String, List<Clip>> {
                val out = HashMap<String, List<Clip>>()
                for (m in ms.keys()) {
                    val arr: JSONArray = ms.getJSONArray(m)
                    out[m] = (0 until arr.length()).map { Clip.read(arr.getJSONObject(it), dir) }
                }
                return out
            }
        }

        /** 그 동작의 후보들 — 없으면 빌린다. 차림을 입었으면 그 차림 표에서만 찾는다(맨몸 그림이 안 나온다). */
        fun clips(motion: String, outfit: String = "", stage: String = ""): List<Clip> =
            find(play?.layer(outfit, stage) ?: motions, motion)
    }

    // ---------------------------------------------------------------- 차림
    var outfit = ""
        private set
    var stage = ""
        private set
    private var dressed = false        // 막 갈아입었다: 같은 동작이어도 새 차림 그림으로 바꾼다
    /** `BuddyPack.sync` 가 마지막으로 맞춘 차림 번호. */
    var wornStamp = -1L

    /** 이 차림(과 단계)을 입힌다. 다음 `update` 부터 모든 동작을 그 차림 표에서 찾는다. 놀이 자료에 없는 이름이면 맨몸. */
    fun wear(outfit: String, stage: String = "") {
        val o = outfit.takeIf { character.play?.outfits?.containsKey(it) == true } ?: ""
        val s = if (o.isEmpty()) "" else stage
        if (o == this.outfit && s == this.stage) return
        this.outfit = o
        this.stage = s
        dressed = true
        warm(character.play?.rest(o, s))
    }

    // ---------------------------------------------------------------- 놀이 장면
    private var scene: Clip? = null
    private var pace = 1f
    private var once = false

    /** 지금 트는 놀이 장면. 없으면 null. */
    val playing: Clip? get() = scene

    /**
     * 놀이 장면 하나를 프레임 `f` 부터 튼다. `pace` 는 넘기는 빠르기, `once` 면 끝 장면에 멈춘다.
     * 아직 안 펼쳐졌으면 펼치기를 시켜 두고 거짓을 준다. 그동안 지금 그림이 그대로 돈다(평소 그림이 끼지 않는다).
     * 참이 올 때까지 매 프레임 부르면 된다. 끝내는 것은 `endPlay`.
     */
    fun play(clip: Clip, f: Int, pace: Float = 1f, once: Boolean = false): Boolean {
        if (!Sheets.ready(clip.file)) {
            warm(clip)
            return false
        }
        scene = clip
        this.clip = clip
        this.pace = pace
        this.once = once
        startF = f
        return true
    }

    /** 놀이 장면을 접는다. 다음 `update` 가 원래 동작을 새로 고른다. */
    fun endPlay() {
        if (scene == null) return
        scene = null
        pace = 1f
        dressed = true
    }

    /** 곧 틀 그림들을 일꾼 스레드에서 미리 펼친다. */
    fun warm(vararg clips: Clip?) {
        for (c in clips) if (c != null) Sheets.warm(c.file, id)
    }

    /** 화면이 숨었다: 이 캐릭터가 펼친 그림을 놓는다. 지금 차림의 서기만 남긴다(다른 화면이 같이 쓰는 그림은 그쪽이 놓을 때까지 산다). */
    fun letGo() {
        endPlay()
        Sheets.drop(id, listOfNotNull(character.clips("서기", outfit, stage).firstOrNull()?.file))
    }

    /** 다시 안 쓴다: 서기까지 다 놓는다. */
    fun close() = Sheets.drop(id)

    private val id = ids.incrementAndGet()

    // ---------------------------------------------------------------- 지금 트는 것
    private var motion = ""
    private var clip: Clip? = null
    private var startF = 0
    private var seq = -1

    /** 지금 보이는 동작 (시험·미리보기용). */
    val showing: String get() = motion

    /**
     * 이 프레임에 보일 동작을 정한다. `want` 는 `Mascot` 이 지금 하는 것, `seq` 는 누를 때마다 오르는 번호,
     * `f` 는 프레임 번호.
     */
    fun update(want: String, seq: Int, f: Int) {
        if (scene != null) {           // 놀이 장면은 무대가 접을 때까지 그대로다
            this.seq = seq
            return
        }
        if (dressed) {
            dressed = false
            start(want, f, keep = false)
            this.seq = seq
            return
        }
        val cur = clip
        // 이어지는 상호작용(끌림·날아감·어질…)은 입력이 끝나면 곧바로 다음 것으로 넘어간다 (붙잡지 않는다)
        val playing = cur != null && motion in INTERACT && motion !in CONTINUOUS &&
            (f - startF) * FRAME_MS < minOf(cur.total.toLong(), HOLD_MAX_MS)
        when {
            want == motion && want in INTERACT && seq != this.seq -> start(want, f, keep = true)  // 또 눌렀다: 처음부터
            want == motion -> {
                // 평소 동작은 한참 틀었으면 다른 후보로 갈아 끼운다 (늘 같은 그림만 안 보이게)
                if (want in EVERYDAY && cur != null && (f - startF) * FRAME_MS >= maxOf(cur.total.toLong(), SWAP_MS)) {
                    start(want, f, keep = false)
                }
            }
            // 상호작용 그림이 아직 안 끝났으면 평소 동작이 끼어들지 못한다 (1모션)
            playing && want !in INTERACT && want !in STATES_URGENT -> Unit
            else -> start(want, f, keep = false)
        }
        this.seq = seq
    }

    private fun start(want: String, f: Int, keep: Boolean) {
        val all = character.clips(want, outfit, stage)
        val next = when {
            all.isEmpty() -> null
            keep && clip != null && clip in all -> clip
            want in INTERACT -> all[0]                       // 상호작용은 늘 같은 반응
            else -> {                                        // 평소 동작: 방금 것은 피해서 하나 (자리 난수)
                val pool = all.filter { it !== clip }.ifEmpty { all }
                pool[((f.toLong() * 2654435761L) ushr 7).mod(pool.size.toLong()).toInt()]
            }
        }
        motion = want
        clip = next
        startF = f
    }

    /**
     * 그린다. 발 가운데가 (`footX`,`footY`), 서 있는 키가 `height` px(그림의 「크기」 는 여기서 곱한다). `dir` 은 보는 쪽(-1 왼쪽 / 1 오른쪽).
     * 그림 칸의 바닥 가운데가 발 자리다(PC 가 바닥 가운데로 맞춰 굽는다).
     * `lean` 은 **휘청임**(어질 그림이 없는 옛 팩. 발을 붙인 채 비스듬히, 키 1 에 대한 머리 쪽 가로 밀림, 양수면 머리가 오른쪽으로),
     * `squash` 는 세로로 눌리는 정도(0~1, 먹기 그림이 없는 옛 팩의 씹기·꽈당 눌림).
     */
    fun draw(c: Canvas, footX: Float, footY: Float, height: Float, dir: Int, f: Int, alpha: Int = 255,
             lean: Float = 0f, squash: Float = 0f) {
        val cl = clip ?: return
        val bmp = Sheets.get(cl.file, id) ?: return
        val i = if (scene != null) cl.frameAt(((f - startF) * FRAME_MS * pace).toLong(), once)
        else cl.frameAt((f - startF) * FRAME_MS, motion in ONCE)
        val tall = height * cl.size
        val dw = cl.w * (tall / cl.h)
        val dst = RectF(footX - dw / 2f, footY - tall, footX + dw / 2f, footY)
        val flip = cl.flips(dir, character.facesRight)
        paint.alpha = alpha
        val bent = lean != 0f || squash != 0f
        if (bent) {                            // 발 자리를 붙박고 기울이거나 누른다
            c.save()
            c.translate(footX, footY)
            if (lean != 0f) c.skew(-lean, 0f)  // y 가 위(음수)일수록 x 가 lean 쪽으로
            if (squash != 0f) c.scale(1f + squash * 0.35f, 1f - squash * 0.5f)
            c.translate(-footX, -footY)
        }
        if (flip) {
            c.save()
            c.scale(-1f, 1f, footX, footY)
        }
        c.drawBitmap(bmp, cl.cell(i), dst, paint)
        if (flip) c.restore()
        if (bent) c.restore()
    }

    /** 그려질 폭 (px) — 누름 판정에 쓴다. */
    fun widthAt(height: Float): Float {
        val cl = clip ?: character.clips("서기", outfit, stage).firstOrNull() ?: return height
        return cl.w * height * cl.size / cl.h
    }

    /** 지금 그림의 「크기」 (1 이 넘으면 머리에 쓴 것이 캐릭터 키 위로 나온다). */
    val size: Float get() = clip?.size ?: 1f

    private val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)

    companion object {
        const val FRAME_MS = 33L
        const val HOLD_MAX_MS = 3_500L   // 상호작용 그림을 끝까지 틀어 주는 한도 (긴 움짤은 여기서 끊는다)
        const val SWAP_MS = 6_000L       // 평소 그림을 이만큼 틀면 다른 후보로

        /** 2026-12-02 폰이 새로 쓰기 시작한 동작 아홉 (끌기·흔들기·던지기·쓸기·충전). PC 팩에 이미 있다.
         *  `허우적` 은 12-28 에 폰을 기울이고 거꾸로 드는 반응을 뺀 뒤로 부르는 곳이 없다(이름은 팩과 맞춰 둔다). */
        val NEW_MOTIONS = setOf("어질", "헤롱", "끌림", "날아감", "헉헉", "꽈당", "허우적", "간지럼", "먹기")

        /** 놀이가 제 그림이 없을 때 대신 쓰는 넷과 놀이 조합이 이름으로 부를 수 있는 둘. 놀이가 있는 캐릭터에만 담겨 온다. */
        val PLAY_MOTIONS = setOf("쳐다보기", "갸웃", "앉기", "빙글", "하트", "밀기")

        /** 폰이 아는 동작 33개 — PC `cooldown_pack.MOTIONS` 와 같다(27개는 늘 담겨 온다). 모르는 이름은 안 읽는다. */
        val MOTIONS = setOf(
            "서기", "딴짓", "걷기", "인사", "뛰기", "점프",
            "놀람", "눌림", "짜증", "화남", "포기", "기절", "깡충", "깸",
            "허둥", "잠", "축하", "자리비움",
        ) + NEW_MOTIONS + PLAY_MOTIONS
        private const val FRONT = "정면"
        private val FACES = setOf("오른쪽", "왼쪽", FRONT)
        private val ids = AtomicInteger()
        val EVERYDAY = setOf("서기", "딴짓", "걷기", "잠", "허둥", "자리비움")
        /**
         * 이어지는 상호작용 — 입력(끌기·흔들기·날기)이 이어지는 동안 되풀이하고, 끝나면 붙잡지 않고 넘어간다.
         * 나머지 상호작용(헉헉·꽈당·간지럼·먹기 포함)은 한 번 다 틀고 평소로 돌아간다.
         */
        val CONTINUOUS = setOf("어질", "헤롱", "끌림", "날아감", "허우적")
        val INTERACT = setOf("놀람", "눌림", "짜증", "화남", "포기", "기절", "깡충", "깸", "인사", "점프", "뛰기") + NEW_MOTIONS
        /** 늘 같은 그림을 트는 동작 — PC `cooldown_pack.INTERACT` 와 같다(놀이가 원래 동작을 부를 때 본다). */
        val STEADY = setOf("놀람", "눌림", "짜증", "화남", "포기", "기절", "깡충", "깸") + NEW_MOTIONS + PLAY_MOTIONS
        /** 상호작용 그림이 덜 끝났어도 끼어드는 것. */
        private val STATES_URGENT = setOf("축하")
        private val ONCE = setOf("기절", "깸", "꽈당")
        /** 빈 동작은 차례대로 빌린다 — PC `cooldown_pack.FALLBACK` 과 같은 차례(옛 팩·빠진 칸 대비). */
        private val FALLBACK = mapOf(
            "어질" to listOf("끌림", "놀람"), "헤롱" to listOf("기절", "어질", "끌림"),
            "끌림" to listOf("놀람", "허둥"), "날아감" to listOf("끌림", "놀람"),
            "헉헉" to listOf("놀람", "눌림"), "꽈당" to listOf("놀람", "눌림"),
            "허우적" to listOf("허둥", "끌림", "놀람"), "간지럼" to listOf("인사"), "먹기" to listOf("서기"),
            "딴짓" to listOf("서기"), "걷기" to listOf("서기"), "인사" to listOf("놀람"),
            "뛰기" to listOf("걷기"), "점프" to listOf("축하", "놀람"), "놀람" to listOf("서기"),
            "눌림" to listOf("놀람"), "짜증" to listOf("놀람"), "화남" to listOf("짜증", "놀람"),
            "포기" to listOf("잠", "눌림"), "기절" to listOf("잠", "눌림"), "깡충" to listOf("점프", "놀람"),
            "깸" to listOf("놀람"), "허둥" to listOf("뛰기", "걷기"), "잠" to listOf("서기"),
            "축하" to listOf("점프", "인사"), "자리비움" to listOf("잠", "딴짓"),
            "앉기" to listOf("인사"), "빙글" to listOf("놀람"), "하트" to listOf("인사"), "밀기" to listOf("걷기"),
        )

        /** 표 하나에서 그 동작의 후보들. 비었으면 **그 표 안에서** 빌린다(PC 가 이미 빌려 보내지만 옛 팩·빠진 칸에 대비). */
        fun find(table: Map<String, List<Clip>>, motion: String): List<Clip> {
            for (m in listOf(motion) + (FALLBACK[motion] ?: emptyList()) + listOf("서기")) {
                table[m]?.takeIf { it.isNotEmpty() }?.let { return it }
            }
            return table.values.firstOrNull { it.isNotEmpty() } ?: emptyList()
        }

        /** 홈 위젯 한 장 — 그 동작의 첫 후보에서 장면 하나만 떠서 그린다(전체 그림을 안 펼친다). `room` 이 있으면 그 높이를 안 넘게 줄인다. */
        fun still(ch: Character, motion: String, c: Canvas, footX: Float, footY: Float, height: Float, at: Float = 0f,
                  outfit: String = "", stage: String = "", room: Float = Float.MAX_VALUE) {
            val cl = ch.clips(motion, outfit, stage).firstOrNull() ?: return
            val i = (cl.ms.size * at).toInt().coerceIn(0, cl.ms.size - 1)
            val part = try {
                @Suppress("DEPRECATION")
                BitmapRegionDecoder.newInstance(cl.file.path, false)?.let { d ->
                    try { d.decodeRegion(cl.cell(i), null) } finally { d.recycle() }
                }
            } catch (e: Exception) {
                null
            }
            val tall = minOf(height * cl.size, room)
            val dw = cl.w * (tall / cl.h)
            val dst = RectF(footX - dw / 2f, footY - tall, footX + dw / 2f, footY)
            val p = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
            if (part != null) {
                c.drawBitmap(part, null, dst, p)
                part.recycle()
            } else {   // 한 칸만 못 뜨면 통째로 펼쳐서 그 칸을 그린다
                val all = Sheets.get(cl.file) ?: return
                c.drawBitmap(all, cl.cell(i), dst, p)
                Sheets.drop(0)
            }
        }
    }

    /**
     * 펼친 장면 묶음 그림의 창고 — 한 벌이 수 MB 라 최근 것만 들고 있는다(`MAX_BYTES`).
     *
     * - 펼치기 **전에** 자리를 비운다. 그래서 펼치는 중에도 합이 `MAX_BYTES` 를 안 넘는다(그림 한 장이 그보다 클 때만 빼고).
     * - 미리 펼치기(`warm`)는 일꾼 스레드 하나가 한다. 펼치는 동안 자물쇠를 안 쥐므로 그리는 쪽이 안 멈춘다.
     * - 누가 쓰는지(`owner`, 캐릭터 하나에 번호 하나)를 같이 적는다. `drop` 은 다른 화면이 쓰는 그림을 안 버린다.
     */
    object Sheets {
        const val MAX_BYTES = 48L * 1024 * 1024
        private const val RETRY_MS = 3_000L

        private class Sheet(val bmp: Bitmap) {
            val owners = HashSet<Int>()
        }

        private val lock = Object()
        private val map = LinkedHashMap<String, Sheet>(16, 0.75f, true)
        private val busy = HashMap<String, Long>()             // 펼치는 중인 그림 → 잡아 둔 바이트
        private val opening = HashMap<String, HashSet<Int>>()  // 펼치는 중인 그림 → 쓰려는 쪽 (다 놓았으면 넣지 않는다)
        private val wanted = HashMap<String, HashSet<Int>>()   // 미리 펼치기를 기다리는 그림 → 부른 쪽
        private val failed = HashMap<String, Long>()           // 못 펼친 그림 → 그때 (잠시 뒤 다시 해 본다)
        private var held = 0L

        private val worker by lazy {
            ThreadPoolExecutor(1, 1, 10, TimeUnit.SECONDS, LinkedBlockingQueue()) { job ->
                Thread(job, "놀이 그림").apply { isDaemon = true; priority = Thread.NORM_PRIORITY - 1 }
            }.apply { allowCoreThreadTimeOut(true) }
        }

        /** 들고 있는 것과 펼치는 중인 것을 합친 바이트. */
        val bytes: Long get() = synchronized(lock) { held + busy.values.sum() }

        /** 바로 그릴 수 있나. 못 펼치는 그림도 참이다(기다려도 안 나온다). */
        fun ready(f: File): Boolean = synchronized(lock) { f.path in map || stuck(f.path) }

        private fun stuck(path: String): Boolean {
            val at = failed[path] ?: return false
            if (System.nanoTime() / 1_000_000 - at < RETRY_MS) return true
            failed.remove(path)
            return false
        }

        /** 그림 하나. 없으면 여기서 펼친다. 일꾼이 펼치는 중이면 끝날 때까지 기다린다. */
        fun get(f: File, owner: Int = 0): Bitmap? {
            synchronized(lock) {
                while (f.path in busy) lock.wait()
                map[f.path]?.let { it.owners.add(owner); return it.bmp }
                if (stuck(f.path)) return null
                busy[f.path] = 0L
                opening[f.path] = hashSetOf(owner)
            }
            return open(f)
        }

        /** 일꾼 스레드에서 미리 펼치기. */
        fun warm(f: File, owner: Int = 0) {
            synchronized(lock) {
                map[f.path]?.let { it.owners.add(owner); return }
                opening[f.path]?.let { it.add(owner); return }
                if (stuck(f.path)) return
                wanted[f.path]?.let { it.add(owner); return }
                wanted[f.path] = hashSetOf(owner)
            }
            worker.execute {
                synchronized(lock) {
                    val who = wanted.remove(f.path)            // 그 사이에 놓았으면(`drop`) 안 펼친다
                    if (who == null || f.path in busy) return@execute
                    val have = map[f.path]
                    if (have != null) {
                        have.owners.addAll(who)
                        return@execute
                    }
                    busy[f.path] = 0L
                    opening[f.path] = who
                }
                open(f)
            }
        }

        /** `busy` 에 이름을 올려 둔 그림을 펼쳐 넣는다. 그 사이에 다 놓았으면(`drop`) 창고에 안 넣는다. */
        private fun open(f: File): Bitmap? {
            var bmp: Bitmap? = null
            try {
                val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeFile(f.path, size)
                val need = maxOf(0, size.outWidth).toLong() * maxOf(0, size.outHeight) * 4
                synchronized(lock) {
                    makeRoom(need)
                    busy[f.path] = need
                }
                bmp = BitmapFactory.decodeFile(f.path, BitmapFactory.Options().apply {
                    inPreferredConfig = Bitmap.Config.ARGB_8888
                })
            } catch (e: Throwable) {   // 메모리가 모자라면 이번엔 건너뛴다
                bmp = null
            } finally {
                synchronized(lock) {
                    busy.remove(f.path)
                    val owners = opening.remove(f.path) ?: hashSetOf()
                    if (bmp == null) {
                        failed[f.path] = System.nanoTime() / 1_000_000
                    } else {
                        failed.remove(f.path)
                        if (owners.isNotEmpty()) {
                            map[f.path] = Sheet(bmp).also { it.owners.addAll(owners) }
                            held += bmp.byteCount
                        }
                    }
                    lock.notifyAll()
                }
            }
            return bmp
        }

        /** 오래 안 쓴 것부터 버려 `need` 바이트가 들어갈 자리를 만든다. recycle 은 안 한다 — 다른 쪽이 이 프레임에 그리고 있을 수 있다. */
        private fun makeRoom(need: Long) {
            val it = map.entries.iterator()
            while (held + busy.values.sum() + need > MAX_BYTES && it.hasNext()) {
                held -= it.next().value.bmp.byteCount
                it.remove()
            }
        }

        /** `owner` 가 쓰던 그림을 놓는다. `keep` 과 다른 쪽이 쓰는 것은 남긴다. */
        fun drop(owner: Int, keep: Collection<File> = emptyList()) = synchronized(lock) {
            val stay = keep.map { it.path }.toSet()
            wanted.entries.removeAll { (path, who) -> path !in stay && who.remove(owner) && who.isEmpty() }
            for ((path, who) in opening) if (path !in stay) who.remove(owner)
            val it = map.entries.iterator()
            while (it.hasNext()) {
                val (path, sheet) = it.next()
                if (path in stay || !sheet.owners.remove(owner) || sheet.owners.isNotEmpty()) continue
                held -= sheet.bmp.byteCount
                it.remove()
            }
        }

        /** 펼쳐 둔 그림 이름들 (시험용). */
        internal fun names(): List<String> = synchronized(lock) { map.keys.map { File(it).name } }
    }
}
