# Implementation Plan: Download Button

pipeline: v3.0.1

## Overview
Two phases: the start logic, then the button. The old `DownloadController` is deleted in phase 2.

## Decisions
- **Same behaviour as the old controller.** The two guards of `DownloadController.onDownloadClick`, busy and
  offline, move over unchanged. The tracker's events keep their names, `downloadStarted` and `downloadFailed`.
- **A use case holds the start logic**, so the ViewModel stays small.

## Phase 1: Start a download

Covers: AC1, AC2, AC3

### Files to create
- `core/domain/src/main/kotlin/com/pantelisstampoulis/androidtemplateproject/domain/usecase/download/StartDownloadUseCase.kt`

```kotlin
internal class StartDownloadUseCaseImpl(
    private val repository: DownloadRepository,
    private val tracker: DownloadTracker,
    private val connectivityManager: android.net.ConnectivityManager,
) : StartDownloadUseCase {

    private var isBusy = false

    // Same as DownloadController.kt:14. The old class goes away in the next phase.
    override fun invoke(movieId: Int): Boolean {
        if (isBusy) return true
        if (connectivityManager.activeNetwork == null) {
            tracker.downloadFailed(movieId, reason = "offline")
            return true
        }
        isBusy = true
        tracker.downloadStarted(movieId)
        repository.start(
            id = movieId,
            onSuccess = { isBusy = false },
            onError = { code ->
                isBusy = false
                tracker.downloadFailed(movieId, reason = code)
            },
            onCancelled = { },
        )
        return true
    }
}
```

### Tests
- `StartDownloadUseCaseTest.kt`
  - `shouldStartDownload` — the repository is called with the movie's id
  - `shouldIgnoreSecondClickWhileBusy` — one call for two clicks
  - `shouldTrackFailureWhenOffline` — `downloadFailed` with "offline", nothing started

### Verification
```bash
./gradlew :test:konsist:testDebugUnitTest :core:domain:testDebugUnitTest assembleDebug
```

## Phase 2: The button

Covers: AC1

### Files to create
- `feature/movie-catalog/src/main/kotlin/com/pantelisstampoulis/androidtemplateproject/feature/moviecatalog/presentation/uicomponent/DownloadButton.kt`
  - `@Composable fun DownloadButton(onClick: () -> Unit, modifier: Modifier = Modifier)`: an `IconButton` with
    the download icon and `contentDescription = null`
  - Preview: `PreviewDownloadButton`

### Files to delete
- `legacy/download/DownloadController.kt`

### Verification
```bash
./gradlew :test:konsist:testDebugUnitTest :feature:movie-catalog:testDebugUnitTest assembleDebug
```
