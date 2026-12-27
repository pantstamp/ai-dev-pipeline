# Feature: Download Button

pipeline: v3.0.1

## Overview
Replace the old download button with a new one. It behaves as the old one (`DownloadController`) does today.

## User Stories
- **As a** user, **I want** to download a movie from its details, **so that** I can watch it offline.
- **Acceptance Criteria:**
  - [ ] **AC1** — A click on the button starts the download.
  - [ ] **AC2** — A second click while a download is starting does nothing.
  - [ ] **AC3** — Without a connection, the click starts nothing and the caller shows its default action.
  - [ ] **AC4** — After the user cancels a starting download, the button can be used again.
  - [ ] **AC5** — A screen reader announces the button as "Download movie".

## Out of Scope
Pausing a download.

## Open Questions
None.
