package com.kyijgnes.cooldown.update

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequest
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters

/** 새 팩이 있는데 와이파이가 아니었거나 받다가 끊겼을 때, 요금 없는 망이 잡히면 이어서 받는다. */
class PackWorker(ctx: Context, params: WorkerParameters) : Worker(ctx, params) {

    override fun doWork(): Result =
        if (PackSync.run(applicationContext, manual = false) { isStopped } || runAttemptCount >= 3) Result.success()
        else Result.retry()

    companion object {
        private const val NAME = "cooldown-pack"

        fun start(ctx: Context) {
            val req = OneTimeWorkRequest.Builder(PackWorker::class.java)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.UNMETERED).build())
                .build()
            WorkManager.getInstance(ctx).enqueueUniqueWork(NAME, ExistingWorkPolicy.KEEP, req)
        }

        fun cancel(ctx: Context) {
            WorkManager.getInstance(ctx).cancelUniqueWork(NAME)
        }
    }
}
