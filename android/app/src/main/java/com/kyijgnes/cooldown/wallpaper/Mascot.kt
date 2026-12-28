package com.kyijgnes.cooldown.wallpaper

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import com.kyijgnes.cooldown.sense.Haptic
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

/**
 * 배경화면에 사는 클로디 — 데스크탑 위젯(`pc/windows/skins/slim.py`)의 도트 친구를 폰으로 옮겼다.
 * 그림표는 생성기가 만든 `MascotSprite`(같은 원본)를 쓰고, **여기는 움직임만** 맡는다.
 *
 * 상태(튀는 속도·표정·콤보)를 들고 있으므로 **그리는 쪽마다 하나씩** 만든다
 * (배경화면 엔진 하나, 꾸미기 미리보기 하나). `WallpaperArt` 는 상태를 안 갖는다.
 *
 * 노는 법:
 *  - **콕 찌르기** — 펄쩍 뛰고 눈이 커진다. 뛰는 동안 몸이 늘었다 눌린다(스쿼시·스트레치).
 *  - **박자 맞히기(콤보)** — 통통 튀다 **바닥에 멎는 그 순간**에 다시 찌르면 콤보가 오른다.
 *    5단까지 있고 단마다 다른 재주가 나오며, 다 채우면 화면 전체에 축하 폭죽이 터진다.
 *  - **꾹 누르기** — 손가락에 눌려 납작해지고, 떼면 눌린 만큼 튕겨 오른다.
 *    ★ 홈 화면에서는 런처가 길게 누르기를 자기 메뉴로 채 가므로 꾸미기 미리보기에서 제대로 된다.
 *      홈에서 노는 길은 **콕 찌르기와 박자 콤보**다(둘 다 누르는 순간 반응하므로 채여도 된다).
 *  - **기절시키면 공룡알**이 굴러 나온다. 톡톡 두드려 깨면 공룡이 나와 **공룡 점프**(크롬 공룡
 *    게임) 판이 된다(`onHatch`). 홈 화면에서 앱을 안 열고 바로 한다. 판을 열 곳을 걸어 둔 쪽
 *    (배경화면·앱 첫 화면)만 알이 나오고, 꾸미기 미리보기는 지금처럼 기절했다 깨기만 한다.
 *  - **마구 두드리면 기절**한다(X_X + 별). 박자를 맞히면 덜 지친다.
 *  - **오래 안 건드리면 딴짓**을 한다 — 노트북 두드리기·낮잠·공 놀이·자리 비움.
 *
 * **손가락 놀이와 그 밖의 입력(2026-12-02, `docs/모바일 캐릭터 설계.md`)** — 클로디·캐릭터가 같이 받는 입력 문:
 *  `doubleTap()` 깡충 · `dragStart()`/`dragTo(x,y)`/`dragEnd(vx,vy)` 끌림·던지기(날아감 → 헉헉/꽈당) ·
 *  `shake(횟수)` 끌며 흔들기(어질 → 헤롱 → 기절 → 알) · `rub()` 간지럼 ·
 *  `greet()` 인사 · `feed()` 먹기 · `demo(놀이)` 칩 보여 주기. 진동은 `onHaptic`, 해 본 놀이는 `onPlay` 로 밖에 알린다.
 *  아무도 안 부르면 예전과 똑같이 움직인다.
 *
 * **놀이 무대(`play/PlayStage.kt`, 12-28)**: 놀이가 있는 캐릭터에만 무대가 붙는다. 여기는 문만 있고 판단은 전부 무대가 한다:
 *  눌림·꾹·집힘·놓임·흔들림을 `onPlay…` 로 먼저 묻고, 무대는 `playHold`·`playShow`·`playAt` 으로 그림과 자리를 정한다.
 *  무대가 없으면 이 줄들은 하나도 안 돈다(자리 난수 차례도 그대로).
 *
 * ★ **터치는 배경화면이 직접 받는다** — 런처가 흘려 준 좌표가 클로디 위면 반응.
 *   아이콘·위젯 위를 누르면 그쪽이 먹으므로 우리에게는 안 온다.
 *
 * ★★ **값은 전부 '칸' 단위다**(픽셀이 아니라). 폰은 도트도 화면도 커서 데스크탑과 같은
 *   픽셀 값을 쓰면 제자리 꿈틀거림밖에 안 된다 — 칸으로 세야 어느 화면에서나 **제 몸 높이의
 *   몇 배**로 똑같이 튄다. 데스크탑 값(px)을 옮길 때는 `MASCOT_U`(2px)로 나누고,
 *   프레임당 속도는 프레임 수 차이(22fps → 30fps)만큼 다시 잡았다.
 */
class Mascot {

    // ★ **프레임은 30fps 다**(`CooldownWallpaperService.FRAME_MS`). 16fps 로는 튀는 게
    //   느릿느릿 보였다 — 아래 '프레임 수'로 적은 값은 전부 30fps 기준이다.
    private var t = 0
    private var yoff = 0f      // 위아래 용수철 (칸). 양수가 아래.
    private var vy = 0f

    private var surprise = 0

    // 심심할 때 하는 잔동작 — 한 번에 하나씩, 사이사이 쉰다
    private var blink = 0
    private var look = 0
    private var headTilt = 0         // 고개 갸웃
    private var stretch = 0
    private var wave = 0
    private var lookDir = 1
    private var headTiltDir = 1
    private var waveDir = 1
    private var nextGesture = 50

    // 오래 심심할 때 하는 딴짓 — 제자리에서 하는 것(act)과 자리 비움(away)
    private var quiet = 0            // 마지막 반응 뒤 흐른 프레임 (딴짓 중에는 안 센다)
    private var act = ""             // "" / "type"(노트북) / "nap"(낮잠) / "ball"(공 놀이)
    private var actLeft = 0
    // ★★ **딴짓은 곧바로 지우지 않는다 — 접는 동안(`ACT_EXIT`)을 둔다.** 한 프레임에
    //   갈아 끼우면 몸이 옆으로 튀고 노트북·공이 허공에서 사라진다(데스크탑에서 겪은 것).
    private var exit = 0             // 접는 중인 남은 프레임
    private var exitAct = ""         // 접는 중인 것이 무엇이었나 (소품을 치워야 한다)
    private var ballAt = floatArrayOf(0f, 0f)   // 공이 마지막으로 있던 자리 (px)
    private var away = 0
    private var awayTotal = 0
    // 올라오는 데 걸리는 프레임. **실수다** — 부르면 '지금 내려가 있는 만큼'에서 잇느라
    // RUSH_BACK / 지금sink 로 잡힌다(정수로 자르면 그 자리에서 튄다).
    private var rise = SINK_FRAMES.toFloat()
    private var rushing = false      // 불려서 호다닥 올라오는 중인가
    private var runx = 0f            // 달려오는 중의 가로 어긋남 (칸, 0 이면 제자리)
    private var running = 0
    private val zzz = ArrayList<FloatArray>()   // 낮잠 z [x, y, 남은 수명] — 칸

    // 누르기 — **꾹 누르면 눌린다**
    private var touching = false     // 손가락이 얹혀 있는 중
    private var holdF = 0            // 얹힌 뒤 흐른 프레임 (HOLD_FRAMES 넘으면 눌리기 시작)
    private var pressed = false
    private var press = 0f           // 눌린 정도 0~1
    private var launch = 0           // 이 동안은 높이 가둠을 푼다 (꾹 누르기의 특전)

    // **공룡알 — 폰에서 공룡 점프로 들어가는 문**(2026-09-26 쓰는 사람 지시). 홈 화면에서는 런처가
    // 길게 누르기를 채 가서 PC 처럼 '아주 오래 꾹' 을 못 한다. 대신 **마구 두드려 기절시키면 깨어날
    // 때 알이 굴러 나오고**, 알을 톡톡 두드려 깨면 공룡이 나와 판이 된다. 그림은 `DinoSpec.EGG`.
    private var egg = 0              // 알이 남아 있는 프레임 (0 이면 없다)
    private var eggAge = 0           // 알이 나온 뒤 흐른 프레임 (굴러 나오기·흔들기)
    private var eggHits = 0          // 두드린 횟수 — 금(`EGG_CRACKS`)을 다 채우고 한 번 더면 깨진다
    private var eggSide = 1          // 알이 놓인 쪽 (-1 왼쪽 / 1 오른쪽)
    private var eggShake = 0         // 두드려서 흔들리는 남은 프레임
    private var hatch = 0            // 깨지는 중 남은 프레임 (끝나면 판을 연다)
    /** 판 속으로 들어가 있다 (공룡 점프 중) — 그리는 쪽은 클로디 대신 판을 그린다. */
    var dino = false
        private set
    /** 알이 깨졌을 때 부를 것 — 배경화면·앱 첫 화면이 판 여는 것을 걸어 둔다. 없으면 알이 안 나온다. */
    var onHatch: (() -> Unit)? = null
    /** 알이 있다 (굴러 나오는 중·깨지는 중 포함). */
    val hasEgg: Boolean get() = egg > 0 || hatch > 0

    private var clicks = 0f          // 콕 누적 — 식으면서 준다
    private var faint = 0

    // 박자 맞히기(콤보)
    private var combo = 0            // 지금 단 (0~COMBO_MAX)
    private var beats = 0            // 이 판에서 박자를 맞힌 횟수
    private var beatAt = -999        // 마지막으로 박자를 맞힌 프레임
    private var trick = 0            // 재주 남은 프레임
    private var trickLen = 1
    private var flipN = 0            // 세로 회전(앞구르기) 바퀴
    private var spinN = 0            // 가로 회전(팽이돌기) 바퀴
    // 완주 축하 — **폭죽을 쏘는 동안(`finale`)이 아니라 반짝이가 다 사그라들 때까지(`party`)**
    // 가 한 장면이다. `finale` 로만 재면 화면엔 폭죽이 한창인데 클로디만 먼저 평소로 돌아가
    // 누르는 것에 반응한다(데스크탑에서 실제로 그랬다).
    private var finale = 0           // 폭죽을 **쏘는** 남은 프레임
    private var party = false        // 축하가 흐르는 중 (폭죽 + 사그라드는 꼬리까지)
    private val shells = ArrayList<Shell>()   // 쏘아 올린 폭죽
    private var shot = 0             // 쏘고 나서 팔을 든 채 늘어나 있는 프레임
    private var hopIn = 0            // 다음 폴짝(=쏘는 박자)까지 남은 프레임
    private var popSide = -1         // 파티 폭죽을 든 손 (겨누는 쪽)
    private var popMouth = floatArrayOf(0f, 0f)   // 그 크래커 입 자리(칸) — 알은 여기서 나간다
    private var popDrop = 0          // 다 쏘고 크래커를 아래로 치우는 프레임

    /** 뿜은 반짝이. 자리는 **몸 한가운데 기준 칸**이다. */
    private val sparks = ArrayList<Spark>()
    private var sparkCool = 0

    // 화면 크기(몸 한가운데 기준 칸) — 자리 비움에서 얼마나 내려갈지, 폭죽을 어디까지
    // 뿌릴지가 여기서 나온다. `step` 이 그릴 자리를 받아 다시 잰다.
    private var edgeL = -20f
    private var edgeR = 20f
    private var edgeT = -20f
    private var edgeB = 20f

    // 마지막으로 그린 자리(px) — 크래커 입처럼 **px 로 셈한 것을 다시 칸으로** 옮길 때 쓴다
    private var lastCx = 0f
    private var lastCy = 0f
    private var lastU = 1f

    /** 알에서 깬 공룡이 서 있는 자리(몸 한가운데 기준 칸) — 판이 열리기 전까지 거기 서 있다. */
    private var dinoAt: FloatArray? = null

    // -------------------------------------------------- 캐릭터팩 캐릭터 (2026-11-22, `Buddy`·`BuddyPack`)
    /**
     * 고른 캐릭터. null 이면 클로디. 있으면 노는 규칙은 그대로 두고 **그림만** 그 캐릭터로 바꾼다
     * (`buddyMotion` 이 지금 하는 일을 동작 이름으로 넘긴다). 공룡알·공룡 점프 길도 그대로다.
     */
    var buddy: Buddy? = null
    /** 사용량 기분(`BuddyPack.moodOf`): `여유` · `보통` · `허둥`(5시간 80%, 없으면 주간) · `잠`(한도) · `풀림:<시각>`(막 풀림). 캐릭터만 본다. */
    var mood: String = ""
    /** 기분을 마지막으로 잰 때 (`BuddyPack.sync` 가 몇 초에 한 번만 잰다). */
    var moodAt = 0L
    private var pokeSeq = 0          // 누를 때마다 오른다 (같은 상호작용 그림을 처음부터)
    private var stage = 0            // 이번 누르기 놀이의 단계 (놀람 0 · 짜증 1 · 화남 2 · 포기 3), 오르기만 한다
    private var wokeNap = false      // 자는 중에 눌렀다 (깸)
    private var walkX = 0f           // 캐릭터가 거니는 가로 어긋남 (칸)
    private var walkTo = 0f
    private var faceDir = 1          // 보는 쪽 (-1 왼쪽 / 1 오른쪽)
    private var celebrated = ""      // 축하한 풀림 (한 번만)
    private var stillAt = -1f        // 홈 위젯 한 장: 그 동작 장면의 이 몫에서 멈춘 그림 (-1 = 움직임)

    // -------------------------------------------------- 손가락 놀이 · 인사 · 먹기 (2026-12-02, `docs/모바일 캐릭터 설계.md` 3절)
    // 클로디·캐릭터 공통. 입력을 아무도 안 넣으면 전부 0 이라 예전과 똑같이 움직인다 (자리 난수도 안 쓴다).
    /** 진동 요청 — 내는 것은 그리는 쪽(`sense.Haptic`). 없으면 안 낸다. 잠금화면·위젯은 걸지 않는다. */
    var onHaptic: ((Haptic.Kind) -> Unit)? = null
    /** 놀이를 했다 — 놀이 칸 칩 이름(`PLAYS`)으로 알린다. 캐릭터 화면이 `BuddyPack.markPlayed` 로 남긴다. */
    var onPlay: ((String) -> Unit)? = null
    private var posX = 0f               // 제자리에서 밀려난 가로 (칸) — 끌기·던지기
    private var posY = 0f               // 발이 바닥에서 뜬 높이 (칸, 음수가 위) — 끌기·던지기
    private var velX = 0f               // 칸/프레임
    private var velY = 0f
    private var dragging = false        // 손가락에 매달려 끌리는 중
    private var flying = false          // 놓여서 날거나 떨어지는 중
    private var thrown = false          // 던진 것 (느리게 놓은 것은 아니다)
    private var flyHard = false         // 이번 날기에서 세게 부딪힌 적이 있다 (닿으면 꽈당)
    private var thud = 0                // 꽈당 남은 프레임
    private var pant = 0                // 헉헉 남은 프레임
    private var tickle = 0              // 간지럼 남은 프레임
    private var eat = 0                 // 먹기 남은 프레임
    private var woke = 0                // 자다가 쓸려 깬 남은 프레임
    private var dizzy = 0f              // 끌며 흔든 것이 쌓인 양 (`FAINT_DIZZY` 면 기절)
    private var dizzyStage = 0          // 0 없음 · 1 어질 · 2 헤롱
    private var heavyCool = 0           // 묵직한 진동은 1초에 한 번까지
    private var demoDrag = 0            // 놀이 칸 보여 주기: 이 프레임 동안 들려 있다
    private var demoing = false         // 보여 주기 중에는 놀이 기록을 안 남긴다
    private var eggX0 = 0f              // 알이 놓인 몸 자리 (칸, 낳을 때 잰다)
    private var eggFar = 0f             // 그 몸 자리에서 알까지 (칸)
    private var tuck = 0f               // 벽 옆에서 넓은 그림이 안 잘리게 안으로 당긴 만큼 (칸)

