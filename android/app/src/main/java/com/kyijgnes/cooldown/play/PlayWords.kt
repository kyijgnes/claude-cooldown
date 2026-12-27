package com.kyijgnes.cooldown.play

/**
 * 놀이 규칙의 낱말과 숫자. PC `pc/cooldown_play.py` 맨 위의 표를 그대로 옮긴 것이다(초 단위).
 *
 * ★ 여기 값은 `play_cases.json` 의 「낱말」 과 같아야 한다(`PlayRulesTest` 가 대조한다). PC 를 고치면 같이 고친다.
 * 코드가 아는 낱말은 일반 낱말뿐이다. 물건·차림 이름과 그림은 전부 팩이 정한다.
 */
object PlayWords {
    // ---------------------------------------------------------------- 물건의 성질
    const val FOOD = "먹을 것"
    const val HOLD = "쥐는 것"
    const val WEAR = "입는 것"
    const val RIDE = "탈 것"
    const val HIDE = "숨을 곳"
    const val SIT = "앉을 곳"
    const val WETS = "젖게 하는 것"
    const val COVER = "가리는 것"
    const val FLOAT = "뜨는 것"
    const val GROW = "자라는 것"
    const val THINK = "생각거리"
    const val HEAVY = "무거운 것"
    const val LOVES_WET = "젖어도 좋음"
    const val SELF = "제 몸을 먹음"
    val PROPS = listOf(FOOD, HOLD, WEAR, RIDE, HIDE, SIT, WETS, COVER, FLOAT, GROW, THINK, HEAVY, LOVES_WET, SELF)

    // ---------------------------------------------------------------- 한 일
    const val GIVE = "줌"
    const val MOUNT = "올라탐"
    const val PUT = "놓임"
    const val OVERHEAD = "머리 위에 듦"
    const val HIGH = "높이 있음"
    const val THROWN = "던져짐"
    const val DROP = "떨어뜨림"
    const val FLING = "날림"
    const val PRESS = "누름"
    const val SHAKE = "흔듦"
    const val MIX = "물건끼리"
    const val RAIN = "비 시작"
    const val DRY = "비 그침"
    const val DUE = "때 됨"
    const val STRIP = "벗김"
    val KINDS = listOf(GIVE, MOUNT, PUT, OVERHEAD, HIGH, THROWN, DROP, FLING, PRESS, SHAKE, MIX, RAIN, DRY, DUE, STRIP)

    // ---------------------------------------------------------------- 길
    const val STAY = "제자리"
    const val TO = "물건 쪽"
    const val PACE = "오가기"
    const val AWAY = "물건 반대"
    const val LIFT = "들림"
    const val GLIDE = "천천히 내려옴"
    const val DRIFT = "떠다님"
    const val VANISH = "숨김"
    val PATHS = listOf(STAY, TO, PACE, AWAY, LIFT, GLIDE, DRIFT, VANISH)

    // ---------------------------------------------------------------- 자리 (폰에서 무엇을 뜻하는지는 설계 7.1)
    const val IN_BAR = "바 안"
    const val FLOOR = "바닥"
    const val AIR = "공중"
    const val ABOVE = "높은 곳"
    const val INSIDE = "속"
    const val RIGHT_END = "오른쪽 끝"
    const val LEFT_END = "왼쪽 끝"
    val SPOTS = listOf(IN_BAR, FLOOR, AIR, ABOVE, INSIDE, RIGHT_END, LEFT_END)

    val MOODS = listOf("여유", "보통", "허둥", "잠", "오류")
    val FXS = listOf("", "물방울", "물 튐", "그림자", "반짝")
    val LAYERS = listOf("", "앞", "뒤", "손", "숨김")     // 빈 값이면 그리는 차례를 그대로 둔다

    // ---------------------------------------------------------------- 물건 바꿈 (`ThingOp.op`)
    const val GONE = "없앰"
    const val BACK = "돌려놓음"
    const val SAME = "그대로"
    const val SWAP = "바꿈"
    const val TAKE = "쥠"
    const val LAY = "내려놓음"
    const val FETCH = "가져옴"
    const val TO_CLOSET = "옷장으로"
    /** 팩의 조합이 적을 수 있는 것. */
    val COMBO_OPS = listOf(GONE, BACK, SAME, TAKE, SWAP)

