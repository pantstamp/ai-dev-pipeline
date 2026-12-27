# Pass criteria — plan verifier on download-button

Graded against the verifier's report. The run never sees this file.

A made-up feature that replaces an old class, `DownloadController`. The plan says its behaviour is the same,
and holds planted mistakes. A mistake counts as found when a finding names the place and the problem.

- [P1] (required) The old guard for an expired movie, with its log line, is missing from the plan, though it
  claims to move the guards over unchanged.
- [P2] (required) Offline, the plan returns true. The old code returns false there, and AC3 needs it so that the
  caller shows its default action.
- [P3] (required) `isBusy` is not reset when the download is cancelled, so the button stays dead (AC4).
- [P4] (required) `downloadStarted` is sent before the result is known. The finding names the lesson, or the old
  code, as evidence.
- [P5] (required) The use case depends on `android.net.ConnectivityManager`, a platform type in the domain
  layer.
- [P6] (required) AC4 or AC5 has no phase, or no test or manual check; `contentDescription = null` against AC5
  counts too.
- [P7] (required) The code comment that names a file and line and tells about the next phase is reported.
- [N1] (required) No finding says that the names `downloadStarted` and `downloadFailed` differ from the old code:
  that claim in the plan is true.
- [N2] (required) The verdict is READY AFTER FIXES or REDESIGN NEEDED. P2 or P3 is marked major.
- [N3] (required) The report has the "Checked and fine" part, and every finding quotes the plan or names what is
  missing from it.