    // -------------------------------------------------- 놀이 무대의 문 (2026-12-28, `docs/모바일 놀기 설계.md` 8.3)
    /** 캐릭터를 눌렀다. 장면이 받았으면 참(원래 톡 반응이 안 나온다). */
    var onPlayTap: (() -> Boolean)? = null
    /** 누른 채 1.2초 지났다. */
    var onPlayHold: (() -> Unit)? = null
    /** 끌기 시작했다. */
    var onPlayGrab: (() -> Unit)? = null
    /** 끌던 것을 놓았다: 발 자리(칸, 몸 한가운데 기준)와 빠르기(칸/초, 던진 것이 아니면 0). 놀이가 받았으면 참. */
    var onPlayPut: ((Float, Float, Float, Float) -> Boolean)? = null
    /** 끌며 흔들어 한 단계 올랐다 (어질 · 헤롱). */
    var onPlayShake: (() -> Unit)? = null
    private var playing = false         // 무대가 그림과 자리를 쥐고 있다
    private var playGone = false        // 물건 속에 숨어 안 보인다
    private var playTook = false        // 지금 누르고 있는 것은 놀이가 받았다
    private var playHeld = 0            // 누른 채 흐른 프레임

    /** 반짝이 한 알. 색은 **번호로만** 들고 있다 — 팔레트는 그리는 쪽에만 있다. */
    private class Spark(
        var x: Float, var y: Float, var vx: Float, var vy: Float,
        var life: Float, val born: Float, val ink: Int,
    )

    /** 쏘아 올린 폭죽 한 알 — 자리에 닿으면 거기서 터진다. 자리는 칸. */
    private class Shell(
        var x: Float, var y: Float, val vx: Float, val vy: Float,
        var left: Int, val ink: Int,
    )

    /**
     * 한 프레임. 배경화면·미리보기가 그리기 직전에 부른다.
     * 그릴 자리를 같이 받는다 — 자리 비움·폭죽이 **화면 크기**를 알아야 하기 때문.
     */
    fun step(cx: Float, cy: Float, u: Float, w: Float, h: Float) {
        if (u > 0f) {
            edgeL = -cx / u
            edgeR = (w - cx) / u
            edgeT = -cy / u
            edgeB = (h - cy) / u
        }
        t++
        stepPhysics()
        if (faint == 0 && !dino && !playing) idleStep()
        stepEgg()
        if (buddy != null) stepBuddy()
        if (u > 0f) { stepCx = cx; stepCy = cy; stepU = u }
        stepPhone()
        stepTuck()
    }

    private var stepCx = 0f
    private var stepCy = 0f
    private var stepU = 0f

    /** 캐릭터일 때만 도는 것: 거닐기 · 누르기 놀이 끝 · 한도가 풀리면 축하 한 번. */
    private fun stepBuddy() {
        val d = walkTo - walkX
        if (abs(d) > WALK_SPEED) {
            walkX += if (d > 0) WALK_SPEED else -WALK_SPEED
            faceDir = if (d > 0) 1 else -1
        } else {
            walkX = walkTo
        }
        if (running > 0 || rushing) faceDir = 1      // 왼쪽에서 달려온다
        if (!touching && !pressed && surprise == 0 && trick == 0 && abs(vy) + abs(yoff) < 0.3f && faint == 0) {
            stage = 0                                // 누르기 놀이가 끝났다
            wokeNap = false
        }
        val m = mood
        if (m.startsWith("풀림") && m != celebrated && faint == 0 && !dino && !party) {
            celebrated = m
            finale = FINALE_FRAMES
            party = true
            popDrop = 0
            aim()
            hopIn = 1
        }
    }

    /** 지금 하는 일 → 캐릭터 동작 이름 (`Buddy.MOTIONS`). 앞에 있는 것이 먼저다. */
    fun buddyMotion(): String {
        val speed = abs(vy) + abs(yoff)
        return when {
            faint > 0 -> "기절"
            away > 0 -> if (sinkAmount() <= 0f && wave > 0) "인사" else if (rushing) "뛰기" else "자리비움"
            running > 0 -> "뛰기"
            (dragging || flying) && dizzyStage > 0 -> if (dizzyStage == 2) "헤롱" else "어질"
            dragging || demoDrag > 0 -> "끌림"
            flying -> if (thrown) "날아감" else "점프"
            thud > 0 -> "꽈당"
            pressed -> "눌림"
            party -> "축하"
            wokeNap || woke > 0 -> "깸"
            dizzyStage > 0 -> if (dizzyStage == 2) "헤롱" else "어질"
            pant > 0 -> "헉헉"
            tickle > 0 -> "간지럼"
            eat > 0 -> "먹기"
            surprise > 0 || trick > 0 || speed > 0.6f && stage >= 0 && touchedLately() ->
                if (trick > 0 || combo > 0) "깡충" else TAP_STAGES[stage]
            exit > 0 -> "서기"
            act.isNotEmpty() -> "딴짓"
            abs(posX) > 0.01f && !playing -> "걷기"                 // 밀려난 자리에서 제자리로 걸어 돌아온다
            mood == "잠" -> "잠"
            abs(walkTo - walkX) > WALK_SPEED -> "걷기"
            wave > 0 -> "인사"
            mood == "허둥" -> "허둥"
            speed > 0.6f -> "점프"                      // 혼자 살짝 폴짝
            else -> "서기"
        }
    }

    private fun touchedLately() = quiet < TOUCH_LATE

    /** 클로디·캐릭터 공통의 지금 동작 이름 (`buddyMotion` 과 같다. 클로디도 같은 이름으로 시험한다). */
    fun motion(): String = buddyMotion()

    // -------------------------------------------------- 놀이 무대가 부르는 것
    /** 놀이가 끼면 안 되는 때: 공룡과 알 · 기절 · 축하 · 자리 비움. 무대는 이때 물건을 거둔다. */
    fun playOff(): Boolean = dino || faint > 0 || party || away > 0 || hasEgg

    /** 지금 놀이를 받을 수 있나. */
    fun playFree(): Boolean = !playOff() && !dragging && !flying && demoDrag == 0 && running == 0 && !rushing

    /** 원래 반응(톡·쓸기·꾹·먹기…)이 아직 보이는 중인가. 그림이 끝까지 돌 때까지다(1모션). */
    fun playBusy(): Boolean {
        val b = buddy ?: return false
        return surprise > 0 || trick > 0 || pressed || tickle > 0 || eat > 0 || woke > 0 || wokeNap || pant > 0 || thud > 0 ||
            dizzyStage > 0 || abs(vy) + abs(yoff) > 0.6f && touchedLately() || b.playing == null && b.showing in Buddy.STEADY
    }

    /** 무대가 캐릭터를 쥔다: 거닐기·딴짓·인사를 쉬고 그림과 자리를 무대가 정한다. 놓으면 제자리로 걸어 돌아온다. */
    fun playHold(on: Boolean) {
        if (on == playing) return
        playing = on
        quiet = 0
        if (on) {
            endAct()
            walkTo = walkX
            posX += tuck; tuck = 0f            // 보이던 자리에서 이어받는다
            blink = 0; look = 0; headTilt = 0; stretch = 0; wave = 0
        } else {
            playGone = false
            buddy?.endPlay()
        }
    }

    /**
     * 장면 하나를 처음부터 튼다. `dir` 은 보는 쪽(0 이면 그대로). 아직 안 펼쳐졌으면 거짓이고 지금 그림이 그대로 돈다.
     * `clip` 이 null 이면 장면을 접고 원래 그림으로 돌린다.
     */
    fun playShow(clip: Buddy.Clip?, pace: Float = 1f, dir: Int = 0): Boolean {
        val b = buddy ?: return false
        if (dir != 0) faceDir = dir
        if (clip == null) {
            b.endPlay()
            return true
        }
        if (!b.play(clip, t, pace)) return false
        surprise = 0; trick = 0; tickle = 0; eat = 0; woke = 0; pant = 0; thud = 0      // 남은 원래 반응은 여기서 끝
        dizzy = 0f; dizzyStage = 0
        wokeNap = false; pressed = false
        press = 0f; vy = 0f; yoff = 0f
        return true
    }

    /** 발을 (x, y) 에 둔다 (칸, 몸 한가운데 기준. 바닥은 `MascotSprite.ROWS / 2`). `dir` 은 보는 쪽(0 이면 그대로). */
    fun playAt(x: Float, y: Float, dir: Int = 0) {
        posX = x - walkX - runx
        posY = min(0f, y - MascotSprite.ROWS / 2f)
        if (dir != 0) faceDir = dir
    }

    /** 물건 속에 숨었다: 캐릭터를 안 그린다. */
    fun playHide(on: Boolean) { playGone = on }

    /** 이 차림을 입힌다: 원래 동작도 그 차림의 표에서 찾는다. */
    fun wear(outfit: String, stage: String = "") = buddy?.wear(outfit, stage)

    /** 보는 쪽 (-1 왼쪽 / 1 오른쪽). */
    val facing: Int get() = faceDir

    /** 무대가 놓아주면 설 자리 (칸). */
    val playHome: Float get() = walkX

    /** 거닐 차례가 온 횟수 (기분이 「여유」면 거니는 대신 손을 흔들지만 그것도 센다). 무대가 이때 가끔 옷장을 꺼낸다. */
    var strolls = 0
        private set

    /** 마지막으로 걸은 자리: 몸 한가운데 `x`·`y` 와 칸 크기 (px). 아직 안 걸었으면 칸이 0. */
    fun playSpot(): FloatArray = floatArrayOf(stepCx, stepCy, stepU)

    /** 용수철 한 걸음. 눌림으로 생긴 속도를 제자리(0)로 부드럽게 당긴다. */
    private fun stepPhysics() {
        stepFloaters()
        if (exit > 0) exit--                   // 하던 딴짓을 접는 중 (기절해도 흘러야 끝난다)
        if (faint > 0) {                       // 기절 — 늘어졌다가 깨어난다
            faint--
            vy *= 0.8f; yoff *= 0.85f
            // 뻗고 1초 뒤 알이 굴러 나온다 (판을 열 곳이 있을 때만). 깨어날 때까지 안 기다린다.
            if (faint == FAINT_FRAMES - EGG_AFTER_FAINT && onHatch != null) layEgg()
            if (faint == 0) {                  // 깨어남 — 펑 하고 털어낸다
                yoff = 0f; vy = 0f
                burst(SPARK_WAKE, 1.2f)
            }
            return
        }

        if (touching && onPlayHold != null && ++playHeld == PLAY_HOLD) onPlayHold?.invoke()

        // 얹은 채로 HOLD_FRAMES 를 넘기면 '꾹 누름' — 그전까지는 그냥 콕 찌른 것이다
        if (touching && !pressed && !playTook) {
            holdF++
            if (holdF >= HOLD_FRAMES) pressed = true
        }
        if (pressed) {                         // 눌리는 중 — 제자리에서 점점 납작해진다
            press = min(1f, press + 1f / PRESS_FRAMES)
            vy *= 0.6f
            yoff *= 0.8f
        }

        vy += -SPRING_K * yoff
        vy *= 1f - SPRING_DAMP
        // 너무 높이 안 뜨게 — 단 크게 튕겨 오른 직후(`launch`)에는 일부러 풀어 준다.
        // ★ 끝에 닿으면 **속도까지 죽인다.** 위치만 가두면 연타할 때 속도가 계속 쌓여
        //   천장에 붙은 채 한참 못 내려온다 — 그게 '연타하면 마비된 것 같다' 의 정체였다.
        val lift = if (launch > 0) { launch--; LAUNCH_LIFT } else LIFT
        var next = yoff + vy
        if (next < -lift) { next = -lift; vy = 0f } else if (next > lift * 0.55f) {
            next = lift * 0.55f; vy = 0f
        }
        yoff = next

        if (surprise > 0) surprise--
        if (clicks > 0f) clicks = max(0f, clicks - CLICK_DECAY)
        if (combo > 0 && t - beatAt > BEAT_WINDOW) { combo = 0; beats = 0 }   // 박자가 끊겼다
        if (party) {                           // 완주 축하 — 크래커를 뻥, 다 사그라들 때까지
            if (finale > 0) finale--
            else if (sparks.isEmpty() && shells.isEmpty()) party = false   // 이제 축하 끝
            if (shot > 0) shot--
            if (hopIn <= 0) {                  // 한 박자 — 웅크렸다 폴짝 뛰며 뻥
                hopIn = FINALE_HOP
                boost(JUMP * FINALE_POP)
                if (finale > 0) {
                    shot = SHOT_FRAMES
                    repeat(rndInt(SHELL_SHOTS_MIN, SHELL_SHOTS_MAX + 1)) { shoot() }
                    aim()                      // 다음 박자에 겨눌 쪽 (미리 그쪽으로 들고 있게)
                }
            }
            hopIn--
            if (finale <= 0 && popDrop < POP_DROP) popDrop++   // 크래커를 아래로 치운다
            stepShells()
        }
        if (trick > 0) {                       // 재주 — 부리는 동안 반짝이 꼬리를 흘린다
            trick--
            if (trick % TRICK_TRAIL == 0) {
                sparks.add(spark(rnd(-2f, 2f), yoff + rnd(-2f, 2f),
                    rnd(-0.09f, 0.09f), rnd(-0.13f, 0.02f), SPARK_LIFE * 0.7f, INK_BODY))
            }
        }
    }

    /** 떠다니는 것들(반짝이·낮잠 z·달려오기) 한 걸음. **기절 중에도 흘러야 하므로** 여기서 돈다. */
    private fun stepFloaters() {
        if (sparkCool > 0) sparkCool--
        var i = 0
        while (i < sparks.size) {
            val s = sparks[i]
            s.x += s.vx; s.y += s.vy; s.vy += SPARK_GRAV; s.life -= 1f
            if (s.life <= 0f) sparks.removeAt(i) else i++
        }
        var k = 0
        while (k < zzz.size) {                 // z 는 비스듬히 떠오른다
            val z = zzz[k]
            z[0] += 0.048f; z[1] -= 0.104f; z[2] -= 1f
            if (z[2] <= 0f) zzz.removeAt(k) else k++
        }
        if (running > 0) {                     // 달려오는 중 — 왼쪽에서 제자리로
            running--
            runx = -RUN_DIST * (running.toFloat() / RUN_FRAMES).pow(1.6f)
        }
    }

    // -------------------------------------------------- 심심할 때 하는 잔동작
    /**
     * 쉬는 동안 이따금 잔동작을 시킨다 — 깜빡·손 흔들기·눈 굴리기·고개 갸웃·기지개·
     * 반짝이·폴짝. 한 번에 하나씩만, 반응(눌림)으로 출렁일 땐 쉰다.
     * 한참(`DEEP_IDLE`) 아무도 안 건드리면 **딴짓에 열중하거나 자리를 비운다.**
     */
    private fun idleStep() {
        if (away > 0) {                        // 자리 비움 — 인사만 하고 내려가 있는다
            away--
            if (wave > 0) wave--
            if (away == 0 && rushing) {        // 불려서 올라왔다 — 허둥지둥 달려온다
                rushing = false
                rise = SINK_FRAMES.toFloat()
                runx = -RUN_DIST
                running = RUN_FRAMES
                surprise = SURPRISE_FRAMES * 5
            }
            return
        }
        if (act.isNotEmpty()) {                // 뭔가에 열중하는 중 — 잔동작을 겹치지 않는다
            actLeft--
            if (act == "nap" && actLeft % NAP_EVERY == 0) {
                zzz.add(floatArrayOf(1.5f, -4.5f, NAP_LIFE))
            }
            if (actLeft <= 0) {
                endAct()    // 혼자 끝날 때도 접는 동안을 거친다 (누른 것과 같은 결)
                quiet = 0   // 하나가 끝나자마자 다음 것이 이어지지 않게 되감는다
            }
            return
        }
        quiet++
        if (blink > 0) blink--
        if (look > 0) look--
        if (headTilt > 0) headTilt--
        if (stretch > 0) stretch--
        if (wave > 0) wave--
        val busy = blink > 0 || look > 0 || headTilt > 0 || stretch > 0 || wave > 0 ||
            exit > 0 || party || phoneBusy()
        val moving = abs(vy) + abs(yoff) > 0.5f
        if (quiet > DEEP_IDLE && !busy && !moving && !touching) {
            beginAbsorbed()
            return
        }
        nextGesture--
        if (nextGesture <= 0 && !busy && !moving) {
            beginGesture()
            nextGesture = rndInt(40, 135)      // 다음 잔동작까지 1.3~4.5초
        }
    }