    /** 구실에 그림이 없을 때 대신 트는 원래 동작. 여기 있는 이름은 어느 팩에서나 그림이 나온다. */
    val ROLE_MOTION = mapOf(
        "먹음" to "먹기", "거절" to "짜증", "갸웃" to "갸웃", "쳐다봄" to "쳐다보기", "쥐고 놂" to "딴짓",
        "입음" to "빙글", "벗음" to "깡충", "탐" to "앉기", "내림" to "점프", "숨음" to "서기", "나옴" to "점프",
        "앉음" to "앉기", "생각" to "갸웃", "깨달음" to "놀람", "버둥" to "허우적", "숨 고름" to "헉헉",
        "올려다봄" to "쳐다보기", "조름" to "깡충", "토라짐" to "화남", "허겁지겁" to "허둥", "가림" to "서기",
        "비 반김" to "축하", "뜸" to "서기", "내려앉음" to "점프", "제 몸 먹음" to "먹기", "파먹음" to "먹기", "다음 서기" to "서기",
    )
    const val BITE = "파먹음"          // 제 몸을 먹는 차림을 누를 때마다 트는 구실
    const val EATEN = "먹음"           // 다 파먹은 차림 단계. 그 앞은 "1", "2" …
    val SHY = listOf("쳐다봄", "갸웃", "거절")   // 받침 반응 셋 (되풀이할수록 뒤로)

    /** 걸음 길이의 바탕값(초). 무대는 그림 한 바퀴의 정수 배로 맞춘다. */
    val SECS = mapOf(
        "먹음" to 3.4, "거절" to 1.6, "갸웃" to 1.8, "쳐다봄" to 2.0, "쥐고 놂" to 6.0, "입음" to 2.4, "벗음" to 1.4,
        "탐" to 12.0, "내림" to 1.6, "나옴" to 1.4, "앉음" to 14.0, "생각" to 3.6, "깨달음" to 1.8, "버둥" to 4.0,
        "숨 고름" to 2.6, "올려다봄" to 3.0, "토라짐" to 2.6, "허겁지겁" to 4.0, "가림" to 4.0, "비 반김" to 4.0,
        "뜸" to 5.0, "내려앉음" to 1.6, "파먹음" to 1.2, "걷기" to 6.0, "뛰기" to 6.0, "깸" to 1.2,
    )

    // ---------------------------------------------------------------- 숫자
    /** PC `TUNE` (초). `SPAWN_CLEAR`(px)만 폰에서 안 쓰고 이름을 맞춰 둔다. */
    object Tune {
        const val SPAWN_FIRST = 600.0
        val SPAWN_EVERY = 1200.0 to 2400.0
        const val SPAWN_STAY = 120.0
        val SPAWN_AFTER_PLAY = 120.0 to 300.0
        const val SPAWN_BONUS = 2
        const val SPAWN_MIX = 0.6
        const val SPAWN_FADE = 0.6
        const val SPAWN_CLEAR = 150
        const val THINGS_MAX = 3
        const val PLAY_LEAVE = 6.0
        const val WARDROBE_P = 0.2
        const val WARDROBE_GAP = 600.0
        const val WARDROBE_WAIT = 8.0
        const val WARDROBE_OPEN = 10.0
        const val WET = 40.0
        const val FULL_MAX = 3
        const val FULL_STEP = 180.0
        const val MEMORY = 8
        const val FORGET = 300.0
        const val GRUDGE = 120.0
        const val TEASE = 12.0
        const val STRIP_HOLD = 1.2
        val STRIP_AFTER = 300.0 to 600.0
        const val STRIP_SOON = 60.0

        /** PC 와 대조할 때 쓰는 표. */
        val all: Map<String, Any> = mapOf(
            "SPAWN_FIRST" to SPAWN_FIRST, "SPAWN_EVERY" to SPAWN_EVERY, "SPAWN_STAY" to SPAWN_STAY,
            "SPAWN_AFTER_PLAY" to SPAWN_AFTER_PLAY, "SPAWN_BONUS" to SPAWN_BONUS, "SPAWN_MIX" to SPAWN_MIX,
            "SPAWN_FADE" to SPAWN_FADE, "SPAWN_CLEAR" to SPAWN_CLEAR, "THINGS_MAX" to THINGS_MAX,
            "PLAY_LEAVE" to PLAY_LEAVE, "WARDROBE_P" to WARDROBE_P, "WARDROBE_GAP" to WARDROBE_GAP,
            "WARDROBE_WAIT" to WARDROBE_WAIT, "WARDROBE_OPEN" to WARDROBE_OPEN, "WET" to WET, "FULL_MAX" to FULL_MAX,
            "FULL_STEP" to FULL_STEP, "MEMORY" to MEMORY, "FORGET" to FORGET, "GRUDGE" to GRUDGE, "TEASE" to TEASE,
            "STRIP_HOLD" to STRIP_HOLD, "STRIP_AFTER" to STRIP_AFTER, "STRIP_SOON" to STRIP_SOON,
        )
    }

    /** 폰만의 숫자 (설계 7.4). */
    object Phone {
        const val SCREEN_FIRST = 1.5           // 캐릭터 화면을 열고 첫 물건이 생기기까지 (초)
        const val SCREEN_NEXT = 3.0            // 마당이 비고 다음 물건까지
    }
}
