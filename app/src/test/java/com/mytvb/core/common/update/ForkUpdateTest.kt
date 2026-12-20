package com.mytvb.core.common.update

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ForkUpdateTest {
    @Test
    fun metadataAndApkUseTheSameFork() {
        val repo = "https://github.com/Awayuki99/MyTVB"
        assertEquals("$repo/releases/latest/download/version.json", ApkUpdater.VERSION_JSON_URL)
        assertEquals("$repo/raw/main/version.json", ApkUpdater.RAW_VERSION_JSON_URL)
        assertEquals("https://api.github.com/repos/Awayuki99/MyTVB/releases/latest", ApkUpdater.RELEASE_API_URL)

        val release = ApkUpdater.parseVersionJson(
            """{"version":"2.1.40.1","apk":"MyTVB-Speed-Boost-v2.1.40.1.apk"}"""
        )
        assertEquals("2.1.40.1", release.versionName)
        assertEquals("$repo/releases/latest/download/MyTVB-Speed-Boost-v2.1.40.1.apk", release.apkUrl)
    }

    @Test
    fun forkRevisionFollowsBaseAndPrecedesNextUpstreamVersion() {
        assertTrue(ApkUpdater.isRemoteNewer("2.1.40.1", "2.1.40"))
        assertFalse(ApkUpdater.isRemoteNewer("v2.1.40.1", "2.1.40.1"))
        assertFalse(ApkUpdater.isRemoteNewer("2.1.40", "2.1.40.1"))
        assertTrue(ApkUpdater.isRemoteNewer("2.1.41", "2.1.40.1"))
    }
}