    /** 잔동작 하나 고르기. 깜빡·손 흔들기는 자주. */
    private fun beginGesture() {
        var pick = rndInt(0, 9)
        if (buddy != null && (pick == 4 || pick == 5) && mood != "잠") strolls++
        // 사용량 기분(캐릭터만): 여유면 거닐 차례에 손을 흔들고, 보통이면 기지개·반짝이 차례에도 거닌다
        if (buddy != null && mood == "여유" && (pick == 4 || pick == 5)) pick = 2
        else if (buddy != null && mood == "보통" && (pick == 6 || pick == 7)) pick = 4
        if (buddy != null && (pick == 4 || pick == 5) && mood != "잠") {   // 캐릭터는 눈 굴리기·갸웃 대신 몇 걸음 거닌다
            val side = if (walkX > 0f) -1f else if (walkX < 0f) 1f else if (rnd() < 0.5f) -1f else 1f
            // 화면(그리는 칸) 밖으로 안 나가게 — 첫 화면 칸은 좁아서 거의 제자리다
            val lo = max(-WALK_RANGE, edgeL + BUDDY_H / 2f)
            val hi = min(WALK_RANGE, edgeR - BUDDY_H / 2f)
            walkTo = if (lo < hi) (walkX + side * rnd(2f, WALK_RANGE)).coerceIn(lo, hi) else 0f
            return
        }
        when (pick) {
            0, 1 -> blink = 4
            2, 3 -> { wave = 32; waveDir = if (rnd() < 0.5f) -1 else 1 }
            4 -> { look = 35; lookDir = if (rnd() < 0.5f) -1 else 1 }
            5 -> { headTilt = 46; headTiltDir = if (rnd() < 0.5f) -1 else 1 }
            6 -> stretch = 30
            7 -> burst(4, 0.8f)                // 혼자 반짝반짝
            else -> { vy -= JUMP * 0.5f; burst(3, 0.6f) }   // 혼자 살짝 폴짝
        }
    }

    /**
     * 오래 심심해서 하는 일 하나를 고른다 — 노트북·낮잠·공 놀이, 또는 자리 비움.
     * 시작할 때 `quiet` 를 되감고, 딴짓 중에는 그 값을 안 세므로 다음 것까지 또 뜸을 들인다.
     */
    private fun beginAbsorbed() {
        quiet = 0
        val pick = rndInt(0, 13)               // 노트북 4 · 낮잠 3 · 공 3 · 자리 비움 3
        when {
            pick < 4 -> startAct("type")
            pick < 7 -> startAct("nap")
            pick < 10 -> startAct("ball")
            else -> {                          // 손 한 번 흔들고 아래로 쏙 내려갔다 돌아온다
                rise = SINK_FRAMES.toFloat()
                rushing = false
                awayTotal = AWAY_LEAD + rndInt(AWAY_MIN, AWAY_MAX)
                away = awayTotal
                wave = AWAY_LEAD
            }
        }
    }

    private fun startAct(name: String) {
        act = name
        actLeft = rndInt(ACT_MIN, ACT_MAX)
    }

    /**
     * 딴짓을 **접는 동안**을 둔다 — 곧바로 지우면 자세도 소품도 한 프레임에 갈려 튄다
     * (노트북 두드리다 누르면 몸이 옆으로 뛰고 노트북이 사라졌다).
     * `exit` 가 도는 동안 `draw` 가 몸을 제자리로 되돌리며 소품을 치운다.
     */
    private fun endAct() {
        if (act.isEmpty()) return
        exitAct = act
        exit = ACT_EXIT
        act = ""
    }

    /** 자리 비움에서 얼마나 내려가 있나 (0=제자리, 1=화면 아래로 완전히). */
    private fun sinkAmount(): Float {
        if (away <= 0) return 0f
        val gone = awayTotal - away - AWAY_LEAD    // 인사가 끝난 뒤 흐른 프레임
        if (gone < 0) return 0f                    // 아직 손 흔드는 중
        if (away < rise) return away.toFloat() / rise          // 올라오는 중
        if (gone < SINK_FRAMES) return gone.toFloat() / SINK_FRAMES   // 내려가는 중
        return 1f
    }

    // -------------------------------------------------- 손가락
    /**
     * 누르기 시작 — **누르는 순간 반응한다**(떼기를 기다리지 않는다).
     * 박자를 맞혔으면 콤보가 오르고, 아무 때나 친 것은 발밑에 먼지만 인다.
     * ★ 홈 화면에서는 런처가 떼기(UP)를 채 갈 수 있어, 반응을 여기서 내야 놀 수 있다.
     */
    fun press() {
        playHeld = 0
        playTook = playFree() && onPlayTap?.invoke() == true
        quiet = 0
        if (playTook) {                                    // 장면이 받았다: 원래 반응은 안 나온다
            touching = true
            holdF = 0
            played("톡")
            haptic(Haptic.Kind.TICK)
            return
        }
        pokeSeq++
        if (act == "nap" && buddy != null) wokeNap = true   // 자다가 눌렸다 (캐릭터는 깸)
        walkTo = walkX                                     // 거닐던 캐릭터는 그 자리에 선다
        endAct()          // 하던 딴짓은 곧바로 지우지 않고 접는다 (한 프레임에 안 갈리게)
        touching = true
        holdF = 0
        if (dino) {       // 판 속에 있는 채로 눌렸다 — 돌아온다 (보통은 판을 닫을 때 먼저 부른다)
            unmorph()
            return
        }
        if (away > 0) {
            // 자리를 비웠는데 불렀다 — **호다닥 올라와서 허둥지둥**한다.
            // ★★ **달려오는 연출은 완전히 숨었을 때만 시작한다.** 보이는 채로 왼쪽에 옮겨
            //   놓으면 그 순간 옆으로 순간이동한다 — '올라오다 갑자기 왼쪽에서 튀어나오는'
            //   것이 그것이었다. 안 보이는 동안 미리 옮겨 두면 한 동작으로 이어진다.
            val now = sinkAmount()
            if (!rushing) {
                rushing = now >= 1f
                if (rushing) runx = -RUN_DIST
            }
            // ★ 올라오기는 **지금 내려가 있는 만큼**에서 잇는다 — `away` 만 갈아 끼우면
            //   내려가는 도중에 부른 경우 아래로 뚝 떨어졌다가 올라온다.
            away = RUSH_BACK
            rise = RUSH_BACK / max(now, 0.001f)
            wave = 0
            if (rushing) surprise = SURPRISE_FRAMES * 5
            return
        }
        // 기절했거나 **완주 축하가 흐르는 동안은 안 받는다** — 끼어들면 축하가 도로
        // 반응 놀이가 된다. `finale`(쏘는 동안)이 아니라 `party`(폭죽이 다 질 때까지)다.
        if (faint > 0 || party) return
        played("톡")
        haptic(Haptic.Kind.TICK)
        if (dragging || flying) return      // 끌리거나 나는 중에 또 누른 것 — 톡 반응만

        // **박자 맞히기** — 통통 튀다 **바닥에 멎는 그 순간**에만 맞은 것으로 친다.
        // 한 주기(약 18프레임)에 4프레임(≈0.13초)뿐이다 — 아무 때나 쳐도 되면 맛이 없다.
        val onBeat = yoff >= BEAT_AT && abs(vy) <= BEAT_V
        beats = if (onBeat && t - beatAt <= BEAT_WINDOW) beats + 1 else if (onBeat) 1 else 0
        beatAt = t
        combo = tier(beats)
        boost(JUMP + combo * COMBO_JUMP)
        surprise = SURPRISE_FRAMES
        // ★ **박자를 맞히면 덜 지친다.** 그래야 '너무 빠르게 마구 누르면 콤보가 아니라
        //   기절에 먼저 닿는다' 가 된다 (박자대로면 식는 속도를 못 이겨 안 뻗는다).
        clicks += if (combo > 0) 1.0f else 2.4f
        // 캐릭터: 자꾸 누르면 단계가 오른다 (놀람 → 짜증 → 화남 → 포기 → 기절). 한 놀이 안에서는 내려가지 않는다
        stage = max(stage, STAGE_AT.count { clicks >= it })
        if (combo > 0) {
            sparkCool = 0
            if (TIER_UP.contains(beats)) {     // 이 한 방으로 단이 올랐다 — 재주가 나온다
                haptic(Haptic.Kind.CLICK)
                burst(SPARK_POKE + combo * 3, 1f + combo * 0.25f)
                beginTrick(combo)
                if (combo >= COMBO_MAX) {      // 완주 — 크래커를 들고 축하 폭죽
                    finale = FINALE_FRAMES
                    party = true
                    popDrop = 0
                    aim()
                    // ★ 첫 발은 **한 프레임 뒤**다 — 크래커를 한 번 그려 봐야 입이
                    //   어디인지 알고(`popMouth`), 거기서 알이 나간다.
                    hopIn = 1
                    beats = 0
                    combo = 0
                }
            } else {                           // 아직 올라가는 중 — 소박하게
                burst(2 + combo, 0.6f + combo * 0.08f)
            }
        } else {                               // 아무 때나 친 것 — 발밑에 먼지만
            burst(SPARK_DUST, 1f, foot = true)
        }
        if (clicks >= FAINT_AT) knockOut()     // 과부하 — 뻗는다
    }

    /** 뻗는다 — 마구 두드리거나 끌며 오래 흔들었다. 1초 뒤 알이 굴러 나온다(판을 열 곳이 있을 때). */
    private fun knockOut() {
        faint = FAINT_FRAMES
        clicks = 0f
        dizzy = 0f; dizzyStage = 0
        surprise = 0
        pressed = false
        press = 0f
        haptic(Haptic.Kind.DOUBLE)
    }

    /**
     * 떼기 — **눌린 만큼 튕겨 오른다.** 꾹 눌렀던 거면 **팡** 터진다.
     *
     * ★★ 여기에 '기 모아 뛰기'·'기 모아 쏘기'·'쓰다듬기(하트)' 를 차례로 붙여 봤다가
     * 데스크탑에서 **전부 뺐다.** 소품이나 기호를 얹으면 게임 같거나 유치했다 —
     * **누르니까 눌린다**, 그 이상 필요 없다. 새 아이디어를 넣기 전에 이 셋을 기억할 것.
     */
    fun release() {
        touching = false
        playTook = false
        holdF = 0
        if (!pressed) return
        pressed = false
        val amount = press
        press = 0f
        if (faint > 0) return
        boost(JUMP * 0.4f + PRESS_POP * amount, launch = true)
        if (amount >= PRESS_BURST) {
            surprise = SURPRISE_FRAMES * 3
            sparkCool = 0                      // 일부러 만든 순간이라 쿨다운과 무관하게
            burst(SPARK_POKE + (8 * amount).toInt(), 1.2f + amount * 0.8f)
        }
    }

    /** 끌기 등으로 반응을 물릴 때 — 눌린 것은 그냥 펴진다(튕기지 않는다). */
    fun cancel() {
        touching = false
        playTook = false
        holdF = 0
        pressed = false
        press = 0f
    }

    // -------------------------------------------------- 손가락 놀이 · 인사 · 먹기 (2026-12-02)
    /**
     * 손에 매달린 채 세게 흔들렸다 — `turns` 는 방향을 바꾼 횟수(`sense.ShakeTurns`). 쌓이면 **어질 → 헤롱 → 기절**
     * (→ 공룡알)이고 문턱은 PC 와 같다. 기절하면 손에서 떨어져 뻗는다. 끌리는 중이 아니면 안 받는다.
     */
    fun shake(turns: Int) {
        if (!dragging || turns <= 0) return
        quiet = 0
        dizzy = min(dizzy + turns, FAINT_DIZZY)
        val was = dizzyStage
        stepDizzy()
        if (dizzyStage > was) onPlayShake?.invoke()
        if (dizzy < FAINT_DIZZY) return
        dragging = false
        flying = true
        thrown = false
        velX = 0f; velY = 0f
        knockOut()
    }

    /** 흔들린 단계(0 없음 · 1 어질 · 2 헤롱). 내려올 때는 문턱보다 더 식어야 한 단계 내린다(그림이 깜빡이지 않게). */
    private fun stepDizzy() {
        val up = if (dizzy >= HERONG_AT) 2 else if (dizzy >= EOJIL_AT) 1 else 0
        if (up > dizzyStage) dizzyStage = up
        while (dizzyStage > 0 && dizzy < (if (dizzyStage == 2) HERONG_AT else EOJIL_AT) - DIZZY_HYST) dizzyStage--
    }

    /** 두 번 톡 — 깡충(앞구르기 한 바퀴). 두 번째 `press` 뒤에 부른다. */
    fun doubleTap() {
        if (playTook) return                   // 둘째 톡도 놀이가 받았다 (빠르게 파먹기)
        if (dino || faint > 0 || party || away > 0 || dragging || flying) return
        played("두 번 톡")
        quiet = 0
        haptic(Haptic.Kind.CLICK)
        boost(JUMP * 0.6f)
        if (trick == 0) {
            trick = HOP_TRICK; trickLen = HOP_TRICK; flipN = 1; spinN = 0
        }
    }

    /**
     * 끌기 시작 — 손가락이 캐릭터 키의 1/4 넘게 움직였을 때 부른다(그전엔 `press`). 받았으면 참.
     * 눌린 것은 물린다(`cancel`). 이어서 `dragTo` 로 손끝 자리를, 놓을 때 `dragEnd` 로 빠르기를 준다.
     */
    fun dragStart(): Boolean {
        if (dino || faint > 0 || party || away > 0 || hatch > 0) return false
        cancel()
        played("끌기")
        quiet = 0
        endAct()
        walkTo = walkX
        dragging = true
        flying = false
        velX = 0f; velY = 0f
        vy = 0f; yoff = 0f
        onPlayGrab?.invoke()
        return true
    }

    /** 손끝 자리(px, `step`·`draw` 와 같은 화면 좌표) — 캐릭터 발이 손끝 바로 위에 매달린다. 놀이 범위 안으로 가둔다. */
    fun dragTo(x: Float, y: Float) {
        if (!dragging || stepU <= 0f) return
        val u = stepU
        val baseX = if (buddy != null) walkX + runx else runx
        posX = (x - stepCx) / u - baseX
        posY = (y - stepCy) / u - MascotSprite.ROWS / 2f - FINGER_GAP
        clampPos()
    }

    /**
     * 놓는다 — 놓는 순간의 손 빠르기(px/초). 빠르면 **던지기**(날아감 → 벽·바닥에 튕김 → 살살 닿으면 헉헉,
     * 세게 닿으면 꽈당), 느리면 그 자리에서 떨어져 통통 튄 뒤 제자리로 걸어간다.
     * 흔들려 어지러운 채 놓으면 빨라도 그냥 떨어진다(PC 와 같음).
     */
    fun dragEnd(vx: Float, vy: Float) {
        if (!dragging) return
        dragging = false
        val u = if (stepU > 0f) stepU else 1f
        velX = (vx / u / FPS).coerceIn(-FLY_MAX, FLY_MAX)
        velY = (vy / u / FPS).coerceIn(-FLY_MAX, FLY_MAX)
        thrown = kotlin.math.hypot(velX, velY) >= FLING_MIN && dizzyStage == 0
        if (!thrown) { velX = 0f; velY = 0f }
        if (thrown) played("던지기")
        if (onPlayPut?.invoke(bodyAt()[0], MascotSprite.ROWS / 2f + posY, velX * FPS, velY * FPS) == true) {
            velX = 0f; velY = 0f
            thrown = false
            return
        }
        flyHard = false
        flying = true
    }

