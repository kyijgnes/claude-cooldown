package com.kyijgnes.cooldown.work

import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequest
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import com.kyijgnes.cooldown.PetRefresh
import com.kyijgnes.cooldown.widget.WidgetClaudi

/**
 * 홈 위젯의 캐릭터를 눌렀을 때의 새로고침. 방송을 받은 자리에서는 20초를 못 기다려(시스템이 끊는다) 여기서 한다.
 * 위젯은 스스로 못 바뀌므로 도는 고리 → 체크 → 평소를 한 장씩 다시 그린다.
 */
class PetWorker(ctx: Context, params: WorkerParameters) : Worker(ctx, params) {

    override fun doWork(): Result {
        work(applicationContext)
        return Result.success()
    }

    companion object {
        const val NAME = "cooldown-pet"

        internal fun work(ctx: Context) {
            try {
                if (PetRefresh.begin(ctx, PetRefresh.Place.WIDGET)) {
                    WidgetClaudi.redraw(ctx)
                    if (PetRefresh.run(ctx)) {
                        WidgetClaudi.redraw(ctx)
                        Thread.sleep(PetRefresh.DONE_MS + 50)
                    }
                }
            } finally {
                WidgetClaudi.redraw(ctx)   // 고리가 남지 않게. 도중에 앱이 죽어 다시 불려도 여기로 온다
            }
        }

        /** 이미 돌고 있거나 기다리면 또 넣지 않는다. */
        fun start(ctx: Context) {
            WorkManager.getInstance(ctx).enqueueUniqueWork(
                NAME, ExistingWorkPolicy.KEEP, OneTimeWorkRequest.Builder(PetWorker::class.java).build(),
            )
        }
    }
}
