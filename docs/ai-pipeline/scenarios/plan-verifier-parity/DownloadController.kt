package legacy.download

import android.util.Log

class DownloadController(
    private val repository: LegacyDownloadRepository,
    private val tracker: LegacyDownloadTracker,
    private val network: LegacyNetworkInfo,
) {
    private var isBusy = false

    /** Returns true when the click was handled, false when the caller should show its default action. */
    fun onDownloadClick(movie: LegacyMovie): Boolean {
        if (movie.isExpired) {
            Log.w(TAG, "click on expired movie ${movie.id}")
            return false
        }
        if (isBusy) return true
        if (!network.isConnected()) {
            tracker.downloadFailed(movie.id, reason = "offline")
            return false
        }
        isBusy = true
        repository.start(
            id = movie.id,
            onSuccess = {
                isBusy = false
                tracker.downloadStarted(movie.id)
            },
            onError = { code ->
                isBusy = false
                tracker.downloadFailed(movie.id, reason = code)
            },
            onCancelled = { isBusy = false },
        )
        return true
    }

    private companion object {
        const val TAG = "DownloadController"
    }
}