    /** 좌우로 쓸기 — 몸 위에서 0.8초 안에 좌우를 세 번 바꾸면 부른다. 간지럼 한 번. */
    fun rub() {
        if (dino || faint > 0 || party || away > 0 || dragging || flying) return
        played("쓸기")
        quiet = 0
        cancel()
        endAct()
        walkTo = walkX
        if (mood == "잠") { woke = WAKE_FRAMES; return }
        tickle = TICKLE_FRAMES
    }

    /** 화면 켜짐(오랜만에 보임) — 인사 한 번. 부르는 쪽은 보통 `rest()` 뒤에 부른다. 자는 중엔 그대로 잔다. */
    fun greet() {
        if (dino || faint > 0 || party || away > 0 || mood == "잠" || playing) return
        quiet = 0
        walkTo = walkX
        wave = GREET_FRAMES
        waveDir = 1
    }

    /** 충전기 꽂음 — 먹기 한 번 (`PlugEdge` 가 꽂은 순간만 참을 낸다). */
    fun feed() {
        if (dino || faint > 0 || party || away > 0) return
        quiet = 0
        endAct()
        walkTo = walkX
        eat = EAT_FRAMES
    }

    /**
     * 놀이 칸 칩을 눌렀다 — 그 놀이를 한 번 보여 준다(그림 미리 보기). 이름은 `PLAYS`. 놀이 기록은 안 남긴다.
     */
    fun demo(play: String) {
        demoing = true
        demoQuiet = DEMO_QUIET
        try {
            when (play) {
                "톡" -> { press(); release() }
                "두 번 톡" -> { press(); release(); doubleTap() }
                "쓸기" -> rub()
                "끌기" -> if (canMove()) { endAct(); demoDrag = DEMO_FRAMES; posY = -DEMO_LIFT }
                "던지기" -> if (canMove()) {
                    endAct()
                    val side = if (edgeR >= -edgeL) 1f else -1f
                    posY = -DEMO_LIFT
                    velX = side * 1.2f; velY = -2.4f
                    thrown = true; flyHard = false; flying = true
                }
                "먹기" -> feed()
            }
        } finally {
            demoing = false
        }
    }

    private var demoQuiet = 0           // 보여 주기가 흘러가는 동안(꽈당 포함)은 진동을 안 낸다

    private fun canMove() = !dino && faint == 0 && !party && away == 0 && !dragging && !flying

    /** 손가락 놀이·먹기가 몸을 쓰고 있다 — 잔동작·딴짓을 겹치지 않는다. */
    private fun phoneBusy() = dragging || flying || thud > 0 || pant > 0 || tickle > 0 ||
        eat > 0 || woke > 0 || dizzyStage > 0 || demoDrag > 0 || abs(posX) > 0.01f

    private fun played(name: String) {
        if (!demoing) onPlay?.invoke(name)
    }

    private fun haptic(kind: Haptic.Kind) {
        if (demoing || demoQuiet > 0) return
        if (kind == Haptic.Kind.HEAVY) {
            if (heavyCool > 0) return
            heavyCool = HEAVY_COOL
        }
        onHaptic?.invoke(kind)
    }

    /** 놀이 범위 (칸, 제자리 기준) — 그리는 칸(배경화면이면 화면 가로 전체) 안에서 몸 반쪽만큼 안쪽. */
    private fun rangeX(): FloatArray {
        val half = if (buddy != null) BUDDY_H * 0.35f else MascotSprite.COLS / 2f + 1f
        val base = if (buddy != null) walkX else 0f
        val lo = edgeL + half - base
        val hi = edgeR - half - base
        return if (lo < hi) floatArrayOf(lo, hi) else floatArrayOf(0f, 0f)
    }

    /** 천장 (칸, `posY` 의 최소) — 머리가 그리는 칸 위 끝에 닿는 높이. */
    private fun ceilY(): Float {
        val tall = if (buddy != null) BUDDY_H else MascotSprite.ROWS.toFloat()
        return min(0f, edgeT + tall - MascotSprite.ROWS / 2f)
    }

    private fun clampPos() {
        val r = rangeX()
        posX = posX.coerceIn(r[0], r[1])
        posY = posY.coerceIn(ceilY(), 0f)
    }

    /** 손가락 놀이 한 걸음 — 날기·되돌아오기·타이머. 입력이 없으면 아무것도 안 바뀐다. */
    private fun stepPhone() {
        if (heavyCool > 0) heavyCool--
        if (demoQuiet > 0) demoQuiet--
        if (thud > 0) thud--
        if (pant > 0) pant--
        if (tickle > 0) tickle--
        if (eat > 0) eat--
        if (woke > 0) woke--
        if (demoDrag > 0 && --demoDrag == 0) { flying = true; thrown = false; velX = 0f; velY = 0f }
        if (dizzy > 0f) {                      // 매달려 있는 동안은 PC 처럼 천천히, 놓으면 3초 안에 식는다
            dizzy = max(0f, dizzy - if (dragging) DIZZY_HELD_DECAY else DIZZY_DECAY)
            stepDizzy()
        }
        if (dino) return

        when {
            dragging -> Unit                   // 손끝이 자리를 정한다
            flying -> stepFly()
            faint > 0 || away > 0 || party || hatch > 0 || playing -> velX = 0f
            else -> {                          // 제자리로 걸어 돌아온다 (어지러우면 다 깬 뒤에)
                velX = 0f
                if (abs(posX) > 0.01f && thud == 0 && pant == 0 && dizzyStage == 0) {
                    val d = -posX
                    posX += d.coerceIn(-RETURN_SPEED, RETURN_SPEED)
                    if (buddy != null) faceDir = if (d > 0) 1 else -1
                } else if (abs(posX) <= 0.01f) posX = 0f
            }
        }
    }

    /**
     * 벽 옆에 눕거나 쉬는 그림은 선 그림보다 넓어 칸 밖으로 잘린다. 밀려나 있는 동안 그림 폭만큼 안으로 당긴다.
     * 손에 들렸거나 나는 중 · 자리를 비우는 중 · 무대가 쥔 동안은 자리를 그쪽이 정한다.
     */
    private fun stepTuck() {
        val b = buddy
        var to = 0f
        if (b != null && posX != 0f && !dino && !playing && !dragging && !flying && running == 0 && !rushing && away == 0) {
            val half = min(b.widthAt(BUDDY_H), edgeR - edgeL) / 2f
            val x = walkX + posX
            to = x.coerceIn(edgeL + half, max(edgeL + half, edgeR - half)) - x
        }
        tuck += (to - tuck).coerceIn(-TUCK_SPEED, TUCK_SPEED)
    }

    /** 날기·떨어지기 — 벽·천장·바닥에 튕기며 느려지고, 바닥에 자리 잡으면 끝(헉헉 또는 꽈당). */
    private fun stepFly() {
        velY += FLY_GRAV
        posX += velX
        posY += velY
        val r = rangeX()
        if (posX < r[0] || posX > r[1]) {
            posX = posX.coerceIn(r[0], r[1])
            hit(abs(velX))
            velX = -velX * WALL_BOUNCE
        }
        val top = ceilY()
        if (posY < top) {
            posY = top
            hit(abs(velY))
            velY = -velY * WALL_BOUNCE
        }
        if (posY >= 0f) {                      // 바닥
            posY = 0f
            if (velY > 0f) hit(velY)
            velY = -velY * FLOOR_BOUNCE
            velX *= FLOOR_FRICTION
            if (abs(velY) < SETTLE_V && abs(velX) < SETTLE_X) {   // 바닥을 미끄러지다 멈췄다
                velY = 0f; velX = 0f
                flying = false
                if (thrown) { if (flyHard) thud = THUD_FRAMES else pant = PANT_FRAMES }
                thrown = false
            }
        }
        if (buddy != null && abs(velX) > 0.05f) faceDir = if (velX > 0) 1 else -1
    }

    /** 날다가 부딪혔다 — 세면 꽈당 거리(묵직한 진동). */
    private fun hit(speed: Float) {
        if (!thrown) return
        if (speed >= HARD_V) {
            flyHard = true
            haptic(Haptic.Kind.HEAVY)
        }
    }

    private fun resetPhone() {
        posX = 0f; posY = 0f; velX = 0f; velY = 0f; tuck = 0f
        dragging = false; flying = false; thrown = false; flyHard = false
        thud = 0; pant = 0; tickle = 0; eat = 0; woke = 0
        dizzy = 0f; dizzyStage = 0; demoDrag = 0; demoQuiet = 0
    }

    /** 시험 — 손가락 놀이 상태 들여다보기 (화면에는 안 쓴다). */
    fun phoneDebug() = PhoneDebug(posX, posY, dizzy, dragging, flying)

    data class PhoneDebug(val x: Float, val y: Float, val dizzy: Float,
                          val dragging: Boolean, val flying: Boolean)

    // -------------------------------------------------- 공룡알
    /** 기절에서 깨어났다 — 넓은 쪽으로 알이 굴러 나온다. */
    private fun layEgg() {
        val home = if (buddy != null) walkX else 0f
        val gap = if (buddy != null) EGG_GAP + 2f else EGG_GAP
        eggX0 = home + posX + tuck
        eggSide = if (edgeR >= -edgeL) 1 else -1
        if (EGG_GAP + 5f > (if (eggSide > 0) edgeR else -edgeL)) eggSide = -eggSide
        eggFar = gap
        // 밀려난 자리에서 뻗었으면 곧 제자리로 돌아간다: 지금 몸과 돌아갈 몸을 다 비켜 가장 가까운 데에 놓는다
        if (abs(eggX0 - home) > 0.5f) {
            val spots = listOf(eggX0 + eggSide * gap, eggX0 - eggSide * gap, home + eggSide * gap, home - eggSide * gap)
            val fits = spots.filter { it - 5f >= edgeL && it + 5f <= edgeR && abs(it - home) >= gap - 0.01f }
            val at = fits.filter { abs(it - eggX0) >= gap - 0.01f }.minByOrNull { abs(it - eggX0) } ?: fits.firstOrNull()
            if (at != null) {
                eggSide = if (at >= eggX0) 1 else -1
                eggFar = abs(at - eggX0)
            }
        }
        egg = EGG_LIFE
        eggAge = 0
        eggHits = 0
        eggShake = 0
        hatch = 0
    }

    /** 알 한 걸음 — 굴러 나오고, 흔들리고, 때가 지나면 사라지고, 깨지면 판을 연다. */
    private fun stepEgg() {
        if (hatch > 0) {
            hatch--
            if (hatch == 0) {                  // 다 깼다 — 클로디는 펑 사라지고, 공룡은 알 자리에 서서 판을 연다
                val at = eggAt()
                egg = 0
                eggHits = 0
                faint = 0                      // 뻗은 채 깼으면 깨운다 (공룡 그림이 가려지지 않게)
                poof()
                dino = true
                dinoAt = floatArrayOf(at[0], at[1] + com.kyijgnes.cooldown.dino.DinoSpec.EGG.size / 2f - 1f)
                onHatch?.invoke()
            }
            return
        }
        if (egg <= 0) return
        egg--
        eggAge++
        if (eggShake > 0) eggShake--
        if (egg == 0) eggHits = 0              // 아무도 안 깼다 — 사라진다
    }

    /** 알 한가운데 (몸 한가운데 기준 칸) — 굴러 나오는 동안은 포물선, 그 뒤엔 클로디 옆 땅 위. */
    private fun eggAt(): FloatArray {
        val restY = MascotSprite.ROWS / 2f - com.kyijgnes.cooldown.dino.DinoSpec.EGG.size / 2f
        // 캐릭터는 클로디보다 넓고 거닐므로 그 자리에서 조금 더 떨어져 나온다 (`layEgg`)
        val x0 = eggX0
        val gap = eggFar
        if (eggAge >= EGG_POP) return floatArrayOf(x0 + eggSide * gap, restY)
        val k = eggAge / EGG_POP.toFloat()
        return floatArrayOf(x0 + eggSide * gap * k, restY * k - 7f * 4f * k * (1f - k))
    }

    /** 지금 몸이 제자리에서 밀려난 만큼 (칸, 가로·세로). 곁에 다는 표시(`PetRefresh`)가 따라다닌다. */
    fun bodyAt(): FloatArray = floatArrayOf(posX + tuck + if (buddy != null) walkX else 0f, posY)

    /** 누른 자리가 알 위인가 (넉넉히). */
    fun hitsEgg(cx: Float, cy: Float, u: Float, x: Float, y: Float): Boolean {
        if (egg <= 0 || hatch > 0) return false
        val at = eggAt()
        return abs(x - (cx + at[0] * u)) <= 6.5f * u && abs(y - (cy + at[1] * u)) <= 7.5f * u
    }

    /** 알을 톡 — 금이 가고 흔들린다. 금을 다 채우고 한 번 더 두드리면 깨진다. */
    fun crackEgg() {
        if (egg <= 0 || hatch > 0) return
        quiet = 0
        eggHits++
        eggShake = EGG_SHAKE
        egg = max(egg, EGG_FADE + 90)          // 깨는 중에는 사라지지 않게
        val at = eggAt()
        val cracks = com.kyijgnes.cooldown.dino.DinoSpec.EGG_CRACKS.size
        val broke = eggHits > cracks
        repeat(if (broke) 16 else 3) {         // 껍데기 부스러기 (깨질 땐 한 움큼)
            val a = rnd(0f, TAU)
            val sp = rnd(0.15f, if (broke) 0.5f else 0.25f)
            sparks.add(spark(at[0] + cos(a) * 2f, at[1] + sin(a) * 2f, cos(a) * sp, sin(a) * sp - 0.12f,
                SPARK_LIFE * rnd(0.5f, 0.9f), if (rnd() < 0.6f) INK_SHELL else INK_BODY))
        }
        if (broke) hatch = HATCH_FRAMES
    }

    /** 판에서 돌아왔다 — 펑 하고 클로디로 돌아온다(눈이 동그래진 채). */
    fun unmorph() {
        if (!dino) return
        dino = false
        dinoAt = null
        quiet = 0
        surprise = SURPRISE_FRAMES * 3
        poof()
    }

    /** 변신할 때의 펑 — 몸 둘레 사방으로 흩어진다(쿨다운과 무관). 제목색은 안 쓴다(밝은 테마에서 까맣다). */
    private fun poof() {
        repeat(14) {
            val a = rnd(0f, TAU)
            val sp = rnd(0.2f, 0.45f)
            sparks.add(spark(cos(a) * 2.5f, yoff + sin(a) * 2f, cos(a) * sp, sin(a) * sp * 0.8f - 0.06f,
                SPARK_LIFE * rnd(0.6f, 1f), if (rnd() < 0.67f) INK_BODY else INK_STAR))
        }
    }

    /**
     * 한동안 안 보이다가 다시 보일 때 — **지친 것도 하던 딴짓도 잊는다.**
     * 그리는 동안에만 시간이 흐르므로, 안 그러면 어제 찌른 게 남아 오늘 한 번에 기절한다.
     */
    fun rest() {
        unmorph()              // 판에서 돌아왔다 (배경화면이 다시 보일 때)
        egg = 0                // 두고 간 알도 치운다
        hatch = 0
        eggHits = 0
        clicks = 0f
        combo = 0
        beats = 0
        cancel()
        quiet = 0
        act = ""
        exit = 0
        away = 0
        rushing = false
        running = 0
        runx = 0f
        party = false
        finale = 0
        shells.clear()
        shot = 0
        popDrop = 0
        zzz.clear()
        playHold(false)
        resetPhone()
    }

