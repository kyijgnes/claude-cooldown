package com.kyijgnes.cooldown.work

import android.content.Context
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequest
import androidx.work.PeriodicWorkRequest
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import com.kyijgnes.cooldown.Refresher
import java.util.concurrent.TimeUnit

/**
 * 15분마다 클로드 앱 위젯의 값을 읽는다 (WorkManager 의 최소 주기).
 *
 * 더 자주 물을 이유가 없다 — 퍼센트는 **클로드를 실제로 쓸 때만** 변하고,
 * 초기화는 폰이 스스로 계산한다(Limit.settled). 그래서 15분이어도 화면은 안 틀린다.
 *
 * 네트워크 조건은 걸지 않는다. 폰 안의 위젯을 읽는 일이라 인터넷이 필요 없고, 끊긴 동안에도 돌아야
 * 오래된 값 표시와 초기화 시각 좁히기가 이어진다(새 값 받기는 `ClaudeWidget` 이 연결을 보고 누른다).
 */
class RefreshWorker(ctx: Context, params: WorkerParameters) : Worker(ctx, params) {

    override fun doWork(): Result {
        Refresher.refresh(applicationContext)
        return Result.success()  // 실패해도 다음 주기에 다시 온다 (재시도로 배터리를 쓰지 않는다)
    }

    companion object {
        private const val PERIODIC = "cooldown-refresh"
        private const val ONCE = "cooldown-refresh-once"

        fun schedule(ctx: Context) {
            val req = PeriodicWorkRequest.Builder(
                RefreshWorker::class.java, 15, TimeUnit.MINUTES
            ).build()

            // KEEP 이면 v0.79 까지 네트워크 조건을 달고 예약된 것이 그대로 남는다
            WorkManager.getInstance(ctx)
                .enqueueUniquePeriodicWork(PERIODIC, ExistingPeriodicWorkPolicy.UPDATE, req)
        }

        /** 지금 한 번 (앱을 열었을 때·초기화 시각이 됐을 때). */
        fun once(ctx: Context) {
            val req = OneTimeWorkRequest.Builder(RefreshWorker::class.java)
                .build()
            WorkManager.getInstance(ctx)
                .enqueueUniqueWork(ONCE, ExistingWorkPolicy.REPLACE, req)
        }
    }
}
