# ODIA unified desktop renovation

Status: APPROVED
Date: 2026-09-05
Baseline: 4ffbd2f06d7e03e2b53e1c2b8bb5fd7207d85bf3
Mode: Builder
Authorization: The user approved all recommendations and requested implementation through verification.
Platform update: macOS only first; current development, support and CI target is macOS.

## Outcome and boundaries

One PySide6 application handles configuration, device discovery, live detection,
voice or typed commands, object crops, optional Story generation, stopping, and
reconfiguration. Preserve the working local inference pipeline and distributed
commands. The default launch must never enter a TUI. Browser migration is not
selected: the recommended existing-desktop integration was approved.

## Alternatives and decision

- Minimal: embed settings in the existing desktop entry, retaining legacy runtime
  paths. Fastest, but leaves duplicate UI and maintenance paths.
- Selected: consolidate the desktop application and remove superseded TUI and
  Classic paths after transferring relevant behavior checks. Normalize package,
  modules, style, tests, docs and setup commands as one reviewed migration.
- Browser rewrite: would replace Qt display and device interaction, adding media
  transport. Deferred because the user's screen-unification outcome is achieved
  with existing desktop code.

## Architecture and user flow

Launch -> application shell -> settings -> asynchronous device discovery
       -> validated camera / optional microphone / model selection
       -> live runtime -> cooperative stop -> settings or close

- Use Qt settings persistence; persist scalar selections, never live device objects.
  Reconcile saved device identity against fresh discovery; report missing devices.
- Discovery and model operations stay outside the UI event loop. Loading, empty,
  failed and retry states remain visible. Text-only operation needs no microphone.
- Retain detector factories, model catalog, class embedding cache and latest-command
  queue. Keep Qt worker ownership explicit and never destroy a running QThread.
- Stop requests return immediately to the UI. Completion signals/timer state checks
  determine when resources may be replaced. A slow native operation remains visibly
  stopping; do not forcibly terminate threads or declare resources freed early.
- Runtime presents signals and controls; settings/application lifecycle and stylesheet
  move out of the large runtime window. Story selection and output remain intact.
- Standardize application package as `odia`; modules use snake_case, classes
  PascalCase, callable names describe responsibilities. Preserve `odia` and cluster
  commands and update imports, bootstrap references and tests together.

## Correctness and cleanup

- Fix Korean substring collisions: 책상 must not become book; 말고 must not become
  horse. Accept supported object names with grammatical suffixes, resolve overlap,
  preserve input ordering, deduplicate aliases. Reject unsupported negative command
  syntax clearly rather than activating forbidden objects. Rejected commands leave the active target
  selection and pending-command queue unchanged.
- Preserve the simple dictionary parser; no language-model dependency is added.
- Move useful measurements to benchmarks and documented experiments to experiments.
  Delete only superseded runtime paths and obsolete tracked copies; Git retains their
  history. Keep learning material with historical-path notices and current entry links.
- Separate bundled configuration from generated models, settings and recordings.
- Use the existing Black formatter, standard logging and a small automated lint
  check. Retain unittest and run the full suite plus new behavior tests in CI.

## Verification requirements

1. Baseline suite before code changes; record any existing failures separately.
2. New parser cases, unknown objects, negation, ordering and overlap regressions.
3. Settings save/reload, stale device identity, no microphone, no camera, discovery
   errors and repeated refresh; dependency injection avoids hardware requirements.
4. One launch surface; start, stop, reconfigure, restart and close while workers are
   busy; no blocking UI wait and no duplicate device ownership. Failed starts release
   acquired resources and allow retry without restarting the application.
5. Existing camera, detector, voice, crop, Story and distributed tests remain covered.
6. Fresh installation/packaging resources, bootstrap checks, formatting, import/lint,
   tests and documentation-link verification. CI builds distribution artifacts.
7. Render and inspect the real Qt UI. Run available real hardware checks separately
   from fake-input UI tests; report any environment limitations precisely.
8. Record baseline/comparison timings for deterministic parser and fake-frame paths;
   make no real inference performance claim without the same hardware/model evidence.

## Distribution and next steps

Source checkout with uv remains the supported install method. CI builds a wheel and
source archive for verification; signed installers and a public package release are
outside this renovation. Implement in reviewable units, then run a complete diff review
and fix findings. The final report must identify checkout, branch, validation and
commit/push state separately.

## GSTACK REVIEW REPORT

| Review | Runs | Status | Findings |
| --- | --- | --- | --- |
| Engineering | 1 | Implemented and checked | Ownership, resource paths, startup/retry and migration covered by tests and package smoke check. |
| Independent design review | 2 | PASS, 10/10 | Failed-start cleanup/retry and unchanged targets clarified. |
| Independent code review | 1 | Findings fixed | Negative-command gaps, class replay race and OS-specific CI tests corrected; Whisper lifecycle coverage added. |

VERDICT: Approved implementation complete. See [verification](../development/verification.md) for test evidence and hardware limits.
NO UNRESOLVED DECISIONS