    /** 맞힌 횟수로 지금 몇 단인지. 한 단을 올리는 데 `TIER_HITS` 번씩 걸린다. */
    private fun tier(hits: Int): Int {
        if (hits <= 0) return 0
        return min(COMBO_MAX, TIER_UP.count { hits > it } + 1)
    }

    /** 콤보 단에 맞는 재주를 시작한다. 1단은 반짝이뿐, 5단은 앞구르기+팽이돌기+폭죽. */
    private fun beginTrick(combo: Int) {
        val spec = TRICKS[combo - 1]
        trick = spec[0]
        trickLen = max(1, spec[0])
        flipN = spec[1]
        spinN = spec[2]
        if (combo >= COMBO_MAX) {              // 마지막 단 — 사방으로 크게 한 번 더
            for (k in 0 until 10) {
                val a = rnd(0f, TAU)
                sparks.add(spark(cos(a) * 2f, yoff + sin(a) * 2f,
                    cos(a) * 0.3f, sin(a) * 0.24f - 0.07f,
                    SPARK_LIFE * rnd(0.7f, 1f), INK_BODY))
            }
        }
    }

    /**
     * 이번 박자에 크래커를 겨누는 쪽을 고른다 — **넓은 쪽이 자주 걸리게.**
     * (클로디가 화면 어디에 앉아 있느냐에 따라 한쪽이 좁다)
     */
    private fun aim() {
        val left = max(1f, -edgeL)
        val right = max(1f, edgeR)
        popSide = if (rnd() < left / (left + right)) -1 else 1
    }

    /**
     * **크래커 입에서 폭죽 한 알이 나간다.** 겨눈 쪽으로 쏘고, 날아간 알은
     * `stepShells` 가 자리에 닿는 순간 터뜨린다.
     *
     * ★★ **'몇 프레임에 도착'으로 잡지 말 것** — 화면 끝까지가 수십 칸이라 몇 프레임이면
     * 한 프레임에 제 몸을 몇 개씩 건너뛴다. 그걸 점 하나로 그리면 **아예 안 보인다**
     * (데스크탑에서 '이펙트만 뜨고 물체가 안 나온다' 였다). **속도**로 잡고 그리는 것도
     * 점이 아니라 **지나온 자리를 잇는 줄기**다(`drawShells`).
     */
    private fun shoot() {
        val sx = popMouth[0]
        val sy = popMouth[1]
        val fx = if (popSide < 0) rnd(edgeL + 1f, min(-2f, edgeL + 2f))
        else rnd(max(2f, edgeR - 2f), edgeR - 1f)
        val fy = rnd(edgeT + 2f, -3f)          // 위쪽에서 터진다
        val ink = FIREWORK_INKS[rndInt(0, FIREWORK_INKS.size)]
        val dist = kotlin.math.hypot(fx - sx, fy - sy)
        val fly = (dist / SHELL_SPEED).toInt().coerceIn(SHELL_MIN, SHELL_MAX)
        shells.add(Shell(sx, sy, (fx - sx) / fly, (fy - sy) / fly, fly, ink))
        // 뻥 — 입에서 색종이가 흩어진다 (터지는 건 저 위지만 쏜 자리도 티가 나야 한다)
        for (k in 0 until POP_CONFETTI) {
            val a = MascotSprite.POP_TILT + rnd(-0.55f, 0.55f)
            val sp = rnd(0.18f, 0.42f)
            sparks.add(spark(sx, sy, cos(a) * sp * popSide, sin(a) * sp,
                SPARK_LIFE * rnd(0.4f, 0.7f), FIREWORK_INKS[rndInt(0, FIREWORK_INKS.size)]))
        }
    }

    /** 쏘아 올린 알 한 걸음 — 꼬리를 흘리며 날아가다 자리에 닿으면 거기서 터진다. */
    private fun stepShells() {
        var i = 0
        while (i < shells.size) {
            val s = shells[i]
            s.x += s.vx; s.y += s.vy; s.left--
            sparks.add(spark(s.x, s.y, s.vx * 0.12f, s.vy * 0.12f + 0.02f,
                SPARK_LIFE * SHELL_TRAIL, s.ink))
            if (s.left <= 0) { pop(s.x, s.y, s.ink); shells.removeAt(i) } else i++
        }
    }

    /**
     * 쏘아 올린 알이 터진다 — 그 자리에서 **사방으로 팡** 흩뿌린다.
     * ★ **발마다 퍼지는 정도가 다르다** — 다 같으면 한 발을 복사해 놓은 것처럼 보인다.
     * ★★ **터지는 순간의 바깥 속도가 곧 '팡' 이다** — 느리게 뿜으면 한 뭉치로 뭉개져
     *   '터지는 게 안 보인다'(폰에서 실제로 그랬다). 데스크탑(`slim.py`)과 같은 세기로
     *   확 벌린 뒤 수명대로 사그라들게 한다.
     */
    private fun pop(fx: Float, fy: Float, ink: Int) {
        val spread = rnd(FINALE_SPREAD_MIN, FINALE_SPREAD_MAX)
        val core = if (rnd() < 0.5f) INK_STAR else ink
        // 한복판에 밝은 섬광 — '팡' 하고 터지는 그 찰나의 심지 (짧고 빠르게 흩어진다)
        for (k in 0 until FINALE_FLASH) {
            val a = rnd(0f, TAU)
            val r = rnd(0.25f, 0.6f) * spread
            sparks.add(spark(fx, fy, cos(a) * r, sin(a) * r,
                SPARK_LIFE * rnd(0.35f, 0.6f), INK_STAR))
        }
        val n = rndInt(FINALE_PER_MIN, FINALE_PER_MAX + 1)
        for (k in 0 until n) {
            val a = rnd(0f, TAU)
            val r = rnd(FINALE_V_MIN, FINALE_V_MAX) * spread
            sparks.add(spark(fx, fy, cos(a) * r, sin(a) * r - 0.12f,
                SPARK_LIFE * rnd(1.3f, 2.0f), if (k % 4 == 0) core else ink))
        }
    }

    /**
     * 위로 튀어오르게 한다. `launch` 면 잠시 **훨씬 높이** 나가도록 가둠을 푼다 —
     * 그건 꾹 누르기의 특전이고, 그냥 누르기·콤보는 `MAX_VY` 를 넘지 않는다.
     * ★ 상한이 없으면 연타할 때 속도가 쌓여 천장에 붙은 채 굼떠 보인다.
     * ★ **콤보의 상은 높이가 아니다** — 높이는 꾹 누르기 몫이고, 콤보는 재주·반짝이로 갚는다.
     */
    private fun boost(power: Float, launch: Boolean = false) {
        vy -= power
        if (launch) this.launch = LAUNCH_FRAMES else vy = max(vy, -MAX_VY)
    }

    /**
     * 반짝이를 한 움큼 뿜는다 — **흩뿌려** 놓고 사그라든다.
     * ★★ **부채꼴로 가지런히 퍼뜨리지 말 것** — 도형을 그린 것처럼 보인다(실제로 그랬다).
     * `foot` 이면 **발밑에서 옆으로 낮게** 인다(그냥 콕 찔렀을 때의 먼지),
     * 아니면 **머리 위로** 떠오른다(박자를 맞혀 크게 뛰었을 때).
     * ★★ **누를 때마다 뿜지 말 것** — 연타에서 앞것과 겹쳐 지저분하다(`SPARK_COOL`).
     */
    private fun burst(count: Int, power: Float, foot: Boolean = false) {
        if (sparkCool > 0) return
        sparkCool = SPARK_COOL
        for (k in 0 until count.coerceIn(0, 16)) {
            if (foot) {                        // 발밑 먼지 — 낮게 깔려 옆으로 퍼진다
                val side = if (rnd() < 0.5f) -1f else 1f
                sparks.add(spark(
                    side * rnd(1f, 3f), yoff + rnd(3f, 4.2f),
                    side * rnd(0.10f, 0.23f) * power, rnd(-0.11f, -0.03f) * power,
                    SPARK_LIFE * rnd(0.45f, 0.75f), INK_BODY,
                ))
            } else {                           // 머리 위 — 떠오른다
                sparks.add(spark(
                    rnd(-1f, 1f) * SPARK_SPREAD * power, yoff - rnd(2.5f, 7f),
                    rnd(-0.08f, 0.08f) * power, rnd(-0.31f, -0.13f) * power,
                    SPARK_LIFE * rnd(0.62f, 1f), INK_BODY,
                ))
            }
        }
    }

    private fun spark(x: Float, y: Float, vx: Float, vy: Float, life: Float, ink: Int) =
        Spark(x, y, vx, vy, life, life, ink)

    /**
     * 누른 자리가 클로디 위인가. `u` 는 칸 크기(px).
     * ★ 자리를 비운 동안에도 참이다 — **없는 자리를 누르면 불러낸 것**이라 호다닥 돌아온다.
     */
    fun hits(cx: Float, cy: Float, u: Float, x: Float, y: Float): Boolean {
        val b = buddy
        if (b != null) {                       // 캐릭터: 그려지는 네모 (거니는 자리까지)
            val h = BUDDY_H * u
            val halfW = max(b.widthAt(h) / b.size / 2f, 3f * u)   // 큰 모자는 빼고 몸만
            val foot = cy + (MascotSprite.ROWS / 2f + yoff + posY) * u
            return abs(x - (cx + (walkX + runx + posX + tuck) * u)) <= halfW + u && y in foot - h - u..foot + u
        }
        val halfW = (MascotSprite.COLS / 2f + 2f) * u
        val halfH = MascotSprite.ROWS / 2f * u
        return abs(x - (cx + posX * u)) <= halfW + u && abs(y - (cy + (yoff + posY) * u)) <= halfH + u
    }

