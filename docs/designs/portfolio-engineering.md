# ODIA portfolio engineering

Status: APPROVED
Date: 2026-09-05
Mode: Builder
Baseline: 11d204e
Authorization: User approved all recommendations and requested execution.

## Outcome

Present a maintainable macOS on-device vision and Korean voice application, with
explicit ownership of background work and reproducible evidence for its design.
Build on `unified-desktop.md`: retain PySide6, `uv run detect_obj`, local inference,
optional Story and separately invoked distributed commands.

## Alternatives and decision

- Minimal: remove dead helpers and keep the existing window structure. This leaves
  presentation, Story state and worker ownership coupled.
- Selected: remove superseded diagnostics, consolidate device discovery, compose
  a view, a runtime session and a Story controller, and add reproducible evidence.
  Preserve existing behavior and verify asynchronous shutdown and restart.
- Rewrite: replace Qt or invent a general plugin framework. Deferred because neither
  serves the approved macOS demonstration and both add unproven abstractions.

## Implementation boundaries

1. Remove unused speaker/recording probes and their exclusive assets, tests and
   direct dependencies. Keep active microphone discovery and opening validation.
2. UI construction stores explicit widget references. Runtime session owns camera,
   voice and parser lifecycle. Story controller owns crop selection and generation.
   Shutdown waits cooperatively for all workers without blocking the UI thread.
3. Device discovery has one typed source; Whisper retains audio format validation.
   Keep distinct camera and microphone stop semantics rather than merging by name.
4. Preserve Black; automate import ordering and existing lint in the same local/CI
   checks. Separate notebook dependencies from the ordinary development environment.
5. Keep Story as an optional application extension and distributed execution as an
   experimental advanced path. Document these boundaries and test retained paths.
6. Add measurements with environment, model, input and stage metadata. Compare
   cached/uncached text-class switching and latest/FIFO commands under controlled
   input. Do not mistake fake timings or synthetic images for scene accuracy.
7. Provide a repeatable demo and hardware validation procedure, a captured synthetic
   walkthrough, actual inference evidence where available, and explicit limitations
   for unavailable camera/microphone input. Never fabricate a real-scene recording.

## Verification

- Baseline and final full tests; targeted session, Story and device regressions.
- Formatting, import/lint checks, wheel/sdist build and fresh installed CLI demo.
- Demo: typed target change, pause/resume, stop/reconfigure and no leaked workers.
- Existing failures: missing camera/microphone, model loading failure and closing
  during active inference remain covered; supplement uncovered transitions.
- Benchmark outputs include warmup, repetitions and hardware/software context.
- Independent design and final diff review; main push and remote CI verification.

## Portfolio deliverables

- Architecture and contribution rules aligned with actual code.
- Cleanup ledger giving reasons and retained consumers, not deletion counts.
- Reproducible evaluation commands, recorded results and interpretation limits.
- README links to a short demo, engineering decisions and evidence.

## Independent review and resolved contracts

Initial independent review: 8/10; all six concerns are included below.
The window emits overall shutdown only after RuntimeSession.closed and
StoryController.busy == false. Worker completion remains busy until the queued
finished callback is handled. Late commands/frames are ignored after stop.
Story freezes crop and instruction recording while generation reads the manifest;
local target changes remain available. This guarantees consistent generation input.
Constructor errors release parser state before propagating to the settings screen.

Benchmark comparisons use identical ordered classes and synchronize accelerator
work. Cache construction and text encoder initialization are reported separately.
Queue experiments report superseded commands and final convergence; they do not
claim that dropping work is faster execution of equivalent FIFO semantics.

Artifacts: `docs/development/portfolio.md`, `docs/development/cleanup.md`,
`docs/evidence/portfolio-benchmark.json`, `docs/assets/demo-walkthrough.gif`,
`docs/evidence/demo-walkthrough.json`. Physical camera/voice results are recorded
separately from synthetic playback; a hardware checklist is not completion evidence.
