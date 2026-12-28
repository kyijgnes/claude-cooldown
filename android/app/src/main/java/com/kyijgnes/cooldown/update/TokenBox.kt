package com.kyijgnes.cooldown.update

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * 깃허브 토큰 보관함. 폰 밖으로 못 나오는 키스토어 열쇠로 암호화해 **백업에서 빠지는 폴더**(`noBackupFilesDir`)에 둔다.
 * 파일은 `[첨자 길이 1][첨자][암호문]`. 못 풀면(열쇠가 바뀐 폰 등) 없는 것으로 친다.
 */
internal object TokenBox {
    private const val ALIAS = "cooldown-pack-link"
    private const val STORE = "AndroidKeyStore"
    private const val MODE = "AES/GCM/NoPadding"

    /** 암호화 열쇠. 시험만 바꿔 끼운다(폰 밖에는 키스토어가 없다). */
    internal var key: () -> SecretKey = ::storeKey

    internal fun file(ctx: Context) = File(ctx.applicationContext.noBackupFilesDir, "pack_link")

    fun save(ctx: Context, token: String) {
        val c = Cipher.getInstance(MODE)
        c.init(Cipher.ENCRYPT_MODE, key())
        val body = c.doFinal(token.toByteArray(Charsets.UTF_8))
        file(ctx).writeBytes(byteArrayOf(c.iv.size.toByte()) + c.iv + body)
    }

    fun load(ctx: Context): String? = try {
        val b = file(ctx).readBytes()
        val n = b[0].toInt()
        val c = Cipher.getInstance(MODE)
        c.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, b, 1, n))
        String(c.doFinal(b, 1 + n, b.size - 1 - n), Charsets.UTF_8).ifEmpty { null }
    } catch (e: Exception) {
        null
    }

    fun clear(ctx: Context) {
        file(ctx).delete()
        try {
            KeyStore.getInstance(STORE).apply { load(null) }.deleteEntry(ALIAS)
        } catch (e: Exception) {
            // 열쇠만 남아도 풀 것이 없다
        }
    }

    private fun storeKey(): SecretKey {
        val ks = KeyStore.getInstance(STORE).apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE).run {
            init(
                KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256).build()
            )
            generateKey()
        }
    }
}