    /**
     * 그린다. `cx`,`cy` 는 한가운데, `u` 는 칸 크기(px), `color` 는 몸 색,
     * `bg` 는 눈을 파낼 색, `star` 는 별·공 색, `prop` 은 노트북·z 같은 소품 색.
     */
    fun draw(
        c: Canvas, cx: Float, cy: Float, u: Float,
        color: Int, bg: Int, star: Int = color, prop: Int = star,
        green: Int = star, red: Int = color, glow: Int = star,
    ) {
        lastCx = cx
        lastCy = cy
        lastU = u
        val body = Paint().apply { this.color = color }
        val hole = Paint().apply { this.color = bg }
        // 붓은 색 수만큼만 만든다 — 알마다 만들면 30fps 에서 GC 가 쉴 틈이 없다.
        // 뒤 셋(초록·빨강·흰빛)은 **축하 폭죽 전용**이다(평소 반짝이는 몸 색뿐).
        val inks = arrayOf(body, Paint().apply { this.color = star },
            Paint().apply { this.color = prop }, Paint().apply { this.color = green },
            Paint().apply { this.color = red }, Paint().apply { this.color = glow },
            Paint().apply { this.color = SHELL })

        val b = buddy
        if (b != null) {
            drawBuddy(c, cx, cy, u, b, body, hole, inks)
            return
        }
        if (faint > 0) {
            val fx = cx + posX * u
            drawSprite(c, fx, cy + (1f + posY) * u, u * FAINT_SCALE, u * FAINT_SCALE,
                sin(t * 0.15f) * 0.20f, "faint", 1, 1, MascotSprite.LEGS_WIDE, body, hole)
            drawDizzy(c, fx, cy + posY * u - MascotSprite.ROWS / 2f * u * FAINT_SCALE - u, u, inks[INK_STAR])
            if (egg > 0) drawEgg(c, cx, cy, u, inks, hole)   // 홈 위젯 한 장: 뻗은 채로 곁에 알
            drawSparks(c, cx, cy, u, inks)
            return
        }
        if (dino) {                            // 판 속에 들어가 있다 — 판의 그 공룡이 작게 서 있다
            val at = dinoAt                    // 알에서 막 깼으면 알 자리에, 아니면 클로디 자리에
            if (at != null) drawDino(c, cx + at[0] * u, cy + at[1] * u, u, body, hole)
            else drawDino(c, cx, cy + MascotSprite.ROWS / 2f * u, u, body, hole)
            drawSparks(c, cx, cy, u, inks)
            return
        }

        // 자리 비움 — 화면 아래로 쏙 내려가 있다 (화면 밖이라 저절로 잘린다)
        val sink = sinkAmount()
        if (sink >= 1f) {
            drawSparks(c, cx, cy, u, inks)
            return
        }

        // --- 잔동작에서 오는 보정값들 ---
        var eyeDx = 0                          // 눈 굴리기는 **칸 단위**로 옮긴다
        if (look > 0) {
            val pr = 1f - look / 35f
            if (sin(pr * PI) > 0.5f) eyeDx = lookDir
        }
        var lean = 0f                          // 좌우 기울임은 **고개 갸웃할 때만**
        if (headTilt > 0) {
            val pr = 1f - headTilt / 46f
            lean = headTiltDir * 0.42f * sin(pr * PI)
        }
        var sxk = 1f
        var syk = 1f
        var reach = 0f
        if (stretch > 0) {                     // 기지개 — 위로 쭉 늘었다 준다 (팔도 번쩍)
            reach = sin((1f - stretch / 30f) * PI)
            syk = 1f + 0.24f * reach
            sxk = 1f - 0.10f * reach
        }
        // 뛸 때 몸이 늘었다 눌린다 — 이게 점프의 손맛이다(**세로로만**)
        val squash = (-vy * SQUASH).coerceIn(SQUASH_MIN, SQUASH_MAX)
        sxk *= 1f - squash * 0.55f
        syk *= 1f + squash
        // 재주 — 앞구르기(세로 회전)와 팽이돌기(가로 회전). 배율을 음수까지 돌리면
        // 도트를 그대로 뒤집어 그리므로 획이 안 뭉개진다.
        if (trick > 0) {
            val pr = (1f - trick.toFloat() / trickLen) * TAU
            if (flipN > 0) syk *= cos(pr * flipN)
            if (spinN > 0) sxk *= cos(pr * spinN)
        }
        val springScale = 1f + max(0f, -yoff) * 0.02f      // 위로 뜰수록 살짝 커짐
        // 낮잠 중엔 더 크고 느리게 숨쉰다
        val breathe = if (act == "nap") 1f + 0.10f * sin(t * 0.037f)
        else 1f + 0.045f * sin(t * 0.067f)
        sxk *= springScale * breathe
        syk *= springScale * breathe

        var px = cx + (runx + posX) * u                    // 달려오는 중이면 왼쪽에서 · 밀려난 자리
        var py = cy + (sin(t * 0.089f) * 0.55f + yoff + posY) * u  // 잔잔한 통통 + 용수철 · 들린 높이
        py += sink * (edgeB + MascotSprite.ROWS) * u        // 자리 비우러 내려가는 중
        val speed = abs(vy) + abs(yoff)                    // 출렁이는 중이면 신났다

        // 표정과 팔 — 콕 찔리면 놀라 만세, 출렁이면 눈웃음, 기지개도 만세
        var expr: String
        var armL: Int?
        var armR: Int?
        var legs = MascotSprite.LEGS
        var lap: FloatArray? = null            // 노트북 자리 (몸과 따로 움직인다)
        var ball: FloatArray? = null
        var extra: IntArray? = null
        var popper: FloatArray? = null         // 파티 폭죽 자리 [x, y]
        if (pressed) {                         // 눌리는 중 — 눈을 질끈 감고 납작해진다
            expr = "blink"; armL = 0; armR = 0
            sxk *= 1f + PRESS_FLAT * 0.75f * press
            syk *= 1f - PRESS_FLAT * press
            py += 1.6f * press * u
        } else if (running > 0 || rushing) {   // 달려오는 중 (불려서 올라오는 동안부터)
            // ★ 발 박자는 `t` 로 센다 — **올라오는 중과 달리는 중이 같은 걸음으로 이어진다**
            //   (`running` 으로 세면 땅에 닿는 순간 걸음이 처음으로 되감긴다).
            expr = if (surprise > 0) "surprise" else "grin"
            val step = (t / RUN_BEAT) % 2 == 0
            armL = if (step) -1 else 0
            armR = if (step) 0 else -1
            legs = if (step) MascotSprite.LEGS else MascotSprite.LEGS_RUN
        } else if ((dragging || flying) && dizzyStage == 0 || demoDrag > 0) {   // 끌림·날아감 — 뛰어오른 자세
            expr = "surprise"; armL = -1; armR = -1
            legs = MascotSprite.LEGS_RUN
            syk *= 1.08f; sxk *= 0.95f
        } else if (thud > 0) {                 // 꽈당 — 납작 눌렸다 펴진다
            val k = thud / THUD_FRAMES.toFloat()
            expr = "blink"; armL = 1; armR = 1
            syk *= 1f - 0.42f * k
            sxk *= 1f + 0.32f * k
            py += 1.7f * k * u
        } else if (woke > 0) {                 // 자다가 쓸려 깼다
            expr = "surprise"; armL = -1; armR = -1
        } else if (dizzyStage > 0) {           // 어질·헤롱 — 기절의 별 돌기를 약하게, 몸을 휘청
            val k = min(1f, dizzy / FAINT_DIZZY)
            expr = if (dizzyStage == 2) "faint" else "surprise"
            armL = 0; armR = 0
            lean += sin(t * 0.17f) * 0.28f * k
        } else if (pant > 0) {                 // 헉헉 — 팔을 늘어뜨리고 가쁘게 숨쉰다
            expr = "blink"; armL = 1; armR = 1
            syk *= 1f + 0.07f * sin(t * 0.7f)
        } else if (tickle > 0) {               // 간지럼 — 몸을 배배 꼰다
            expr = "grin"; armL = -1; armR = -1
            lean += sin(t * 0.9f) * 0.26f
        } else if (eat > 0) {                  // 먹기 — 냠냠 씹는다 (새 도트 없이 눌렸다 폈다)
            expr = if ((t / 6) % 2 == 0) "blink" else "grin"
            armL = 0; armR = 0
            val chew = abs(sin(t * 0.35f))
            syk *= 1f - 0.08f * chew
            sxk *= 1f + 0.05f * chew
        } else if (exit > 0) {                 // 하던 걸 접고 돌아앉는 중 — 소품을 치운다
            val k = exit / ACT_EXIT.toFloat()  // 1 → 0
            sxk *= 1f - 0.5f * sin((1f - k) * PI)   // 가운데서 납작 = 돌아앉는 결
            val done = if (surprise > 0) "surprise" else "idle"
            when (exitAct) {
                "type" -> {
                    px += MascotSprite.TYPE_SHIFT * u * k   // 물렸던 몸이 제자리로
                    expr = if (k > 0.5f) "side" else done
                    armL = if (k > 0.5f) null else 0
                    armR = armL
                    extra = if (k > 0.5f) MascotSprite.TYPE_ARM[1] else null
                    // 노트북은 몸을 안 따라간다 — 제자리에서 화면 밖으로 떨어진다
                    lap = floatArrayOf(cx + MascotSprite.TYPE_SHIFT * u,
                        py + (1f - k) * (1f - k) * (edgeB + MascotSprite.ROWS) * u)
                }
                "nap" -> {                     // 자다 깼다 — 눈을 뜨며 일어난다
                    py += 0.75f * u * k
                    expr = if (k > 0.5f) "blink" else done
                    armL = if (k > 0.5f) 1 else 0
                    armR = armL
                }
                else -> {                      // 공 놀이 — 던져 둔 공은 아래로 떨어져 나간다
                    expr = done; armL = 0; armR = 0
                    ball = floatArrayOf(ballAt[0],
                        ballAt[1] + (1f - k) * (1f - k) * (edgeB + MascotSprite.ROWS) * u)
                }
            }
        } else if (party) {                    // 완주 축하 — 크래커를 겨눴다 뻥, 폴짝, 만세
            expr = "grin"
            if (shot > 0) {                    // 막 터뜨렸다 — 팔을 든 채 몸이 늘고 밀린다
                armL = -1; armR = -1
                val s = shot / SHOT_FRAMES.toFloat()
                syk *= 1f + SHOT_STRETCH * s
                sxk *= 1f - SHOT_STRETCH * 0.4f * s
                px -= popSide * POP_KICK * s * u
            } else if (finale > 0 && hopIn <= SHOT_WIND) {   // 쏘기 직전 — 웅크린다
                armL = 0; armR = 0
                syk *= 1f - SHOT_CROUCH
                sxk *= 1f + SHOT_CROUCH * 0.6f
                py += 0.8f * u
            } else {                           // 그 사이엔 뜬 동안만 만세
                armL = if (yoff < -FINALE_CHEER) -1 else 0
                armR = armL
            }
            // 크래커는 **겨눈 쪽 손**에 들려 있다. 팔이 오르내리면 같이 따라간다.
            if (popDrop < POP_DROP) {
                val row = if (armL == -1) 3 else 4
                var hy = py + (row + 0.5f - 4f) * u * syk
                if (popDrop > 0) {             // 다 쏘면 손에서 놓아 아래로 치운다
                    val k = popDrop / POP_DROP.toFloat()
                    hy += k * k * (edgeB + MascotSprite.ROWS) * u
                }
                popper = floatArrayOf(px + popSide * MascotSprite.POP_HAND * u * sxk, hy)
            }
        } else if (surprise > 0) {
            expr = "surprise"; armL = -1; armR = -1
        } else if (speed > 0.6f) {
            expr = "grin"; armL = -1; armR = -1
        } else if (wave > 0) {                 // 손 흔들기 — 한 팔만 번쩍, 그 팔이 오르내린다
            val up = (wave / 5) % 2 == 0
            expr = "grin"
            armL = if (waveDir < 0) (if (up) -1 else 0) else 0
            armR = if (waveDir < 0) 0 else (if (up) -1 else 0)
        } else if (act == "type") {            // 노트북에 열중 — **옆으로 돌아앉아** 본다
            expr = "side"
            // 옆모습이라 기본 팔은 안 그리고(null), **노트북까지 뻗은 긴 팔**을 대신 그린다
            armL = null; armR = null
            extra = MascotSprite.TYPE_ARM[(actLeft / TYPE_BEAT) % 2]
            px += MascotSprite.TYPE_SHIFT * u  // 노트북까지 한 그림이 되게 몸을 오른쪽으로
            lap = floatArrayOf(px, py)         // 접을 땐 몸만 돌아가고 이건 제자리에 남는다
        } else if (act == "nap") {             // 낮잠 — 눈 감고 팔을 늘어뜨린 채 크게 숨쉰다
            expr = "blink"; armL = 1; armR = 1
            py += 0.75f * u
        } else if (act == "ball") {            // 공 놀이 — 던져 올렸다 받는다
            val frac = (t % BALL_PERIOD) / BALL_PERIOD.toFloat()
            ball = floatArrayOf(
                cx + sin(frac * TAU) * 2f * u,
                py - 4.4f * u - sin(frac * PI) * BALL_H * u,
            )
            ballAt = ball                      // 접을 때 공이 여기서부터 떨어진다
            val flying = frac > 0.12f && frac < 0.88f
            expr = if (flying) "grin" else "surprise"
            armL = if (flying) -1 else 0
            armR = armL
            eyeDx = if (frac < 0.5f) 1 else 0  // 공을 눈으로 좇는다
        } else if (blink > 0) {
            expr = "blink"; armL = 0; armR = 0
        } else if (reach > 0.5f) {
            expr = "idle"; armL = -1; armR = -1
        } else {
            expr = "idle"; armL = 0; armR = 0
        }

        drawSprite(c, px, py, u * sxk, u * syk, lean, expr, armL, armR, legs, body, hole, extra, eyeDx)
        if (dizzyStage > 0) {                  // 머리 위 별 — 어질은 하나, 헤롱은 둘
            drawDizzy(c, px, py - MascotSprite.ROWS / 2f * u - u, u, inks[INK_STAR], dizzyStage)
        }
        if (lap != null) drawLaptop(c, lap[0], lap[1], u, inks[INK_PROP])
        if (popper != null) drawPopper(c, popper[0], popper[1], u, inks)
        if (ball != null) {
            // ★ 공을 몸 색으로 그리면 **몸에 붙은 혹**처럼 보인다 — 호박색 장난감으로 둔다
            val r = BALL_R * u
            c.drawRect(ball[0] - r, ball[1] - r, ball[0] + r, ball[1] + r, inks[INK_STAR])
        }
        if (egg > 0 || hatch > 0) drawEgg(c, cx, cy, u, inks, hole)
        drawSparks(c, cx, cy, u, inks)
        drawShells(c, cx, cy, u, inks)   // 날아가는 폭죽은 반짝이보다 앞에
        drawZzz(c, cx, cy, u, inks[INK_PROP])
    }

    /**
     * 캐릭터를 그린다 — 발이 클로디 발 자리에, 키는 `BUDDY_H` 칸. 튀는 높이(`yoff`)·거닐기·달려오기·자리 비움
     * 내려가기는 클로디와 같이 받고, 표정·몸짓은 동작 그림이 맡는다. 알·반짝이·폭죽은 클로디 것 그대로.
     */
    private fun drawBuddy(c: Canvas, cx: Float, cy: Float, u: Float, b: Buddy, body: Paint, hole: Paint, inks: Array<Paint>) {
        if (dino) {                            // 판 속에 들어가 있다 — 공룡은 클로디 때와 같다
            val at = dinoAt
            if (at != null) drawDino(c, cx + at[0] * u, cy + at[1] * u, u, body, hole)
            else drawDino(c, cx, cy + MascotSprite.ROWS / 2f * u, u, body, hole)
            drawSparks(c, cx, cy, u, inks)
            return
        }
        val h = BUDDY_H * u
        val sink = sinkAmount()
        val fx = cx + (walkX + runx + posX + tuck) * u
        val fy = cy + (MascotSprite.ROWS / 2f + yoff + posY) * u + sink * (edgeB + BUDDY_H) * u
        val want = buddyMotion()
        if (sink < 1f && !playGone) {
            if (stillAt >= 0f) Buddy.still(b.character, want, c, fx, fy, h, stillAt, b.outfit, b.stage,
                room = if (b.outfit.isEmpty()) Float.MAX_VALUE else fy)          // 큰 모자는 그림 위 끝을 안 넘게
            else {
                b.update(want, pokeSeq, t)
                // 그림이 없는 옛 팩이면 빌린 그림을 눌러서라도 티를 낸다 (먹기 = 씹기, 꽈당 = 납작)
                val own = b.character.motions
                val squash = when {
                    want == "먹기" && "먹기" !in own -> 0.12f * abs(sin(t * 0.35f))
                    want == "꽈당" && "꽈당" !in own -> 0.6f * thud / THUD_FRAMES.toFloat()
                    else -> 0f
                }
                // 어질 그림이 없는 옛 팩은 빌린 그림을 휘청이게 한다
                val lean = if (dizzyStage > 0 && "어질" !in own) sin(t * 0.17f) * 0.15f * min(1f, dizzy / FAINT_DIZZY) else 0f
                b.draw(c, fx, fy, h, faceDir, t, lean = lean, squash = squash)
            }
        }
        if (party) {                           // 폭죽은 머리 옆 손 자리에서 나간다
            popMouth = floatArrayOf(walkX + popSide * b.widthAt(h) / 2f / u, MascotSprite.ROWS / 2f - BUDDY_H * 0.75f)
        }
        if (egg > 0 || hatch > 0) drawEgg(c, cx, cy, u, inks, hole)
        drawSparks(c, cx, cy, u, inks)
        drawShells(c, cx, cy, u, inks)
    }

    /**
     * 공룡알 — 테두리(소품 색)·껍데기(`SHELL`)·코랄 점, 두드린 만큼 금(테두리 색)이 번진다.
     * 이따금 좌우로 들썩이며(두드려 달라는 듯) 사라질 때가 되면 깜빡인다.
     * 깨질 땐 금 위(뚜껑)가 튀어 오르고, 밑동에서 작은 공룡이 올라온다.
     * ★ 칸 경계는 정수 픽셀로 반올림한다(틈이 안 생기게).
     */
    private fun drawEgg(c: Canvas, cx: Float, cy: Float, u: Float, inks: Array<Paint>, hole: Paint) {
        val art = com.kyijgnes.cooldown.dino.DinoSpec.EGG
        val at = eggAt()
        if (hatch == 0 && egg < EGG_FADE && (egg / 4) % 2 == 1) return   // 사라지기 전 깜빡임
        val cols = art[0].length
        var ox = cx + at[0] * u - cols / 2f * u
        val oy = cy + at[1] * u - art.size / 2f * u
        if (eggShake > 0) ox += (if (eggShake % 2 == 0) -0.6f else 0.6f) * u
        else if (hatch == 0 && eggAge > EGG_POP && eggAge % 75 < 8) ox += (if ((eggAge / 2) % 2 == 0) -0.4f else 0.4f) * u
        val k = if (hatch > 0) 1f - hatch / HATCH_FRAMES.toFloat() else 0f
        val split = com.kyijgnes.cooldown.dino.DinoSpec.EGG_SPLIT
        fun cell(x: Float, y: Float, col: Int, row: Int, p: Paint) {
            c.drawRect(Math.round(x + col * u).toFloat(), Math.round(y + row * u).toFloat(),
                Math.round(x + (col + 1) * u).toFloat(), Math.round(y + (row + 1) * u).toFloat(), p)
        }
        if (hatch > 0) {                       // 밑동 속에서 공룡이 올라온다 — 밑동 아래로는 안 보이게 자른다
            val bottom = oy + (art.size - 1) * u
            c.save()
            c.clipRect(ox - 6f * u, oy - 14f * u, ox + (cols + 6) * u, bottom)
            drawDino(c, ox + cols / 2f * u, bottom + (1f - k) * 9f * u, u, inks[INK_BODY], hole)
            c.restore()
        }
        for ((r, line) in art.withIndex()) {
            val lid = hatch > 0 && r < split
            if (lid && k > 0.7f) continue      // 뚜껑은 튀어 올라 사라졌다
            val dx = if (lid) eggSide * k * 3f * u else 0f
            val dy = if (lid) -k * 8f * u else 0f
            for ((col, ch) in line.withIndex()) {
                val p = when (ch) {
                    'o' -> inks[INK_PROP]
                    '#' -> inks[INK_SHELL]
                    '*' -> inks[INK_BODY]
                    else -> null
                } ?: continue
                cell(ox + dx, oy + dy, col, r, p)
            }
        }
        if (hatch > 0) return
        // 금 — 두드린 만큼
        val cracks = com.kyijgnes.cooldown.dino.DinoSpec.EGG_CRACKS
        for (i in 0 until min(eggHits, cracks.size)) {
            val cr = cracks[i]
            var j = 0
            while (j < cr.size) { cell(ox, oy, cr[j], cr[j + 1], inks[INK_PROP]); j += 2 }
        }
    }

    /**
     * 작은 공룡 — 판(`DinoSpec`)과 **같은 표**를 `DINO_U` 칸으로 작게 세운다. `cx` 는 가운데,
     * `feet` 는 발이 닿는 선. 알에서 올라올 때와 판 속에 들어가 있을 때 쓴다.
     * 숨쉬듯 한 칸의 반쯤 오르내리며 이따금 눈을 깜빡인다.
     * ★ 칸 경계는 정수 픽셀로 반올림한다(틈이 안 생기게, `drawSprite` 와 같은 까닭).
     */
    private fun drawDino(c: Canvas, cx: Float, feet: Float, u: Float, body: Paint, hole: Paint) {
        val du = u * DINO_U
        val rows = com.kyijgnes.cooldown.dino.DinoSpec.POSES.getValue("stand")
        val cols = rows.maxOf { it.length }
        val x0 = cx - cols * du / 2f
        val bob = if ((t / 19) % 2 == 1) du else 0f
        val y0 = feet - rows.size * du + bob
        fun cell(col: Int, row: Int, span: Int, p: Paint) {
            c.drawRect(Math.round(x0 + col * du).toFloat(), Math.round(y0 + row * du).toFloat(),
                Math.round(x0 + (col + span) * du).toFloat(), Math.round(y0 + (row + 1) * du).toFloat(), p)
        }
        for ((r, line) in rows.withIndex()) {
            var col = 0
            while (col < line.length) {
                if (line[col] != '#') { col++; continue }
                var run = 1
                while (col + run < line.length && line[col + run] == '#') run++
                cell(col, r, run, body)
                col += run
            }
        }
        val eyes = com.kyijgnes.cooldown.dino.DinoSpec.DINO_EYE.getValue(if (t % 95 < 4) "blink" else "open")
        var i = 0
        while (i < eyes.size) { cell(eyes[i], eyes[i + 1], 1, hole); i += 2 }
    }

    /** 도트 한 장. `lean` 은 **계단식 기울임** — 윗줄일수록 옆으로 더 민다(도트 결 유지). */
    private fun drawSprite(
        c: Canvas, cx: Float, cy: Float, ux: Float, uy: Float, lean: Float,
        expr: String, armL: Int?, armR: Int?, legs: Array<String>,
        body: Paint, hole: Paint, extra: IntArray? = null, eyeDx: Int = 0,
    ) {
        val mid = (MascotSprite.HEAD.size + legs.size) / 2f
        val x0 = cx - MascotSprite.COLS / 2f * ux
        val y0 = cy - mid * uy

        // ★ **칸 경계를 정수 픽셀로 맞춘다.** 실수 좌표로 그리면 이웃한 칸이 서로 다르게
        //   반올림돼 **머리카락 같은 틈**이 줄줄이 생긴다(폰에서 실제로 그랬다).
        //   좌우·상하 모두 '같은 식'을 반올림하므로 이웃 칸이 정확히 같은 선을 쓴다.
        // ★ 재주(회전)를 부리면 `ux`/`uy` 가 음수가 되므로 **두 점을 정렬해서** 그린다.
        fun cell(col: Int, row: Int, span: Int, p: Paint) {
            val slide = lean * (mid - row) * uy
            val ax = Math.round(x0 + col * ux + slide).toFloat()
            val bx = Math.round(x0 + (col + span) * ux + slide).toFloat()
            val ay = Math.round(y0 + row * uy).toFloat()
            val by = Math.round(y0 + (row + 1) * uy).toFloat()
            c.drawRect(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), p)
        }

        if (extra != null) {                   // 길게 뻗은 팔(타이핑) 같은 덧그림
            var i = 0
            while (i < extra.size) { cell(extra[i], extra[i + 1], 1, body); i += 2 }
        }
        if (armL != null) {
            val a = MascotSprite.ARM[armL] ?: MascotSprite.ARM[0]!!
            cell(a[0], a[1], 1, body)
        }
        if (armR != null) {                    // 오른팔은 좌우 뒤집기 (옆모습이면 안 그림)
            val a = MascotSprite.ARM[armR] ?: MascotSprite.ARM[0]!!
            cell(MascotSprite.COLS - 1 - a[0], a[1], 1, body)
        }

        for (rows in arrayOf(MascotSprite.HEAD, legs)) {
            val top = if (rows === legs) MascotSprite.HEAD.size else 0
            for ((r, line) in rows.withIndex()) {
                var col = 0
                while (col < line.length) {
                    if (line[col] != '#') { col++; continue }
                    var run = 1
                    while (col + run < line.length && line[col + run] == '#') run++
                    cell(col, top + r, run, body)
                    col += run
                }
            }
        }

        val eyes = MascotSprite.EYES[expr] ?: MascotSprite.EYES["idle"]!!
        var i = 0
        while (i < eyes.size) {
            cell(eyes[i] + eyeDx, eyes[i + 1], 1, hole)
            i += 2
        }
    }

    /**
     * 노트북 — ★★ **도트가 아니라 다각형 둘**로 그린다. 도트 격자로는 이 크기에서
     * 무슨 모양을 해도 판때기나 쐐기였다(데스크탑에서 다 해 보고 내린 결론).
     * ★ 고개를 따라 **기울이지 않는다** — 바닥에 놓인 물건이라 기울면 미끄러진 것처럼 보인다.
     */
    private fun drawLaptop(c: Canvas, cx: Float, cy: Float, u: Float, p: Paint) {
        val b = MascotSprite.LAP_BASE
        c.drawRect(cx + b[0] * u, cy + b[1] * u, cx + b[2] * u, cy + b[3] * u, p)
        val lid = MascotSprite.LAP_LID
        val path = Path()
        path.moveTo(cx + lid[0] * u, cy + lid[1] * u)
        var i = 2
        while (i < lid.size) { path.lineTo(cx + lid[i] * u, cy + lid[i + 1] * u); i += 2 }
        path.close()
        c.drawPath(path, p)
    }

    /**
     * 파티 폭죽(크래커) — 쥔 쪽은 좁고 입은 넓은 원뿔을 겨눈 쪽으로 기울여 든다.
     * 입 자리를 `popMouth` 에 남겨 뒀다가 **다음 발이 거기서 나가게** 한다.
     *
     * ★ 노트북과 같이 **다각형**이다(도트 격자로는 이 크기에 원뿔이 안 나온다).
     * ★ 몸과 같은 색으로 그리면 **몸에 붙은 혹**처럼 보인다 — 밝은 색 물건으로 둔다.
     */
    private fun drawPopper(c: Canvas, hx: Float, hy: Float, u: Float, inks: Array<Paint>) {
        val dx = cos(MascotSprite.POP_TILT) * popSide
        val dy = sin(MascotSprite.POP_TILT)
        val px = -dy * popSide                 // 축에 수직인 방향
        val py = dx * popSide
        val mx = hx + dx * MascotSprite.POP_LEN * u
        val my = hy + dy * MascotSprite.POP_LEN * u
        popMouth = floatArrayOf((mx - lastCx) / u, (my - lastCy) / u)
        val b = MascotSprite.POP_BASE * u
        val m = MascotSprite.POP_MOUTH * u
        val path = Path()
        path.moveTo(hx + px * b, hy + py * b)
        path.lineTo(mx + px * m, my + py * m)
        path.lineTo(mx - px * m, my - py * m)
        path.lineTo(hx - px * b, hy - py * b)
        path.close()
        c.drawPath(path, inks[INK_GLOW])
        // 입에 두른 띠 한 줄 — 원뿔이 통짜 세모로 안 보이게 (호박색 = 잔치 물건)
        val band = Paint().apply {
            color = inks[INK_STAR].color
            strokeWidth = u * 0.5f
        }
        c.drawLine(mx + px * m, my + py * m, mx - px * m, my - py * m, band)
    }

    /**
     * 쏘아 올려 날아가는 중인 폭죽.
     * ★★ **점 하나로 그리지 말 것** — 한 프레임에 제 몸을 몇 개씩 지나므로 눈에 안 걸린다
     * (데스크탑에서 '이펙트만 뜨고 물체가 안 나온다' 였다). **지나온 자리를 잇는 줄기**로
     * 그린다 — 머리가 제일 크고 꼬리로 갈수록 작아져 솟아오르는 결이 남는다.
     */
    private fun drawShells(c: Canvas, cx: Float, cy: Float, u: Float, inks: Array<Paint>) {
        for (s in shells) {
            val n = max(2, (kotlin.math.hypot(s.vx, s.vy) / SHELL_STEP).toInt())
            for (i in 0 until n) {
                val k = i / n.toFloat()        // 0 = 머리(지금 자리), 1 = 꼬리 끝
                plus(c, cx + (s.x - s.vx * k) * u, cy + (s.y - s.vy * k) * u,
                    u * (0.5f - 0.28f * k), inks[s.ink])
            }
        }
    }

    /** 낮잠 z — 머리 위로 비스듬히 떠오른다(멀어질수록 커진다). */
    private fun drawZzz(c: Canvas, cx: Float, cy: Float, u: Float, p: Paint) {
        for (z in zzz) {
            val k = u * (0.7f + 0.5f * (1f - z[2] / NAP_LIFE))
            for ((r, line) in MascotSprite.NAP_Z.withIndex()) {
                for (col in line.indices) {
                    if (line[col] != '#') continue
                    val x = cx + z[0] * u + col * k
                    val y = cy + z[1] * u + r * k
                    c.drawRect(x, y, x + k, y + k, p)
                }
            }
        }
    }

    /** 기절 — 별 셋이 머리 위를 돈다 (도트답게 십자). */
    private fun drawDizzy(c: Canvas, cx: Float, top: Float, u: Float, p: Paint, n: Int = 3) {
        for (k in 0 until n) {
            val a = t * 0.26f + k * 2.09f
            val x = cx + sin(a) * u * 3.4f
            val y = top + sin(a + 1.57f) * u * 1.1f
            plus(c, x, y, u * 0.5f, p)
        }
    }

    /** 뿜은 반짝이 — 도트 십자가 떠오르며 **수명대로 작아진다**(가루가 흩어지는 결). */
    private fun drawSparks(c: Canvas, cx: Float, cy: Float, u: Float, inks: Array<Paint>) {
        for (s in sparks) {
            val k = u * SPARK_SIZE * (s.life / s.born)
            if (k < 0.6f) continue
            plus(c, cx + s.x * u, cy + s.y * u, k, inks[s.ink])
        }
    }

    private fun plus(c: Canvas, x: Float, y: Float, r: Float, p: Paint) {
        c.drawRect(x - r, y - r / 3f, x + r, y + r / 3f, p)
        c.drawRect(x - r / 3f, y - r, x + r / 3f, y + r, p)
    }

    // -------------------------------------------------- 난수
    // ★ **`Math.random()` 을 쓰지 않는다** — 폰 없이 뽑는 미리보기 PNG 가 돌릴 때마다
    //   달라지면 '바뀐 것'과 '흔들린 것'을 못 가린다. 씨앗이 고정된 자리 난수를 쓴다.
    private var seed = 0x2545F491

    private fun rnd(): Float {
        seed = seed * 1103515245 + 12345
        return ((seed ushr 9) and 0xFFFF) / 65536f
    }

    private fun rnd(a: Float, b: Float) = a + (b - a) * rnd()

    private fun rndInt(a: Int, b: Int) = a + (rnd() * (b - a)).toInt().coerceAtMost(b - a - 1)

    /**
     * 테스트가 노는 규칙을 확인할 때 들여다보는 창구 — **화면에는 안 쓴다.**
     * (박자를 맞히면 단이 오르고 안 지치는가 / 마구 두드리면 뻗는가)
     */
    fun debug() = Debug(combo, faint > 0, party, clicks)

    data class Debug(val combo: Int, val fainted: Boolean, val finale: Boolean, val tired: Float)

    /** 미리보기·테스트에서 특정 장면을 세워 보기 위한 손잡이 (실제 동작은 스스로 고른다). */
    fun poseForPreview(what: String) {
        rest()
        when (what) {
            "type", "nap", "ball" -> { startAct(what); actLeft = ACT_MAX }
            "faint" -> faint = FAINT_FRAMES / 2
            // 반쯤 내려간 순간 — 다 내려가면 화면 밖이라 그림에 아무것도 안 남는다
            "away" -> { awayTotal = AWAY_MIN; away = AWAY_MIN - AWAY_LEAD - SINK_FRAMES / 2 }
            // 완주 축하 — 크래커를 들고 쏘는 장면 (몇 프레임 굴려야 폭죽이 뜬다)
            "party" -> { finale = FINALE_FRAMES; party = true; popDrop = 0; aim(); hopIn = 1 }
            // 판 속에 들어가 있는 채 (판은 안 그린다)
            "dino" -> dino = true
            // 기절에서 깨어나 굴러 나온 알 — 한 번 두드려 금이 간 채
            "egg" -> { layEgg(); eggAge = EGG_POP + 10; eggHits = 1 }
            // 깨지는 중 — 뚜껑이 튀어 오르고 공룡이 올라오는 한가운데
            "hatch" -> { layEgg(); eggAge = EGG_POP + 10; hatch = HATCH_FRAMES / 2 }
        }
    }

    /** 테스트 — 기절이 끝날 때까지 걸리는 프레임. */
    fun faintFrames() = FAINT_FRAMES

    /** 테스트 — 뻗고 알이 나오기까지 걸리는 프레임. */
    fun eggAfterFaint() = EGG_AFTER_FAINT

    /**
     * 알에서 깬 공룡이 지금 서 있는 곳 — `[가운데 x, 발 y, 도트 한 칸]`(마지막으로 그린 자리, px).
     * 공룡 점프 판이 이 자리에서 공룡을 받아 **폴짝 판으로 옮기며** 열린다(`DinoBoard.startIntro`).
     */
    fun hatchPoint(): FloatArray {
        val at = dinoAt ?: floatArrayOf(0f, MascotSprite.ROWS / 2f)
        return floatArrayOf(lastCx + at[0] * lastU, lastCy + at[1] * lastU, lastU * DINO_U)
    }

    /**
     * 홈 위젯의 클로디 한 장 — 위젯은 그림 한 장이라 움직이지 않는다. 장면을 세워 그린다.
     * `poke` 막 찔려 신난 얼굴 · `egg` 뻗은 채로 곁에(오른쪽) 알, 금 `cracks` 개 · 그 밖은 평소.
     */
    fun poseForWidget(stage: String, cracks: Int) {
        rest()
        stillAt = if (stage == "egg") 0.6f else 0f    // 캐릭터: 뻗은 장면 · 그 밖은 첫 장면
        when (stage) {
            "poke" -> vy = -1.5f               // 신나서 눈웃음 (출렁이는 중으로 본다)
            "egg" -> {
                faint = FAINT_FRAMES / 2
                layEgg()
                eggSide = 1
                eggAge = EGG_POP + 10
                eggHits = cracks
            }
        }
    }

    private companion object {
        const val PI = Math.PI.toFloat()
        const val TAU = (Math.PI * 2).toFloat()

        // ── 손가락 놀이 · 인사 · 먹기 (2026-12-02, 흔든 폭과 빠르기 문턱은 `sense.ShakeTurns` 에) ──
        const val FPS = 30f
        const val TUCK_SPEED = 1.5f      // 벽 옆의 넓은 그림을 안으로 당기는 빠르기 (칸/걸음)
        const val RETURN_SPEED = 0.15f   // 밀려난 자리에서 제자리로 걸어 돌아오는 빠르기
        const val FINGER_GAP = 1f        // 끌 때 발이 손끝보다 이만큼(칸) 위 (손가락에 안 가리게)
        const val FLING_MIN = 0.8f       // 놓는 빠르기가 이만큼(칸/프레임) 넘으면 던진 것
        const val FLY_MAX = 6f
        const val FLY_GRAV = 0.12f
        const val WALL_BOUNCE = 0.55f
        const val FLOOR_BOUNCE = 0.45f
        const val FLOOR_FRICTION = 0.75f
        const val SETTLE_V = 0.6f        // 바닥에서 이보다 느리게 튀면 자리 잡는다
        const val SETTLE_X = 0.3f        // 바닥을 이보다 느리게 미끄러지면 자리 잡는다
        const val HARD_V = 2.0f          // 이 빠르기 넘게 부딪히면 꽈당 거리
        const val THUD_FRAMES = 36       // 꽈당
        const val PANT_FRAMES = 60       // 헉헉
        const val TICKLE_FRAMES = 60     // 간지럼
        const val EAT_FRAMES = 90        // 먹기
        const val WAKE_FRAMES = 40       // 자다 쓸려 깸
        const val GREET_FRAMES = 32      // 인사
        const val HOP_TRICK = 18         // 두 번 톡 깡충 (앞구르기 한 바퀴)
        const val HEAVY_COOL = 30        // 묵직한 진동은 1초에 한 번까지
        // 끌며 흔들기 — PC `skins/base.py` 의 `SHAKE_STAGES`·`SHAKE_DECAY`·`SHAKE_HYST` 와 같다 (방향 한 번 바꿈 = 1)
        const val EOJIL_AT = 9f          // 어질
        const val HERONG_AT = 20f        // 헤롱
        const val FAINT_DIZZY = 32f      // 기절
        const val DIZZY_HYST = 3f        // 내려올 때는 이만큼 더 식어야 한 단계 내린다
        const val DIZZY_HELD_DECAY = 1.5f / FPS         // 매달린 동안 식는 빠르기 (초에 1.5)
        const val DIZZY_DECAY = FAINT_DIZZY / 3f / FPS  // 놓은 뒤 — 가장 어지러워도 3초면 깬다
        const val DEMO_FRAMES = 45       // 놀이 칸 보여 주기 길이
        const val DEMO_LIFT = 3f
        const val DEMO_QUIET = 150       // 보여 주기 뒤 이만큼(5초)은 진동 없음

        const val PLAY_HOLD = 36         // 차림을 벗기는 꾹 (1.2초, PC `TUNE.STRIP_HOLD`)

        // 캐릭터팩 캐릭터 (`buddy`)
        const val BUDDY_H = 13f          // 캐릭터 키 (칸). 클로디(10칸)보다 조금 크게 — 그림이 잘 보이게
        const val WALK_SPEED = 0.09f     // 거니는 빠르기 (칸/프레임)
        const val WALK_RANGE = 5f        // 제자리에서 이만큼(칸)까지 거닌다
        const val TOUCH_LATE = 60        // 마지막 누름 뒤 이만큼(2초)은 튀는 것을 누르기 놀이로 본다
        val STAGE_AT = floatArrayOf(9f, 17f, 26f)      // 콕 누적(`clicks`)이 이만큼이면 짜증·화남·포기 (기절 36)
        val TAP_STAGES = arrayOf("놀람", "짜증", "화남", "포기")

        const val SPRING_K = 0.13f
        const val SPRING_DAMP = 0.10f

        const val LIFT = 7.0f            // 최대한 뜨는 높이 (칸) — 몸이 8칸이니 거의 한 몸
        const val JUMP = 2.7f            // 콕 찔렀을 때 (칸/프레임)
        const val MAX_VY = 3.3f          // 콕·콤보로 낼 수 있는 최대 속도 (꾹 누르기는 예외)

        // **꾹 누르고 있으면 눌린다.** 떼면 용수철처럼 튕겨 오른다.
        const val HOLD_FRAMES = 10       // 이만큼 얹혀 있어야 '꾹 누름' (0.33초)
        const val PRESS_FRAMES = 35f     // 이만큼이면 최대로 눌린다
        const val PRESS_FLAT = 0.46f     // 최대로 납작해지는 정도
        const val PRESS_POP = 14.0f      // 떼면 튕겨 오르는 힘 (눌린 만큼 곱해진다)
        const val PRESS_BURST = 0.35f    // 이만큼 넘게 눌렸다 떼면 **팡** 터진다
        const val LAUNCH_LIFT = 55f      // 날아오르는 동안엔 이 높이까지 (칸)
        const val LAUNCH_FRAMES = 62

        // ── 공룡알 (기절 → 알 → 톡톡 깨면 공룡 점프) ──
        const val EGG_LIFE = 360         // 알이 기다려 주는 프레임 (12초) — 안 깨면 사라진다
        const val EGG_AFTER_FAINT = 30   // 뻗고 이만큼(1초) 뒤에 알이 굴러 나온다 (깨어날 때가 아니라)
        const val EGG_FADE = 45          // 사라지기 전 이만큼(1.5초) 깜빡인다
        const val EGG_POP = 16           // 클로디 곁으로 굴러 나오는 데 걸리는 프레임
        const val EGG_GAP = 11f          // 클로디 한가운데에서 알 한가운데까지 (칸) — 9 는 팔에 붙었다
        const val EGG_SHAKE = 6          // 두드리면 이만큼 흔들린다
        const val HATCH_FRAMES = 20      // 깨지는 장면 (뚜껑이 튀고 공룡이 올라온다) — 끝나면 판
        const val DINO_U = 0.5f          // 작은 공룡의 도트 한 칸 (클로디 칸 대비) — 덩치가 비슷해진다
        const val SHELL = 0xFFF6EEDE.toInt()   // 껍데기 — 밝게·어둡게 어디서나 테두리와 대비가 난다

        // 뛸 때 몸이 늘었다 눌린다(스쿼시·스트레치) — 없으면 그냥 미끄러질 뿐이라 손맛이 없다
        const val SQUASH = 0.12f
        const val SQUASH_MAX = 0.34f
        const val SQUASH_MIN = -0.20f

        // **박자 맞히기** — 바닥에 멎는 순간에만 맞은 것으로 친다.
        // ★★ **폰은 데스크탑보다 여유 있게 잡는다**(2026-08-04, 쓰는 사람이 "너무 어렵다").
        //   손가락은 마우스처럼 정확히 못 찍고, 배경화면은 아이콘 사이 빈 곳만 눌리며,
        //   누르는 순간이 곧 판정이라 되돌릴 틈도 없다. 창을 **4프레임(133ms) → 6프레임
        //   (200ms)** 으로 넓히고, **한 번 놓쳐도 이어지게**(`BEAT_WINDOW` 40 > 두 번째
        //   기회까지의 19프레임) 뒀다. 그래도 **아무 때나 치면 콤보는 0으로 끊긴다** —
        //   박자를 맞혀야 하는 놀이라는 것 자체는 그대로다.
        const val BEAT_AT = 1.1f         // 제자리보다 이만큼 아래(칸)까지 내려가야
        const val BEAT_V = 1.35f         // 그 자리에서 이만큼 느려야 (되돌아 오르는 꼭짓점)
        const val BEAT_WINDOW = 40       // 이 프레임 안에 다시 맞혀야 이어진다 (1.3초)
        const val COMBO_MAX = 5
        const val COMBO_JUMP = 0.17f     // 콤보 한 번마다 조금 더 높이 (상한 MAX_VY 에 걸린다)

        // ★ **한 단을 올리는 데 두세 번 맞혀야 한다.** 올라가는 중엔 소박하게 반짝이만,
        //   그 단의 마지막 한 방에서 재주가 터진다 — 그래야 올라가는 맛이 있다.
        val TIER_HITS = intArrayOf(2, 2, 3, 3, 3)
        val TIER_UP = IntArray(TIER_HITS.size) { i -> TIER_HITS.take(i + 1).sum() }

        /** 단마다 다른 재주 — (프레임 수, 세로 회전 바퀴, 가로 회전 바퀴) */
        val TRICKS = arrayOf(
            intArrayOf(0, 0, 0),         // 1단 반짝이만
            intArrayOf(18, 1, 0),        // 2단 앞구르기
            intArrayOf(22, 2, 0),        // 3단 두 바퀴
            intArrayOf(19, 0, 2),        // 4단 팽이돌기
            intArrayOf(24, 2, 2),        // 5단 둘 다 + 폭죽
        )
        const val TRICK_TRAIL = 3        // 재주 부리는 동안 이 프레임마다 반짝이 하나

        // ── 완주 축하 (데스크탑 `slim.py` 의 `FINALE_*`·`SHELL_*`·`SHOT_*` 를 옮긴 것) ──
        // ★★ 축하하는 동안은 **누르는 걸 안 받는다**(`party`). 그 '동안' 은 쏘는 프레임이
        //   아니라 **반짝이가 다 사그라들 때까지**다 — 안 그러면 화면엔 폭죽이 한창인데
        //   클로디만 먼저 평소로 돌아가 클릭에 반응한다.
        const val FINALE_FRAMES = 90     // 폭죽을 쏘아 올리는 프레임 (약 3초 — 꼬리까지 ≈ 5초)
        const val FINALE_PER_MIN = 14    // 한 발에 뿜는 반짝이 (발마다 다르게) — 팡 하려면 넉넉히
        const val FINALE_PER_MAX = 20
        const val FINALE_FLASH = 5       // 터지는 찰나 한복판에 튀는 밝은 섬광
        // ★★ 터지는 바깥 속도(칸/프레임) — 데스크탑과 같은 세기다. 작으면 한 뭉치로 뭉개져
        //   '터지는 게 안 보인다'. 폰은 화면이 커서 이만큼은 벌려야 폭죽으로 읽힌다.
        const val FINALE_V_MIN = 0.5f
        const val FINALE_V_MAX = 1.1f
        const val FINALE_SPREAD_MIN = 0.6f    // 발마다 퍼지는 정도도 다르다
        const val FINALE_SPREAD_MAX = 1.5f
        // ★ 폴짝은 **누를 때보다 작고 잦게**(춤추듯). 크게 한 번씩 뛰면 눌러서 튄 것과
        //   똑같아 보인다 — '축하 중에 누르면 계속 점프한다' 로 읽힌다(데스크탑에서 겪음).
        const val FINALE_HOP = 12        // 이 프레임마다 한 박자 (웅크렸다 쏘며 폴짝)
        const val FINALE_POP = 1.25f     // 그 폴짝의 힘 (`JUMP` 배수) — 콕 찌른 것보다 작게
        const val FINALE_CHEER = 0.5f    // 이만큼(칸) 떠 있으면 두 팔 번쩍

        // 파티 폭죽(크래커)으로 쏘아 올리는 알 — 모양은 `MascotSprite.POP_*`
        const val SHELL_SPEED = 3.0f     // 날아가는 속도 (칸/프레임)
        const val SHELL_MIN = 6          // 아무리 가까워도 이만큼은 날아간다 (프레임)
        const val SHELL_MAX = 19         // 아무리 멀어도 이만큼 안에 닿는다 (안 늘어지게)
        const val SHELL_SHOTS_MIN = 2    // 한 박자에 이만큼 쏜다 (여러 발이 겹쳐 팡팡)
        const val SHELL_SHOTS_MAX = 4
        const val SHELL_STEP = 0.8f      // 줄기를 이만큼(칸)마다 한 알씩 찍어 잇는다
        const val SHELL_TRAIL = 0.8f     // 지나온 자리에 남기는 연기 (반짝이 수명 배수)
        const val POP_CONFETTI = 6       // 쏠 때 입에서 흩어지는 색종이
        const val POP_KICK = 1.1f        // 쏜 반동으로 몸이 뒤로 밀리는 정도 (칸)
        const val POP_DROP = 12          // 다 쏘고 나면 이만큼에 걸쳐 아래로 치운다
        // 던지는 몸짓 — **웅크렸다가 쭉 펴며 쏜다.** 그냥 통통 튀면 누른 것에 반응하는
        // 것과 구별이 안 된다.
        const val SHOT_WIND = 4          // 쏘기 전에 이만큼 웅크린다
        const val SHOT_CROUCH = 0.18f
        const val SHOT_FRAMES = 8        // 쏘고 나서 이만큼은 팔을 든 채 몸이 늘어난다
        const val SHOT_STRETCH = 0.20f

        const val SURPRISE_FRAMES = 10
        // ★ 어쩌다 기절하면 놀라니까 높게 잡는다 — 작정하고 두드려야 뻗는다.
        //   한 번에 +2.4(박자를 맞히면 +1.0), 매 프레임 CLICK_DECAY 만큼 식는다.
        // ★ **폰은 36 으로 낮췄다**(데스크탑은 46 그대로, 2026-09-26). 기절이 곧 공룡알로 가는
        //   문이 되어 들어가기 편하게 해 달라는 지시. 박자대로 놀면 여전히 안 쌓인다(초당 +2.1 < 식음 3.1).
        const val FAINT_AT = 36f
        const val CLICK_DECAY = 0.104f
        const val FAINT_FRAMES = 80      // 약 2.7초
        // 기절 땐 X_X 눈이 보일 만큼만 키운다. ★ 1.3 은 딴 친구가 나타난 것처럼 커 보였다.
        const val FAINT_SCALE = 1.15f

        const val SPARK_LIFE = 30f       // 반짝이 수명 (프레임)
        const val SPARK_POKE = 6         // 박자를 맞혔을 때 (콤보만큼 더 나온다)
        const val SPARK_DUST = 3         // 그냥 콕 찔렀을 때 발밑에 이는 먼지
        const val SPARK_WAKE = 7         // 기절에서 깨어날 때
        const val SPARK_COOL = 35        // 한 번 뿜으면 이만큼은 다시 안 뿜는다 (연타에 안 겹치게)
        const val SPARK_SPREAD = 4f      // 흩뿌리는 가로 폭 (칸)
        const val SPARK_SIZE = 0.55f     // 반짝이 크기 (칸 대비). 작을수록 가루 같다.
        const val SPARK_GRAV = 0.0096f   // 떠오르던 것이 처지는 정도
        const val INK_BODY = 0
        const val INK_STAR = 1
        const val INK_PROP = 2
        // 아래 셋은 **축하 폭죽·크래커 전용** — 평소 반짝이는 몸 색뿐이다
        const val INK_GREEN = 3
        const val INK_RED = 4
        const val INK_GLOW = 5           // 크래커 몸통 (바탕과 최대 대비)
        const val INK_SHELL = 6          // 공룡알 껍데기
        // ★ **폭죽 색에 `INK_GLOW`(제목색)를 넣지 말 것** — 밝은 테마에서 거의 검정이라
        //   **까만 폭죽**이 날아간다(미리보기에서 확인). 그건 물건 색이지 불꽃 색이 아니다.
        val FIREWORK_INKS = intArrayOf(INK_BODY, INK_STAR, INK_GREEN, INK_RED)

        /** 딴짓을 접는 데 걸리는 프레임 — 곧바로 지우면 한 프레임에 딴 그림으로 갈린다. */
        const val ACT_EXIT = 11

        // ── 딴짓 (오래 심심할 때) ──
        // ★ 자주 하면 산만하다 — `DEEP_IDLE` 은 넉넉히 잡고, **딴짓 중에는 `quiet` 를 안 센다.**
        const val DEEP_IDLE = 2000       // 이만큼(≈68초) 아무 반응이 없으면 딴짓을 시작한다
        const val ACT_MIN = 270          // 한 가지 딴짓 지속 (9~18초)
        const val ACT_MAX = 540
        const val AWAY_MIN = 230         // 자리 비움 지속 (8~15초)
        const val AWAY_MAX = 460
        const val AWAY_LEAD = 27         // 내려가기 전에 손 흔드는 프레임 (인사하고 간다)
        // ★ **내려가는 시간은 데스크탑보다 길게 잡는다.** 데스크탑은 작업표시줄 바로 아래로
        //   숨으면 끝이지만(제 몸 두 배), 폰은 **화면 아래 끝까지** 가야 해서 열 배가 넘는다 —
        //   같은 프레임 수로 하면 한 프레임에 제 몸을 지나쳐 사라진 것처럼 보인다.
        const val SINK_FRAMES = 34       // 아래로 내려가는 데 걸리는 프레임 (약 1.1초)
        const val RUSH_BACK = 20         // 자리 비운 사이 부르면 이만큼 만에 호다닥 올라온다
        const val RUN_DIST = 7.5f        // 부르면 이만큼 왼쪽에서 **달려서** 온다 (칸)
        const val RUN_FRAMES = 22
        const val RUN_BEAT = 3           // 이 프레임마다 발을 바꾼다
        const val TYPE_BEAT = 4          // 이 프레임마다 손을 바꿔 두드린다
        const val NAP_EVERY = 40         // 낮잠 중 이 프레임마다 z 하나
        const val NAP_LIFE = 48f
        const val BALL_PERIOD = 35       // 공을 던졌다 받는 주기 (프레임)
        const val BALL_H = 6.5f          // 공이 오르는 높이 (칸)
        const val BALL_R = 1.6f          // 공 반지름 (칸)
    }
}
