# ElliottWaver - Engineering Handover

## SLOBODA-FT-02B.1 R3 — Native Tk test isolation

Run `FT02B1-R3.AyHgMI` on `feature/ft-02b1-intelligent-csv-import`, [draft PR #18](https://github.com/zoran-jpg/ElliottWaver/pull/18). Main `951aa76ca627a758ff411af82e62ebc3ae02f45a`, R1 `0b18d8abfad5457d92da26d47b8f5c410131efc1`. No merge. R1 visual PO acceptance remains separate.

- Preserved and reviewed both unstaged test files from R2 run `FT02B1-R2.H8bgMA`. The R3 delta against R1 is limited to this handover, `tests/unit/interfaces/test_chart_tk.py` and `tests/unit/interfaces/test_desktop_tk.py`. Product code, CSV rules, dependencies, CI and protected tests are unchanged.
- R2 observed a surviving chart root, two widgets, a font and three variables before the next test. Desktop write callbacks also survived window destruction. Tcl aborted while a CSV worker was collecting garbage on Linux. Each native test now owns a fresh root. The fixture checks the main thread and default root, avoids destroying an already closed window, collects cycles on the owning thread and checks pending timers. The desktop context removes write traces on its three time variables. The test harness manages this cleanup. Product teardown in a longer-lived process remains a separate review question.
- R3 replaces the redundant import alias (PLC0414) with a module import and explicit fixture binding. The decorator declares the pytest name `native_root`. No lint exclusions, retries or conditional skips. Compared ordered AST dumps of every assert in top-level test functions by name against R1 and the saved R2 copies. Chart 52 functions / 149 assertions, desktop 67 / 296, all identical.
- Linux, Python 3.12.14, Tcl 9.0.4. Both original failures passed individually (`test_native_long_prices_recover_after_narrow_resize`, `test_native_preserves_edits_cancel_and_newer_selection`). Instrumented pytest with --setup-show passed seven cases in repository order (labels, long prices, dialog, four CSVs, preview/start, edits/cancel, invalid folder). Seven fixture setups and teardowns. All roots were created and destroyed on MainThread. No root bindings or pending after callbacks at destruction. Weak references and GC snapshots between cases and at suite exit showed zero surviving roots, widgets, fonts, variables or traces and no default root.
- Local gates: python -m ruff check ., python -m ruff format --check . (151 files), python -m mypy src tests (150 files) and python -m pytest -x passed. 711 tests passed in 334.08 s, no skips or xfails, 93.04% coverage.
- [R1 Windows job](https://github.com/zoran-jpg/ElliottWaver/actions/runs/49579350920/job/152678455544) failed reading init.tcl at Tk construction. The Linux probe did not reproduce that error. A passing Windows run would demonstrate execution on that runner without establishing causality. Verify the four post-push checks against the exact PR head in the ATLAS report.
- OPT-FT02B1-001 for FT-02B.3: consider reusing main-thread teardown and checking for retained callbacks across native tests. No follow-up implementation here.

## SLOBODA-FT-02B.1 R1 — Intelligent CSV import

Run `FT02B1.SEfs2A` on `feature/ft-02b1-intelligent-csv-import` from main `951aa76ca627a758ff411af82e62ebc3ae02f45a` (CI 49429550377). Draft for review. No merge authorized.

- The folder picker checks direct local CSV children without recursion. Each file must describe one symbol and timeframe. The shared provider logic requires exactly one source per 5m, 15m, 1h and 4h for the same symbol. Ambiguity blocks analysis. Single-file and explicit four-file selection remain available.
- The immutable preview reports nominal overlap segments, preserving gaps. The suggested start includes the opening of the slower candles covering the first common instant. End and as_of default to the final nominal interval end. These editable suggestions never establish availability. Manual edits survive reselection. Analysis still requires an explicit action and uses the existing factory, controller and causal filtering.
- File work runs off the Tk thread. Generation checks discard superseded previews. The worker verifies directory membership and file identities, sizes, timestamps and SHA-256 digests around factory construction. Changed sources require a new preview. Same-folder links and junctions are rejected for CSV inputs. No source writes.
- Linux with Tk, Python 3.12.14. Ruff check and format (151 files), mypy (150 files) and pytest -x passed. 711 tests in 213.30 s with 93.04% combined coverage. Native tests exercise the real widgets with the chooser return value supplied by the harness. Synthetic screenshots cover the preview, edited cutoff, analysis and duplicate 5m files. The two valid previews took 64.7 and 61.5 ms including polling for four 30-row files. Larger folders and storage devices may differ. No Windows visual inspection. Check the draft head for Ubuntu and Windows jobs.

## SLOBODA-FT-02A R3 — Time ticks and narrow charts

Run `FT02A-R3.EY9YBJ` on `feature/ft-02a-visual-readability`, draft PR #17. Main baseline `26492a6cdf3cf68100de60529970001e6c07b0b3`, R2 parent `b602a84e1888f27fb61aa60a005026ec9d424f28`. No merge authorized.

- REV-01 uses each candle primitive's UTC timestamp and wick center for the tick and text anchor. Outer labels extend inward and intermediate labels are centered. The planner reduces the number of labels until measured rectangles fit. Native tests compare marks, text positions and wicks across resize, zoom, pan and reset.
- REV-02 keeps the measured price gutter check in the render planner. Only the dedicated insufficient-space subclass of ValueError clears the view and defers drawing until the next Configure event. Other validation errors propagate. Tests cover a 123 px boundary with enlarged text metrics and a long-price native resize from 942 to 120 px and back. Fibonacci formatting, contracts, domain logic and causality are unchanged.
- Linux with Tk and Python 3.12.14 passed Ruff lint, format (151 files), mypy (150 files) and `python -m pytest -x` (700 passed in 200.33 s, 92.81% coverage). See the exact PR head for Windows and Ubuntu quality and wheel smoke checks.
- Four synthetic CSVs at the R2 cutoff yielded 4, 5 and 6 ticks per panel at 900×640, 1280×720 and 1920×1080 respectively. All 60 marks matched wick centers exactly. No measured text collisions or clipping. R2/R3 PNG pairs cover the first two sizes. Full HD is geometry-only on the 1364×1024 display. Independent review and PO acceptance remain pending.

## SLOBODA-FT-02A R2 — Visual readability

Run `FT02A-R2.mD4ioC` on `feature/ft-02a-visual-readability` from main `26492a6cdf3cf68100de60529970001e6c07b0b3` (CI 49389557400). Draft for independent review. No merge authorized.

- VIS-01/09 reserve separate axes and status space. Measured overlay boxes try nearby positions within the plot in deterministic order. Scenarios take precedence, followed by ranked waves, Fibonacci, patterns and optional support/resistance labels. Occupied positions can suppress lower-priority text. Anchors, analysis data and contracts remain unchanged.
- VIS-02 samples up to six chronological UTC labels to fit the visible width. VIS-07 derives Decimal precision and gutter width from visible ticks. R2 restores the original two decimal places on Fibonacci overlays after R1 displayed 104 instead of 104.00. The existing assertion remains unchanged. VIS-08 wraps the complete pattern status above the plot when enabled.
- Four synthetic CSVs with a 2026-01-06 00:00 UTC cutoff produced 16/12/4 overlapping text pairs and 7/3/3 clipped texts on the baseline at 900×640, 1280×720 and 1920×1080. All six counts were zero on R2. The external evidence includes paired screenshots at the first two sizes. Full HD was measured using Tk geometry only on a 1364×1024 display. These CSVs yield no Fibonacci projection. A separate render-model fixture verifies FIB 0.618 @ 104.00.
- Linux, Python 3.12.14 with Tk. Ruff lint and formatting passed (151 files), mypy passed (150 files), and `python -m pytest -x` passed 696 tests in 208.00 s with 92.71% coverage. Tests include dense native layouts, resizing, zoom, pan, reset, toggles, price extremes and causality. Ten four-chart navigation cycles had stable reset item counts and a median of 12.8 ms. Long-term memory use and native Full HD inspection remain open. Dense labels may obscure candle details.
- Check the draft PR head for Ubuntu and Windows quality and wheel smoke results. ATLAS review and PO acceptance remain pending.

## SLOBODA-FT-01 R2 — Tk geometry regression on Windows

Starting point `cf5643e641a510812240131d8647509faea502ff` on `feature/ft-01-four-chart-cockpit`, draft PR #16. No merge authorized.

- The reported Windows failure compared two 1-pixel widths after idle processing only. In a Linux Tk probe the unmapped 5m view was 1 pixel wide. Configure events yielded 572 × 272 at a window size of 1180 × 812 and 432 × 186 at 900 × 640. Linux processed these events during idle processing, so the Windows failure was not reproduced locally.
- The test now waits for mapped, laid-out canvases via Map and Configure events with a five-second failure deadline per measurement. It requires all four charts to shrink strictly and rejects placeholder dimensions. The cutoff and missing-data assertions remain intact. No product, dependency or workflow changes.
- Python 3.12.14 on Linux with Tk passed Ruff lint, formatting (151 files), mypy (150 files) and `python -m pytest -x` (685 passed in 202.72 s, 92.43% combined coverage). The R1 screenshot still covers the unchanged product. See the exact R2 head checks on PR #16 for the Windows result.

## SLOBODA-FT-01 R1 — Four-chart cockpit (2026-12-14)

Baseline `44d7628b4006281e75eb8bc9802b5d3b55be7aa4` on `main`. Work branch `feature/ft-01-four-chart-cockpit`. The PO authorized a draft PR only. No merge.

- The desktop maps the immutable chart payload by timeframe into independent 5m, 15m, 1h and 4h views. Missing frames clear their view. Other single-file intervals use the first panel with the actual interval displayed.
- For four files, select one CSV per interval with a shared symbol and overlapping data. Enter explicit ISO 8601 UTC values for Von, Bis and as_of. The existing multi-CSV factory builds one request on the worker. Queue polling applies results on the Tk thread. Single-file analysis still accepts an optional cutoff.
- Local Linux checks with Python 3.12 passed. `python -m ruff check .`, `python -m ruff format --check .` (151 files), `python -m mypy src tests` (150 files) and `python -m pytest -x` (685 passed in 213.90 s, 92.43% combined statement and branch coverage). Tests include shuffled and missing frames, viewport isolation, resizing, cutoff filtering, invalid UTC inputs and existing causality checks.
- Visual check on the Cloud desktop at 1180 × 812 used four synthetic DEMO CSVs, 30 bars each, from 2026-01-01T00:00:00Z through 2026-01-06T00:00:00Z with cutoff at the end. The application returned partial results at confluence and displayed no forecast or projections. Verified empty panels, four charts, independent 5m zoom and 4h overlay toggles. Dense overlays can obscure individual labels. Screenshot cockpit.jpg SHA-256 `aea1575f02b96b2a21e16d3a246af391ebce5bf7b684d584b609c0302f4a8ba6` is delivered separately.
- At commit preparation the remote CI and PO review are pending. Use the draft PR checks on the exact commit for remote evidence.

## GOV-EP17-001 – PO decision and integration preparation (2026-12-13)

PO approved model A: explicit package-scoped bundled approvals, conditional pre-approved merges only for eligible test/documentation-only packages. Product and governance merges require separate approval. This package synchronizes the five named governance documents; no product, test, CI or roadmap change. The new rule takes effect only after separately approved integration and applicable quality/CI validation. Evidence for this delta is recorded separately; no new test or CI result is asserted here. Historical approvals remain unchanged.

## EP17 integration and closure conditions (81941/81942, 2026-12-13)

EP16 closed with the PO decision on 2026-12-12 following documentation PR #11.
EP17 test integration passed on main. Chapter 01 remains at 7/8 until the documentation is integrated, its applicable CI passes and the PO confirms closure. At that point it becomes 8/8 without a status-only commit. This counts packages in Chapter 01 only.

- [PR #12](https://github.com/zoran-jpg/ElliottWaver/pull/12) merged as `4f4ab70e0834172b6313623f4952cab64637935d`. Parents in order: `7bc2d52b77ea4dff82b37b98b7a30f6376048d58` and `7e15a5775cd3c0fe559788f792107d3e9d94a6e8`.
- Merge and feature tree: `dc3f36a6d100fa5f6131d28279d714a6764be891`. Feature branch retained. Three test files changed, 775 insertions. Production code unchanged.
- [PR CI](https://github.com/zoran-jpg/ElliottWaver/actions/runs/49042163728) and [main CI](https://github.com/zoran-jpg/ElliottWaver/actions/runs/49042959882) each passed 4/4 jobs (quality and wheel-smoke on Ubuntu and Windows, Python 3.12).
- Isolated Windows run 81938-A passed 658/658 tests including 27 EP17 cases, with 92.44% combined coverage. Ruff format/check and MyPy passed. Local verification 81938-B matched all three candidates.
- Local main fast-forward verified 18 protected hashes and three candidate hashes. The 21 existing untracked status entries were preserved.

81938 evidence ZIP SHA256: `a8f82c82b3521ec259dd2ee86ac037089ba55e17c1137ad3e0cd6f86b37fd305`.
The archive manifest matched all nine members. Coverage totals were 4489/4772 lines and 1096/1270 branches. All 104 import entries pointed into the isolated checkout.

Evidence covers the tested fixed-as-of application, bootstrap and desktop paths. SV15 and SV16 were accepted within that scope. Performance evidence concerns the test harness. Real-market data validation (RMDV), economic validation and universal look-ahead safety remain unproven. Keep RKB V1.6 and research hypotheses. EW-VIS-001 retains VIS-01 through VIS-06.

Open UI work in order: overlapping labels, clipped time axis, chart area, result text visibility, swing density and zone shading. No new indicator or cockpit implementation is part of this package.

## Historical EP16 snapshot

Paket: EP16-81927
Status: CODE-ABNAHME UND LOKALE SYNCHRONISATION PASS; FORMALER DOKUMENTATIONSABSCHLUSS AUSSTEHEND
Datum: 2026-12-12
Accepted code baseline: main / 8ecf6dccc4ada7b7daaa948f873db5f6fcd222ff

## EP16 Post-Merge Acceptance and Local Synchronisation (81925/81926)

- EP16 code acceptance: local technical and visual acceptance complete; PR #10 merged on 2026-12-12 at 16:48:16 UTC under PO approval 81925.
- Accepted code baseline (not a future documentation commit): main `8ecf6dccc4ada7b7daaa948f873db5f6fcd222ff`; tree `6be296cb50f16411beabd719e9d230f1dbf3af20`, identical to feature `6446540a642cf515cc21afc994230114cd13c83d`. First parent `fd0cc4cc1e106f1f5fdf964ca8f386d1447574b0`; second parent the accepted feature SHA. Feature branch retained.
- GitHub Actions matrix: PR run [48999314241](https://github.com/zoran-jpg/ElliottWaver/actions/runs/48999314241) 4/4 success; main push run [48999784368](https://github.com/zoran-jpg/ElliottWaver/actions/runs/48999784368) 4/4 success. Both quality and wheel-smoke on Ubuntu/Windows, Python 3.12. These results belong to the accepted code baseline, not to the subsequent documentation delta.
- Local 81922: 637/637 tests, 92.35% coverage, 6/6 gates, 32/32 targeted S/R; 81923: original TM01-TM10, RT01-RT12, visual 3/3 accepted within tested scope; 108/108 isolated geometry comparisons (81921). 81924 governance tests 3/3.
- 81926: PASS_LOCAL_MAIN_SYNC, 9.781 s, local main and origin/main match the accepted main SHA/tree, empty index, no tracked edits before 81927. 194 tracked files, 21 untracked status entries, 212 regular files compared byte-for-byte; 10 worktree registrations retained (9 other registrations). Nested worktree directories checked as entries/registrations, not recursively hashed. Historical protected SHA256 13/13 and practice CSV 5/5 matched before and after; no new baseline.
- EP16 official documentation closure is pending integration and Product Owner review of 81927. This preparation authorizes four documentation files only, no commit/push/PR/merge. Targeted governance test evidence from 81927 must be reviewed separately; no new result is claimed here. The full code gates are retained from 81922 and PR/main CI, not rerun locally for this docs-only preparation per PO 81927. PROJECT_MANIFEST.md requires full quality gates before package completion; reconcile that requirement through separately approved CI for the documentation delta and PO review before formal closure. No permanent governance exception is declared.
- Closure rule for this record: once the exact validated documentation delta is integrated, its applicable CI accepted, and the Product Owner confirms formal closure, EP16 is officially completed without requiring another status-only commit. Until that event, Chapter 01 official progress remains 6/8 (75%); on confirmed closure it becomes 7/8 (87.5%). EP17 remains blocked until closure and separate PO specification/approval. Roadmap V3.0 scope, budgets and sequence unchanged. No system-wide look-ahead or real-market-data validation claim.

### CI job evidence

| Job | PR run job ID | Main run job ID | Result |
|---|---:|---:|---|
| quality (ubuntu-latest, 3.12) | 150711971783 | 150713486627 | success/success |
| quality (windows-latest, 3.12) | 150711972094 | 150713486532 | success/success |
| wheel-smoke (ubuntu-latest, 3.12) | 150711972275 | 150713486150 | success/success |
| wheel-smoke (windows-latest, 3.12) | 150711972129 | 150713486455 | success/success |

- 81926 report: `C:/Users/User/AppData/Local/Temp/SLOBODA-81926-bbbc1a2x/81926_Bericht.txt`; endmark ENDE SLOBODA 81926. The report remains outside the repository.
- 81927 permitted paths: `ELLIOTTWAVER_MASTER_CONTROL.md`, `docs/project/ROADMAP.md`, `docs/project/status/CURRENT_STATUS.md`, `engineering/HANDOVER.md`. No source/test/manifest/metrics/decisions changes. Commit, push, PR and merge require subsequent approval.

---

## Historical EP16-81924 record (superseded by 81925/81926)

Paket: EP16-81924
Status: TECHNISCH UND VISUELL AKZEPTIERT (Git-Integration und Post-Merge-Abnahme ausstehend)
Datum: 2026-12-12
Branch / pre-commit HEAD: feature/ep16-causal-sr-impl-81842 / 6c5ca5ee105eeeaebc4486f367f68d404ec7bcb2

## EP16 Final Acceptance and Git Integration (81924)

- EP16: technically and visually accepted for the verified local scope (81922/81923); GitHub integration, PR CI and post-merge acceptance pending.
- 2026-12-12: 637/637 tests, 92.35% coverage, six local gates PASS; 32/32 targeted S/R cases. Python 3.12.10, pytest 8.4.2. Previous 618/92.22% is historical.
- Original TM01-TM10 and RT01-RT12 accepted within tested scenarios; 108/108 isolated EP15 S/R geometry comparisons; supplemental actual EP15 legacy selection/render limits 1, 3, 5 PASS.
- Historical protection 81844: 13/13 SHA256 matches and 5/5 practice CSV matches before/after 81922. No new baseline.
- Visual regression: 3/3 accepted for the protected EP16_Merge_Praxistest.csv on 2026-12-12. Screenshots corroborate zones; exact contacts and timestamps are from 81923.
- EP17, system-wide look-ahead validation and RMDV real market-data validation remain pending; Roadmap V3.0 scope and order unchanged.
- PO 81924 authorizes exactly two code/test and four documentation paths, local commit/push and PR creation; no merge or EP17. PR CI expected: quality and wheel-smoke, Ubuntu and Windows (4 jobs). No CI success claimed yet.

### Hardening and evidence

- DEF-EP16-REV-001: future contact admission before confirmation; DEF-EP16-REV-002: unknown contact mixed with confirmed geometry. Pending contacts excluded, unknown groups separate, explicit metadata validated, prefix floor cannot create confirmation. Existing legacy geometry and width cap retained.
- 81921 isolated red/green 21/32 -> 32/32; 81922 full project test 637/637, 92.35%, gates 6/6, 38.781 s. First interrupted 81922 run stopped before applying; subsequent full run PASS.
- Validated blob IDs: support_resistance.py `2ea6b272d368b30bd03c4b0ce436b885d0a66e18`; test_support_resistance.py `84e581980759eac7c238586d59e366e1dd2a112f`.
- 81923 read-only supplemental result: PASS_SUPPLEMENTAL_CHECKS; both blobs match before/after; isolated module imports confirmed.
- Protected practice CSV SHA256 `1da7a817fb1cd3d431ff97c8856e922aa9aad2f10c52d65ad7090dc7f445bea0`. UTC 2026-08-01 11:59:59 resistance 108-110, 1 contact, available 10:00; 12:00:00 and 12:00:01 resistance 108-111, 2 contacts, available 12:00; render_count=2 in all three. GUI screenshots reviewed and consistent; exact IDs/contact counts are technical evidence, not directly readable in GUI.
- Reports 81922/81923 and screenshots retained outside repo; do not stage CSVs or reports. Supplemental checks are external, not part of the 637 automated tests.

### Original TM01-TM10 mapping (supersedes historical misnumbering below)

| ID (original 81841) | Verified evidence / bounded PASS |
|---|---|
| TM01 Legacy compatibility | 81923 actual EP15 selection/render, limits 1/3/5; RT10 legacy geometry and chart fallback |
| TM02 before/exact/after availability | S/R merge boundary regression; desktop productive CSV 108-110 then 108-111; unknown/pending hidden |
| TM03 maximum_candles / prefix | test_analysis causal pipeline and no-tail floor; test_chart_contract lower-bound parametrization; RT08 |
| TM04 historical pivot replacement | 81923 C11 adapter scenario through S/R: old resistance 13 removed, 14 and support 6 added; 7/12 retained; RT06 |
| TM05 merge width cap | RT12 exact separate intervals 95-100 and 96-103 |
| TM06 ranking/recency/proximity | 81923 separate touches, recency, proximity, future reference and temporal eligibility PASS |
| TM07 productive chart contract | test_chart_contract causal swing/floor; desktop CSV -> contract -> render |
| TM08 fixed as_of future extension | RT09 full S/R snapshot; desktop visible-zone snapshot invariant |
| TM09 EP15 golden master | 108/108 isolated geometry comparisons (81921); actual legacy selection/render 81923 |
| TM10 error contracts and UTC | RT07/08/11, missing metadata desktop case, as_of/UTC/floor validation |

### Integration boundary

- Six paths relative to pre-commit HEAD: two validated Python files plus four operational docs. Cumulative PR allowlist remains 14 paths against EP15 main. Protected files, legacy worktrees and other untracked entries excluded. No extra cost, no merge, no EP17. Documentation reflects pre-commit state; actual SHA/push and PR/CI evidence must follow.

---

## Historical EP16-DP record (2026-11-29; superseded by 81924)

Paket: EP16-DP
Status: TECHNISCH AKZEPTIERT (visuelle Endabnahme und Git-Integration ausstehend)
Datum: 2026-11-29
Branch / HEAD: feature/ep16-causal-sr-impl-81842 / fd0cc4cc1e106f1f5fdf964ca8f386d1447574b0

## EP16 Dokumentation und Final Preflight

- Endmarkierung geprueft: ENDE-EP16-DP-81854.
- EP15 ist offiziell abgeschlossen.
- EP16 ist technisch akzeptiert.
- EP16 visuelle Endabnahme und Git-Integration sind ausstehend.
- Akzeptierte EP16-Qualitaetsbasis bleibt unveraendert: 618 Tests, 92.22% Coverage, 6/6 Gates PASS.

### Integritaet und Hash-Nachweise

- Original-Set aus 81844 erneut geprueft: 13/13 Soll/Ist/MATCH.
- EP14-/EP15-CSV gegen 81838: MATCH/MATCH.
- EP16 Merge CSV (Repository-Pfad):
	- `engineering/testdata/EP16_Merge_Praxistest.csv`
	- SHA256 `1da7a817fb1cd3d431ff97c8856e922aa9aad2f10c52d65ad7090dc7f445bea0` (MATCH).
- EP16 CSV separat gehasht und ausgeschlossen:
	- `engineering/testdata/EP16_Praxistest.csv`
	- SHA256 `baf0e4cad43e9a3a78a222a8ca3e351aa23df14b2fafa935e81d897eb97d32a4`
	- nur dokumentiert, nicht Teil des 81838-Doppelchecks.

### TM01-TM10 Zuordnung und Assertions

Historische Zuordnung aus 81841/81844 (abweichende Nummerierung; durch Originalmatrix 81924 oben ersetzt):
- TM01 Zeitmodell/available_at-Ableitung:
	- `tests/unit/application/test_support_resistance.py#L191`
- TM02 Prefix-Lower-Bound:
	- `tests/unit/application/test_support_resistance.py#L250`
- TM03 as_of-Vertrag bei Temporal-Semantik:
	- `tests/unit/application/test_support_resistance.py#L302`
- TM04 Future-Pivot-Ausschluss:
	- `tests/unit/application/test_support_resistance.py#L413`
- TM05 Merge-IDs/Touches/Bounds/Zeit:
	- `tests/unit/application/test_support_resistance.py#L434`
- TM06 Ranking ohne Future-Preis-Leak:
	- `tests/unit/interfaces/test_chart_tk.py#L680`
- TM07 Unknown-Verfuegbarkeit ohne Rueckdatierung:
	- `tests/unit/application/test_support_resistance.py#L383`
- TM08 Contract-Wiring available_at/effective_as_of:
	- `tests/unit/application/test_chart_contract.py#L733`
	- `tests/unit/application/test_chart_contract.py#L1026`
- TM09 Causal Visibility Gate (hide until available/unknown):
	- `tests/unit/interfaces/test_chart_tk.py#L593`
	- `tests/unit/interfaces/test_chart_tk.py#L621`
- TM10 Legacy-Geometrie-Fallback:
	- `tests/unit/interfaces/test_chart_tk.py#L649`

81851 Merge-Regression (zusatzlicher Nachweis):
- before/exact/after Merge, IDs/Touches/Bounds/Zeit:
	- `tests/unit/interfaces/test_desktop_tk.py#L177`
- no-metadata causal unknown behavior:
	- `tests/unit/interfaces/test_desktop_tk.py#L249`

### Governance- und Defektabweichungen

- Governance-Hinweis fortgefuehrt: terminalbezogener Exit-Code-1-Fall war toolingbedingt (fehlendes `rg` in PowerShell PATH), kein Produktivcode-Defekt.
- Merge-Nachweis: deterministic regression tests decken Merge-Zeitfenster und Snapshot-Invarianz ab; Nachweis ist test- und kontraktgebunden.
- Keine systemweite Kausalitaetsbehauptung: Geltung nur innerhalb verifizierter EP16-Pfade und dokumentierter Vertragsgrenzen.

### Restrisiken

- Visuelle Endabnahme fuer EP16 steht noch aus.
- Git-Integration/Merge fuer EP16 steht noch aus.
- RMDV bleibt ohne echte Marktdatenvalidierung.
- Worktree enthaelt weiterhin bekannte Alt-Aenderungen ausserhalb des EP16-Dokumentationsscopes.

### OPT-Vorschlaege (nur Vorschlag, kein Scope-Change)

- OPT-01: Prefix-Performanceprofiling fuer groessere CSV-Sets vor EP17.
- OPT-02: Zuschnitt eines stabilen CI-Subset-Laufs fuer kausale SR-Merge-Regressionen.
- OPT-03: Konsolidierte Merge-Evidenzvorlage fuer kuenftige Gate-Berichte (ohne neue Baselinebildung).

### Exakt 10 Code-/Testpfade plus 4 Doku-Pfade

Code-/Testpfade (10):
- `src/elliottwaver/application/analysis.py`
- `src/elliottwaver/application/chart_contract.py`
- `src/elliottwaver/application/support_resistance.py`
- `src/elliottwaver/interfaces/chart_tk.py`
- `src/elliottwaver/interfaces/desktop_tk.py`
- `tests/unit/application/test_analysis.py`
- `tests/unit/application/test_chart_contract.py`
- `tests/unit/application/test_support_resistance.py`
- `tests/unit/interfaces/test_chart_tk.py`
- `tests/unit/interfaces/test_desktop_tk.py`

Doku-Pfade (4):
- `ELLIOTTWAVER_MASTER_CONTROL.md`
- `docs/project/status/CURRENT_STATUS.md`
- `docs/project/ROADMAP.md`
- `engineering/HANDOVER.md`

### Preflight-Checks und Zeiten

- Branch: `feature/ep16-causal-sr-impl-81842`
- HEAD: `fd0cc4cc1e106f1f5fdf964ca8f386d1447574b0`
- Index: leer
- Preflight Start: 2026-11-29T04:24:44.3933781+01:00
- Preflight Ende: 2026-11-29T04:24:45.5640197+01:00
- Dauer: 1.171s

---

Paket: EP15-DP
Status: TECHNISCH UND VISUELL AKZEPTIERT (Merge ausstehend; Dokumentation + Preflight)
Datum: 2026-11-29
Branch / HEAD: feature/ep15-causal-pattern-impl-81828 / e8e001eaad19c01b7c7a9ee2b6d7eeb5b3d3e559

## EP15 Dokumentation und Preflight

- Endmarkierung geprueft: ENDE-EP15-DP-81837.
- Preflight-Basis: `e8e001eaad19c01b7c7a9ee2b6d7eeb5b3d3e559`.
- Preflight-Head: `e8e001eaad19c01b7c7a9ee2b6d7eeb5b3d3e559`.
- EP14 ist offiziell abgeschlossen.
- EP15 ist technisch und visuell akzeptiert.
- EP15 Abnahme: 600 Tests, 92.24% Coverage, 6/6 Gates PASS, 5/5 Praxistests PASS.
- Defekt-/Governance-Abschluss: DEF-EP15-001 bis DEF-EP15-006 und GOV-EP15-001.
- Kausalitaetsnachweis: Kontext-/Prefix-Kausalitaet produktiv bestaetigt; Confirmed-at-Korrektur von 08:05 UTC auf 11:30 UTC.
- Geometrische Regeln laut Review unveraendert.
- Support/Resistance bleibt nicht kausal.
- RMDV bleibt ohne echte Marktdatenvalidierung.
- Prefix-Performance-Optimierung fuer EP17 vorgemerkt.
- Roadmap V3.0 unveraendert.

### Preflight-Umfang und Integritaet

- Index-Status: leer.
- 13 Hashes gegen 81813: 13/13 match.
- Praxisdatei geprueft: `engineering/testdata/EP15_Praxistest.csv`.
- Praxisdatei SHA256: `baf0e4cad43e9a3a78a222a8ca3e351aa23df14b2fafa935e81d897eb97d32a4` (match).

Gepruefte 8 Code-/Testpfade aus 81831:
- `src/elliottwaver/application/analysis.py`
- `src/elliottwaver/application/chart_contract.py`
- `src/elliottwaver/domain/patterns/candlestick_patterns.py`
- `src/elliottwaver/interfaces/desktop_tk.py`
- `tests/unit/application/test_analysis.py`
- `tests/unit/application/test_chart_contract.py`
- `tests/unit/domain/patterns/test_candlestick_patterns.py`
- `tests/unit/interfaces/test_desktop_tk.py`

Gepruefte 4 Doku-Pfade:
- `ELLIOTTWAVER_MASTER_CONTROL.md`
- `docs/project/status/CURRENT_STATUS.md`
- `docs/project/ROADMAP.md`
- `engineering/HANDOVER.md`

Preflight-Exclusions (keine Commit-Aufnahme):
- beide Praxis-CSVs,
- Altpfade,
- bestehende Worktrees ausserhalb des 12-Pfade-Sets.

### Diff-Check, Exit-Codes und Zeiten

- `git diff --check`: PASS, Exit-Code 0.
- Qualitaetslauf EP15 (bereits validiert): 6/6 Gates PASS, Exit-Code 0.
- Produktive EP15-Verifikation (bereits validiert): PASS, Exit-Code 0.
- EP15-DP Preflight Start: 2026-11-29T02:00:53.6912532+01:00.
- EP15-DP Preflight Ende: 2026-11-29T02:00:53.9308110+01:00.

---

Paket: EP-DEF-14
Status: TECHNISCH UND VISUELL AKZEPTIERT (Dokumentation + Preflight synchronisiert)
Datum: 2026-11-29
Branch / HEAD: feature/ep-def-14-asof-integration / 8f25d6285eded321e5278b1d9605545b12a93220

## EP-DEF-14 Dokumentations- und Preflight-Abschluss

- Preflight-Basis: `890163e699a8a09d23ff001a971928831cadc1e5`
- Preflight-Head: `8f25d6285eded321e5278b1d9605545b12a93220`
- Kumulative Commit-Pfade (Basis..Head):
	- `docs/project/status/CURRENT_STATUS.md`
	- `engineering/HANDOVER.md`
	- `src/elliottwaver/application/__init__.py`
	- `src/elliottwaver/application/analysis.py`
	- `src/elliottwaver/interfaces/desktop_tk.py`
	- `tests/unit/application/test_analysis.py`
	- `tests/unit/interfaces/test_desktop_tk.py`
- Kumulative Commit-Historie (Basis..Head):
	- `4e8c5f0` EP-DEF-14 productive as_of integration and causal pipeline wiring
	- `8f25d62` EP-DEF-14 format analysis module for release gates
- EP-DEF-13 offiziell abgeschlossen; Baseline-SHA/Tree korrigiert (`890163e699a8a09d23ff001a971928831cadc1e5` / `c7d73e29684b703ecba988b91890efc00c9c90d8`).
- EP-DEF-14 Abnahme: 576 Tests, 92.22% Coverage, 6/6 Gates PASS, 6/6 Praxistests PASS.
- Produktive as_of-Integration aktiv; Desktop-Fehlerbereinigung umgesetzt (ungueltiger Analyseauftrag bereinigt stale confidence/forecast/fibonacci/chart).
- Patterns/SR bleiben explizit als nicht-kausal gekennzeichnet.
- RMDV bleibt ohne reale Marktdatenvalidierung.

### DEF-EP14 Register (001-008) und Korrekturen

- DEF-EP14-001: Produktive as_of-Weitergabe in Application-/Desktop-Pfad geschlossen.
- DEF-EP14-002: UTC-as_of Validierung und harte Ablehnung ungueltiger Werte geschlossen.
- DEF-EP14-003: Temporal-Provider-Abruf ohne vorzeitiges maximum_candles geschlossen.
- DEF-EP14-004: Prefix-Schnitt und kausaler Analysepfad vor Fachanalyse geschlossen.
- DEF-EP14-005: No-silent-fallback/Legacy-Bypass im Kausalmodus geschlossen.
- DEF-EP14-006: Sichtbarkeit von Modus/as_of/Verfugbarkeitsmetadaten im Desktop geschlossen.
- DEF-EP14-007: Praxispfad inkl. produktiver Forecast/Fibonacci und as_of-Invarianztests geschlossen.
- DEF-EP14-008: Finale Quality-Gate-Schliessung inkl. Ruff-Format-Gate und Abschlussvalidierung geschlossen.

### Governance-Abweichungen und Korrektur

- Zeitweise Gate-/Scope-Abweichung: globales Ruff-Format-Gate kollidierte mit enger Edit-Scopestrategie.
- Korrektur: gezielte, erlaubte Scope-Edits plus erneute Vollgates; Schutzdateien und Governance-Regeln eingehalten.
- Schutzstatus: bekannte Altpfade/Worktrees bewusst unangetastet; keine destructiven Git-Operationen.
- Indexstatus: leer im Preflight.
- Integritaet: 13/13 geschuetzte Hashes gegen 81813 verifiziert.
- Untracked-Ausschluss: `engineering/testdata/ep14_df_temporal_swing_e2e_100.csv` als separate Testdatei aus Protected-Hash-/Release-Scope ausgeschlossen.

### Verbindliche Entwicklungsrichtlinien (OPT-81901/OPT-81902)

- Beide Optimierungsauftraege sind als verbindliche Richtlinien fuer jedes kuenftige Engineering Package zu befolgen.
- Pflichtpruefung je Paket: mathematische Korrektheit, numerische Stabilitaet, zeitliche Kausalitaet, Datenqualitaet, algorithmische Effizienz, Modularitaet/Wiederverwendbarkeit, CPU/RAM, Testqualitaet/Grenzfaelle, redundante Berechnungen, Schnittstellen/Erweiterbarkeit.
- Verbesserungsvorschlaege sind strukturiert zu dokumentieren (Ist-Zustand, Problem, Alternative, Nutzen, Risiko, Aufwand, Teststrategie, Prioritaet).
- Keine eigenmaechtigen fachlichen Sollwert-/Regelaenderungen; keine Scope-Erweiterung; keine Testabschwaechung.

---

Paket: EP-DEF-13
Status: VERIFIZIERT (Post-Merge abgeschlossen)
Datum: 2026-11-28
Branch / HEAD: main / 890163e699a8a09d23ff001a971928831cadc1e5

## EP-DEF-13 E1 Dokumentationsabschluss

- EP-DEF-12 ist offiziell abgeschlossen auf Main-SHA `ed8514f657bbf1c2decb54a68ee3d2a03908b8bf`.
- EP-DEF-13 ist post-merge abgeschlossen auf Main-SHA `890163e699a8a09d23ff001a971928831cadc1e5`.
- Baseline-Tree-Korrektur dokumentiert auf `c7d73e29684b703ecba988b91890efc00c9c90d8`.
- Dokumentierter Fokus: Pivot-/Swing-Zeitmodell und kausaler Swing-Preparation-Adapter.
- Defektstatus: `DEF-EP13-001` behoben.
- Validierungsstatus: C01-C10 PASS.
- Qualitätsstatus: 553 Tests PASS, 92.53% Coverage, alle geforderten Gates PASS.
- Produktiv-offen: as_of-Integration bleibt explizit offen.
- RMDV-Status: Konzept liegt vor, reale Marktdaten wurden bisher nicht als validiert gemeldet.
- Konzeptcodes gelten als visuelle/funktionale Referenzen und nicht als verbindliche Berechnungsregeln.

---

Paket: EP-DEF-01
Status: TECHNISCH GEPRUEFT
Datum: 2026-11-20
Branch / HEAD: main / 0eb2795e1134e4bda4f5fe414a624b7e17efd27a

## 1. Ausgangslage und tatsaechlich gepruefte Repo-Pfade

- Produktiver Analysepfad (Application-Port):
	- src/elliottwaver/application/analysis.py
	- src/elliottwaver/application/analysis_application.py
- Composition Root:
	- src/elliottwaver/bootstrap/analysis_application_factory.py
- Infrastructure CSV-Adapter:
	- src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py
	- src/elliottwaver/infrastructure/market_data/__init__.py
- Desktop UI:
	- src/elliottwaver/interfaces/desktop_tk.py
- Forecast/Projection (unveraendert belassen):
	- src/elliottwaver/application/forecast/forecast_engine.py
	- src/elliottwaver/domain/projection/fibonacci_projection_engine.py

Expliziter Befund Swing-Erkennung (Architekturergaenzung):
- Im Repository existiert keine bereits vorhandene produktive Candle->Swing-Erkennungsimplementierung.
- Vorhanden sind Domain-Vertraege und Modelle (Candle, Pivot, Swing, Wave) sowie Wave-Detection auf Basis bereits vorbereiteter Swings:
	- src/elliottwaver/domain/market/candle.py
	- src/elliottwaver/domain/market/pivot.py
	- src/elliottwaver/domain/market/swing.py
	- src/elliottwaver/domain/market/wave.py
	- src/elliottwaver/domain/detection/wave_detector.py
- Konsequenz gemaess Vorgabe: keine neue eigenmaechtig gewaehlte Swing-Algorithmik eingefuehrt.

## 2. Umsetzung je DEF-ID

- DEF-002 (Blocker):
	- Ergebnis: BLOCKIERT (architekturseitig), nicht als "behoben" markiert.
	- Ursache: Kein vorhandener produktiver Swing-Algorithmus im Repository, der wiederverwendet werden kann.
	- Umgesetzte Schutzmassnahme:
		- Composition Root verlangt explizit einen konfigurierten CandleToSwingPreparationPort und faellt andernfalls kontrolliert mit DomainError.
			- src/elliottwaver/bootstrap/analysis_application_factory.py
		- Desktop-Produktivpfad verwendet keinen Noop-Testdouble-Algorithmus; stattdessen expliziter Blocker-Port mit klarer Fehlermeldung.
			- src/elliottwaver/interfaces/desktop_tk.py
	- Keine Test-Fakes/Fixtures als produktive Swing-Erkennung eingebaut.

- DEF-004 (Medium):
	- Ergebnis: UMGESETZT.
	- CSV- und Zeitstempelverarbeitung zentralisiert im Infrastructure-Provider:
		- Neue kanonische Request-Spezifikation und Ableitung aus CSV:
			- CsvRequestSpec und infer_request_spec in src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py
		- Export des Specs:
			- src/elliottwaver/infrastructure/market_data/__init__.py
	- Doppelte Parsinglogik aus UI entfernt:
		- infer_request_spec_from_csv delegiert an CsvMarketDataProvider.infer_request_spec.
		- UI parst keine CSV-Zeilen und keine Zeitstempel mehr direkt.
			- src/elliottwaver/interfaces/desktop_tk.py

## 3. Aenderungen

Im Paket bearbeitete Dateien (vollstaendige Repo-Pfade):
- src/elliottwaver/bootstrap/analysis_application_factory.py
- src/elliottwaver/infrastructure/analysis/__init__.py
- src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py
- src/elliottwaver/infrastructure/market_data/__init__.py
- src/elliottwaver/interfaces/desktop_tk.py
- tests/unit/bootstrap/test_analysis_application_factory.py
- tests/unit/infrastructure/market_data/test_csv_market_data_provider.py
- tests/unit/interfaces/test_desktop_tk.py

Entfernte Datei:
- src/elliottwaver/infrastructure/analysis/swing_preparation_adapter.py

Keine Aenderungen an geschuetzten Dateien in diesem Paket:
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

Hinweis:
- Beide geschuetzten Dateien waren bereits vor Paketstart im Working Tree modifiziert (fremde Voraenderungen), wurden durch dieses Paket nicht angefasst.

## 4. Abnahmekriterien (einzeln)

- [x] DEF-004: CSV-/Zeitstempelverarbeitung zentral im Infrastructure-Provider | Nachweis: src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py, src/elliottwaver/interfaces/desktop_tk.py
- [x] UI parst keine CSV-Zeilen mehr | Nachweis: src/elliottwaver/interfaces/desktop_tk.py
- [x] Keine Aenderung an ForecastEngine/ProjectionEngine | Nachweis: keine Dateioperationen an src/elliottwaver/application/forecast/forecast_engine.py und src/elliottwaver/domain/projection/fibonacci_projection_engine.py
- [x] Keine Aenderung an geschuetzten Dateien | Nachweis: keine Paket-Edits auf tests/unit/application/test_context_service.py und tests/unit/domain/context/test_elliott_context.py
- [ ] DEF-002 vollstaendig behoben | BLOCKIERT wegen fehlender vorhandener produktiver Swing-Erkennungsimplementierung und fehlender Grundsatzentscheidung

## 5. Pruefkommandos und Ergebnisse

Ausgefuehrt mit c:/Users/User/Desktop/ElliottWaver/.venv/Scripts/python.exe

- python -m ruff check src/elliottwaver/interfaces/desktop_tk.py src/elliottwaver/bootstrap/analysis_application_factory.py src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py src/elliottwaver/infrastructure/market_data/__init__.py tests/unit/bootstrap/test_analysis_application_factory.py tests/unit/interfaces/test_desktop_tk.py tests/unit/infrastructure/market_data/test_csv_market_data_provider.py
	- Exitcode: 0

- python -m ruff format --check src/elliottwaver/interfaces/desktop_tk.py src/elliottwaver/bootstrap/analysis_application_factory.py src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py src/elliottwaver/infrastructure/market_data/__init__.py tests/unit/bootstrap/test_analysis_application_factory.py tests/unit/interfaces/test_desktop_tk.py tests/unit/infrastructure/market_data/test_csv_market_data_provider.py
	- Exitcode: 0

- python -m mypy src tests
	- Exitcode: 0
	- Ergebnis: Success: no issues found in 127 source files

- python -m pytest
	- Exitcode: 0
	- Ergebnis: 313 passed
	- Coverage: 91.86% (Gate >= 90% bestanden)

## 6. Praxistest-Anleitung fuer Product Owner

1. Anwendung starten: python.exe -m elliottwaver
2. Gueltige CSV auswaehlen.
3. Analyse starten.
4. Erwartung fuer aktuellen Stand: Verstaendliche Fehlermeldung, dass produktiver Swing-Preparation-Adapter fehlt (kein versteckter Noop/Fake im Produktivpfad).
5. Ungueltige CSV pruefen (fehlende Spalten oder nicht-UTC-Timestamps): Fehlermeldung bleibt nachvollziehbar und kommt aus zentralisiertem CSV-Provider.

## 7. Git-Zustand

- git status --short --branch:
	- ## main...origin/main
	- Vorhandene unstaged Aenderungen:
		- src/elliottwaver/application/__init__.py
		- src/elliottwaver/bootstrap/__init__.py
		- src/elliottwaver/infrastructure/__init__.py
		- src/elliottwaver/interfaces/__init__.py
		- src/elliottwaver/interfaces/analysis.py
		- tests/unit/application/test_context_service.py (geschuetzt, fremde Voraenderung)
		- tests/unit/domain/context/test_elliott_context.py (geschuetzt, fremde Voraenderung)
	- Vorhandene untracked Bereiche (Auszug):
		- engineering/HANDOVER.md
		- src/elliottwaver/bootstrap/analysis_application_factory.py
		- src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py
		- src/elliottwaver/interfaces/desktop_tk.py
		- tests/unit/bootstrap/test_analysis_application_factory.py
		- tests/unit/infrastructure/market_data/test_csv_market_data_provider.py
		- tests/unit/interfaces/test_desktop_tk.py

- Commit:
	- KEIN COMMIT (gem. Vorgabe)

## 8. Risiken, Abweichungen und offene Fragen

- Hauptblocker DEF-002:
	- Fehlende vorhandene produktive Swing-Erkennung verhindert Umsetzung "Reuse bestehender Algorithmus".
	- Fuer eine deterministische produktive Swing-Erkennung fehlt eine freigegebene Fach-/Architekturentscheidung zu:
		- Pivot-Definition (lokale Extrema vs. Fraktal-Regel vs. weitere Kriterien)
		- Mindestanzahl Kerzen je Bestimmung
		- Tie-Breaker bei Gleichstaenden und Flat-Strukturen
		- Zeitliche/marktbezogene Filter
		- Deterministische ID- und Stabilitaetsregeln

- DEF-004 ist unabhaengig umsetzbar gewesen und wurde ohne Architekturkonflikt umgesetzt.

## 9. Naechste empfohlene Aktion

- Architekturreview und Fachfreigabe fuer die fehlende produktive Swing-Erkennung einholen (explizite Regeldefinition), danach gezielt DEF-002 finalisieren.
- Bis zur Freigabe keine neue algorithmische Grundsatzentscheidung implementieren.

## 10. Nachbesserung DEF-004 (Windows CSV BOM)

Ausloeser:
- Manueller Praxistest mit C:\Users\User\Desktop\ElliottWaver\test_market_data.csv meldete faelschlich:
	- CSV is missing required columns: symbol.

Technische Ursache (nachgewiesen):
- Dateibytes beginnen mit UTF-8 BOM (EF BB BF).
- Bei decoding mit utf-8 wurde der erste Header als \ufeffsymbol statt symbol erkannt.
- Nachweis (Read-only Analyse):
	- FIRST_BYTES=EF BB BF 73 79 6D 62 6F 6C ...
	- FIELDNAMES_UTF8 ['\ufeffsymbol', 'timeframe', ...]
	- FIELDNAMES_UTF8_SIG ['symbol', 'timeframe', ...]

Umsetzung:
- Zentraler Infrastructure-CSV-Parser auf utf-8-sig umgestellt, sodass UTF-8 ohne BOM und UTF-8 mit BOM beide akzeptiert werden.
- Damit nutzen sowohl Metadatenableitung (infer_request_spec) als auch Candle-Laden (load_candles) denselben korrigierten Parsingvertrag ueber _read_rows().
- Geaenderte Datei:
	- src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py

Regressionstests ergaenzt:
- tests/unit/infrastructure/market_data/test_csv_market_data_provider.py
	- UTF-8 mit BOM: load_candles akzeptiert Header korrekt.
	- UTF-8 mit BOM: infer_request_spec akzeptiert Header korrekt.
	- UTF-8 mit BOM + wirklich fehlende symbol-Spalte: korrekte Fehlermeldung.
	- Bestehende UTF-8-ohne-BOM-Tests bleiben bestehen.

Validierung:
- Relevante Tests (selektiv) ausgefuehrt:
	- pytest tests/unit/infrastructure/market_data/test_csv_market_data_provider.py tests/unit/interfaces/test_desktop_tk.py tests/unit/bootstrap/test_analysis_application_factory.py
	- 35 passed
	- Hinweis: selektiver Lauf unterschreitet globales Coverage-Gate (bekanntes Verhalten bei Teilmengenlauf)
- Vollstaendiger Gate-Lauf ausgefuehrt:
	- python -m pytest -> 316 passed, Coverage 91.86% (>=90%)
- Ruff:
	- python -m ruff check <betroffene Dateien> -> PASS
- MyPy:
	- python -m mypy src tests -> PASS
- Reale Praxisdatei direkt ueber zentralen Parser validiert:
	- CsvMarketDataProvider(csv_path='C:/Users/User/Desktop/ElliottWaver/test_market_data.csv').infer_request_spec()
	- Ergebnis: SPEC_OK EURUSD 1h 2026-07-21T00:00:00+00:00 2026-07-21T05:00:00+00:00

Erwartetes naechstes Verhalten:
- test_market_data.csv wird jetzt korrekt eingelesen (kein false positive auf fehlende symbol-Spalte).
- Analyse darf danach weiterhin kontrolliert am fehlenden produktiven Swing-Preparation-Adapter abbrechen (bekannter DEF-002-Blocker), jedoch nicht mehr am CSV-Header.

## 11. Abschlussupdate DEF-002 (produktive Swing-Erkennung)

Status:
- DEF-002 ist nun produktiv umgesetzt.

Implementierung:
- Neue produktive Adapter-Implementierung:
	- src/elliottwaver/infrastructure/analysis/swing_preparation_adapter.py
- Export im Infrastructure-Paket:
	- src/elliottwaver/infrastructure/analysis/__init__.py
- Composition Root verwendet nun standardmaessig den produktiven Adapter, Test-Override bleibt moeglich:
	- src/elliottwaver/bootstrap/analysis_application_factory.py
- Desktop-Produktivpfad nutzt den Composition Root ohne Blocker/Noop:
	- src/elliottwaver/interfaces/desktop_tk.py

Deterministische Regeln im Adapter:
- Konfigurierbare Pivot-Bestaetigung ueber left/right confirmation candles.
- Rechte Kante ohne vollstaendige right-confirmation wird nicht als Pivot zugelassen.
- Tie-Break bei gleichen Hochs/Tiefs deterministisch ueber linkestes Vorkommen im Fenster.
- Normalisierung auf alternierende Pivot-Sequenz.
- Bei aufeinanderfolgenden gleichen Pivot-Typen bleibt der extremere Pivot erhalten (bei Gleichheit der fruehere).
- Swing-IDs und Pivot-IDs deterministisch aus stabilen Eingabedaten (uuid5).

Tests (neu/angepasst):
- Neu:
	- tests/unit/infrastructure/analysis/test_swing_preparation_adapter.py
	- Abgedeckte Faelle: Pivot-High/Low, Tie-Break, Alternation-Normalisierung, right-edge confirmation, sideways/flat data, insufficient data.
- Aktualisiert:
	- tests/unit/bootstrap/test_analysis_application_factory.py
	- tests/unit/interfaces/test_desktop_tk.py
	- E2E-Nachweis CSV -> Candles -> reale Swings -> Forecast -> Projektionen ohne Swing-Fakes.

Validierung (vollstaendige Gates, nach Abschluss DEF-002):
- python -m ruff format .
	- Ergebnis: PASS
- python -m ruff check .
	- Ergebnis: PASS
- python -m mypy src tests
	- Ergebnis: PASS (Success: no issues found in 129 source files)
- python -m pytest
	- Ergebnis: 322 passed
	- Coverage: 91.71% (Gate >= 90% bestanden)

Schutzdateien unveraendert:
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

## 12. DEF-003 Desktop-Analyse ohne UI-Blockierung

Status:
- DEF-003 ist umgesetzt (keine Aenderungen an ForecastEngine, ProjectionEngine oder Swing-Erkennungsalgorithmus).

Technische Umsetzung:
- Betroffene Produktionsdatei:
	- src/elliottwaver/interfaces/desktop_tk.py
- Analyseausfuehrung wurde von synchron/blockierend auf kontrollierten Hintergrund-Worker umgestellt.
- Verwendete Architektur:
	- Worker-Thread (`threading.Thread`, daemon)
	- Thread-sichere Ergebnisuebergabe (`queue.Queue`)
	- UI-Hauptthread-Polling via `root.after(...)`
- Alle UI-Aktualisierungen (Status, Felder, MessageBox, Button-State) laufen ausschliesslich im UI-Hauptthread.
- Startbutton-Handling:
	- waehrend laufender Analyse deaktiviert
	- nach Erfolg/Fehler wieder aktiviert
- Parallel-/Doppellaeufe:
	- aktive Analyse wird ueber Guard verhindert
	- weiterer Startversuch waehrend Lauf liefert Statushinweis "Analyse laeuft bereits."
- Fenster-Schliessen waehrend laufendem Worker:
	- `WM_DELETE_WINDOW` ist abgefangen
	- keine blockierende Warteoperation im UI-Thread
	- keine UI-Aktualisierung nach Schliessen

Ergaenzte/angepasste Tests (deterministisch):
- tests/unit/interfaces/test_desktop_tk.py
	- Erfolgspfad asynchron (Worker + Queue + after-Polling)
	- Fehlerpfad asynchron inkl. Fehlermeldung
	- Doppelklick-/Parallellauf-Schutz
	- UI-Thread-Handoff: keine fruehe UI-Aktualisierung vor Polling
	- Fenster-Schliessen waehrend laufendem Worker (keine spaete UI-Updates)

Validierung DEF-003:
- python -m pytest --no-cov tests/unit/interfaces/test_desktop_tk.py
	- Ergebnis: 24 passed
- python -m ruff check .
	- Ergebnis: PASS
- python -m mypy src tests
	- Ergebnis: PASS (Success: no issues found in 129 source files)
- python -m pytest
	- Ergebnis: 325 passed
	- Coverage: 91.39% (Gate >= 90% bestanden)

Risiken / Einschraenkungen:
- Laufender Worker wird beim Fenster-Schliessen nicht aktiv gecancelt (bewusst, um keine blockierende Join-/Cancel-Logik im UI-Thread einzufuehren); durch Guarding erfolgen jedoch keine spaeten UI-Zugriffe mehr.

Manuelle Pruefschritte DEF-003 (Desktop):
1. Anwendung starten: `python -m elliottwaver`
2. Gueltige CSV laden.
3. Analyse starten und waehrenddessen Fenster bewegen, fokussieren, groesse aendern: UI bleibt responsiv.
4. Analyse-Button waehrend Lauf mehrfach klicken: kein zweiter Lauf, Status zeigt laufende Analyse.
5. Nach Abschluss pruefen: Ergebnis-/Forecast-/Fibonacci-Felder werden wie gewohnt gefuellt, Button wieder aktiv.
6. Analyse erneut starten und Fenster waehrend Lauf schliessen: kein Haengen, keine spaeten UI-Fehlerdialoge.

### Abschliessende DEF-003-Abnahme (deterministisch, kontrolliert blockierender Worker)

Hinweis zur Methodik:
- Der Worker wird im Test ueber `_FakeThread` kontrolliert blockierend simuliert (`start()` fuehrt den Target-Code nicht aus; Freigabe erfolgt explizit mit `run_target()`). Dadurch ist der UI-Thread-Handoff ueber Queue/`after()` deterministisch pruefbar.

Ausgefuehrte gezielte Abnahmetests:
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_run_analysis_success_updates_ui_fields`
	- Ergebnis: PASS
	- Nachweis: Startbutton deaktiviert waehrend Lauf und nach Ergebnis wieder aktiviert; Ergebnisdarstellung korrekt.
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_run_analysis_error_shows_message`
	- Ergebnis: PASS
	- Nachweis: Fehlerpfad ueber Queue/`after()` und Fehlerdialog.
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_prevents_parallel_or_double_run`
	- Ergebnis: PASS
	- Nachweis: Schutz gegen parallele/doppelte Analyse (nur ein Worker-Start).
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_ui_updates_happen_only_after_main_thread_poll`

## 13. EP-06 Abschluss: CI, Packaging und reproduzierbare Installation

Status:
- DEF-011 umgesetzt.
- DEF-012 umgesetzt.
- DEF-010 (transitive Reproduzierbarkeit) nachgezogen und validiert.

Umgesetzte Aenderungen:
- CI-Workflow erweitert auf Linux- und Windows-Matrix:
	- `.github/workflows/quality.yml`
	- constraints-basierte Installation (`-c constraints/dev.txt`) in CI
	- Linux-headless Testlauf via `xvfb-run`
- Wheel-Smoke-Job ergaenzt (Linux und Windows):
	- Wheel Build (`python -m build --wheel`)
	- frische venv, Wheel-Installation, `pip check`
	- Smoke-Skript-Ausfuehrung
- Smoke-Skript fuer installierte Distribution ergaenzt:
	- `engineering/scripts/wheel_smoke.py`
	- prueft Importierbarkeit zentraler Module inkl. Swing- und Chart-Komponenten
	- prueft CLI-Einstiegspunkt (`python -m elliottwaver --help`)
- Constraints auf transitive Reproduzierbarkeit erweitert:
	- `constraints/runtime.txt`
	- `constraints/dev.txt`
- Vertragstests fuer Packaging/CI erweitert:
	- `tests/unit/test_packaging_contract.py`
- README um Wheel-Smoke-Anleitung und vereinheitlichte Quality-Gate-Befehle erweitert:
	- `README.md`

Unveraendert belassen (geschuetzte Dateien):
- `tests/unit/application/test_context_service.py`
- `tests/unit/domain/context/test_elliott_context.py`

Validierung (vollstaendige Gates, lokal):
- `python -m ruff format .`
	- PASS
- `python -m ruff check .`
	- PASS
- `python -m mypy src tests`
	- PASS (no issues found in 135 source files)
- `python -m pytest`
	- PASS (371 passed)
	- Coverage: 92.65% (Gate >= 90% bestanden)

Git-Status:
- Kein Commit erstellt (gem. Vorgabe).
- Working Tree ist weiterhin dirty (inkl. bereits vorhandener fremder Aenderungen).
	- Ergebnis: PASS
	- Nachweis: keine UI-Aktualisierung vor Mainthread-Poll; Aktualisierung erst nach `after()`-Pump.
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_close_while_worker_running_suppresses_ui_updates`
	- Ergebnis: PASS
	- Nachweis: sicheres Schliessen waehrend laufender Berechnung, keine spaeten UI-Zugriffe.

Konsistenzlauf Desktop-Testmodul:
- `python -m pytest --no-cov -q tests/unit/interfaces/test_desktop_tk.py`
	- Ergebnis: 24 passed in 0.35s

Gezielter Abnahmelauf (nur die 5 obigen Tests):
- `python -m pytest --no-cov -q <5 DEF-003-Tests>`
	- Ergebnis: 5 passed in 0.51s

## 13. EP-DEF-02 Abschluss (DEF-005 und DEF-006)

Status:
- EP-DEF-02 (nur DEF-005 und DEF-006) ist abgeschlossen und technisch verifiziert.

Umfang DEF-005 (Desktop-Architektur entkoppeln):
- In `src/elliottwaver/interfaces/desktop_tk.py` wurde die Desktop-Orchestrierung in einen klaren Controller/View-Schnitt getrennt:
	- `DesktopAnalysisView` als UI-Vertrag
	- `DesktopAnalysisController` fuer Thread-/Queue-/Polling-Orchestrierung
	- `AnalysisDesktopTkApp` als Tk-View-Bridge ohne Worker-Thread-UI-Zugriffe
- Die bestehende Produktivpipeline CSV -> AnalysisApplication -> Forecast/Projection bleibt unveraendert im Verhalten.

Umfang DEF-006 (Testqualitaet und Entkopplung):
- `tests/unit/interfaces/test_desktop_tk.py` wurde auf deterministische, typisierte Controller-Tests ausgerichtet:
	- typed doubles (`_FakeView`, `_FakeThread`)
	- explizite Tests fuer Mainthread-Handoff (`schedule_after`), Doppellauf-Schutz, Close-waehrend-Run und Fehlerpfad
	- zusaetzliche Branch-Tests fuer Guard-Pfade und Queue-Polling
	- produktiver Pipeline-Nachweis bleibt enthalten (`test_desktop_controller_productive_csv_to_forecast_pipeline_remains_functional`)

Im Paket geaenderte Dateien:
- src/elliottwaver/interfaces/desktop_tk.py
- tests/unit/interfaces/test_desktop_tk.py

Nicht geaendert (explizit geschuetzt):
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

Pruefkommandos und finale Ergebnisse:
- `python -m ruff format .`
	- Ergebnis: PASS (129 files left unchanged)
- `python -m ruff check .`
	- Ergebnis: PASS
- `python -m mypy src tests`
	- Ergebnis: PASS (Success: no issues found in 129 source files)
- `python -m pytest`
	- Ergebnis: 333 passed
	- Coverage: 90.31% (Gate >= 90% bestanden)

Wesentliche Testnachweise DEF-005/DEF-006:
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_ui_updates_happen_only_after_main_thread_poll` -> PASS
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_prevents_parallel_or_double_run` -> PASS
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_app_close_while_worker_running_suppresses_ui_updates` -> PASS
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_controller_poll_ignores_stale_run_result_and_reschedules` -> PASS
- `tests/unit/interfaces/test_desktop_tk.py::test_desktop_controller_productive_csv_to_forecast_pipeline_remains_functional` -> PASS

Risiken / Einschraenkungen:
- Beim Schliessen wird ein laufender Worker nicht aktiv gecancelt; spaete UI-Updates sind jedoch durch Controller-Guards unterbunden.
- `AnalysisDesktopTkApp` enthaelt weiterhin Tk-Widget-Bau und -Bridge in einer Klasse; die eigentliche Analyse-Orchestrierung ist jedoch getrennt und testbar.

## 14. EP-03 Abschluss (DEF-007, DEF-015, CHART-001)

Status:
- EP-03 ist technisch umgesetzt und vollstaendig geprueft.

Umfang DEF-007 (Interfaces-API kuratieren):
- Reexport-Flaeche in den Interfaces wurde reduziert, um die oeffentliche API auf benoetigte Vertraege zu begrenzen:
	- `src/elliottwaver/interfaces/analysis.py` exportiert jetzt nur noch die stabilen Analyse-Contracts.
	- `src/elliottwaver/interfaces/__init__.py` exportiert nur noch Desktop-Entrypoint/View-nahe Symbole.
- Kompatibilitaet fuer den produktiven Startpfad bleibt erhalten (`from elliottwaver.interfaces import launch_analysis_desktop`).

Umfang DEF-015 (selected_wave-Validierung entdoppeln):
- Strukturelle Invariante `selected_wave must not be None` verbleibt zentral in `ContextRequest`.
- Redundante Wiederholungspruefung in `ContextService.create_context` wurde entfernt.
- Service nutzt jetzt ein getyptes `cast` auf bereits validierte Request-Daten.

Umfang CHART-001 (UI-unabhaengiger Chart-Datenvertrag):
- Neuer, unveraenderlicher und typisierter Chart-Vertrag inkl. Adapter eingefuehrt:
	- `src/elliottwaver/application/chart_contract.py`
- Abgedeckte Daten:
	- OHLC-Candles mit UTC-Zeitstempel und Preisen
	- Swings und Pivots mit eindeutiger zeitlicher Zuordnung (inkl. IDs)
	- Forecast-Szenarien und Fibonacci-Projektionen
- Deterministische Reihenfolge:
	- Candles, Swings, Pivots und Projektionen werden stabil sortiert.
- Fehlerbehandlung:
	- Klarer DomainError bei fehlenden chartbaren Daten.
	- Klarer DomainError bei inkonsistenten Pivot-Koordinaten.
- Keine Tkinter-Abhaengigkeit und keine Vermischung mit Rendering.
- ForecastEngine und ProjectionEngine unveraendert.

Im Paket geaenderte Dateien:
- src/elliottwaver/application/chart_contract.py
- src/elliottwaver/application/__init__.py
- src/elliottwaver/application/context_service.py
- src/elliottwaver/interfaces/analysis.py
- src/elliottwaver/interfaces/__init__.py
- tests/unit/application/test_chart_contract.py
- tests/unit/interfaces/test_analysis_exports.py

Explizit nicht geaendert (geschuetzt):
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

Neue/angepasste Testnachweise EP-03:
- `tests/unit/application/test_chart_contract.py`
	- Mapping + deterministische Reihenfolge
	- fehlende Daten
	- Fehlerfall mit Pivot-Koordinatenkonflikt
- `tests/unit/interfaces/test_analysis_exports.py`
	- kuratierte Exporte in `interfaces` und `interfaces.analysis`

Vollstaendige Gate-Ergebnisse (EP-03):
- `python -m ruff format .`
	- Ergebnis: PASS (132 files left unchanged)
- `python -m ruff check .`
	- Ergebnis: PASS
- `python -m mypy src tests`
	- Ergebnis: PASS (Success: no issues found in 132 source files)
- `python -m pytest`
	- Ergebnis: 339 passed
	- Coverage: 90.64% (Gate >= 90% bestanden)

Risiken / Entscheidungen:
- `interfaces.__init__` exportiert bewusst eine schmalere API. Interne Repository-Nutzung bleibt kompatibel; externe Nutzer mit breiten Root-Reexports muessen auf direkte Imports umstellen.
- Master-Control-Abschnitt 11 nennt historisch "Aktives Paket: KEINES"; EP-03 wurde auf explizite Product-Owner-Freigabe in dieser Session umgesetzt.

### EP-03 Abschlusspruefung (2026-11-21)

Scope der Nachpruefung:
- CHART-001 Datenvertrag (Zeitstempel/OHLC/Referenzen/Chronologie/Fibonacci-Mapping)
- DEF-007 Import-Kompatibilitaet
- DEF-015 Validierungsabdeckung `selected_wave`

Nachgezogene Testverstaerkung:
- `tests/unit/application/test_chart_contract.py`
	- zusaetzliche Assertions fuer OHLC-Zuordnung
	- explizite Referenzpruefung von Swing- zu Pivot-IDs
	- explizite Chronologiepruefung von Swing-/Pivot-Zeitpunkten
	- deterministische Feldpruefung fuer Fibonacci-Projektionen

Erneute Voll-Gates:
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> 340 passed, Coverage 90.64%

Keine Aenderung an geschuetzten Dateien:
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

## 15. Schlanke Abschlussbericht-Vorlage (wiederverwendbar)

Verwende fuer kuenftige Paketabschluesse folgendes kompakte Format:

1. Paketstatus: `PASS | BLOCKED`
2. Implementierte Aenderungen:
	- Vollstaendige relative Repo-Pfade der geaenderten Dateien
3. Qualitaets-Gates:
	- `pytest`: `<anzahl passed>`
	- `coverage`: `<xx.xx%>`
	- `ruff check`: `PASS|FAIL`
	- `mypy`: `PASS|FAIL`
4. API-/Kompatibilitaetslage:
	- Kurzfazit inkl. Import-/Contract-Risiken
5. Fachliche Kernpruefung (paketspezifisch):
	- z. B. Chart-Vertrag / Thread-Sicherheit / CI-Artefakte
6. Risiken/Architekturentscheidungen:
	- nur verbleibende, entscheidungsrelevante Punkte
7. Benutzeraktion:
	- `erforderlich | nicht erforderlich`

## 16. EP-04 Abschluss (DEF-008, DEF-009, DEF-013, CHART-002)

Status:
- EP-04 ist fuer den beauftragten Scope technisch umgesetzt und vollstaendig verifiziert.

Umgesetzter Scope:
- CHART-002 (erster integrierter Candlestick-Chart):
	- Neue, testbare Tk-Chart-Komponente mit separater Render-Planung und Viewport-Logik:
		- src/elliottwaver/interfaces/chart_tk.py
	- Desktop-Integration ueber CHART-001-Vertrag ohne Aenderung der Worker/Queue/after-Architektur:
		- src/elliottwaver/interfaces/desktop_tk.py
	- Chart-Robustheit: Wenn Chart-Mapping fehlschlaegt, bleiben Text-Resultate verfuegbar und UI bleibt stabil.
- DEF-008 (CLI-Entrypoint):
	- Script-Entrypoint in Packaging ergaenzt:
		- pyproject.toml (`[project.scripts] elliottwaver = "elliottwaver.__main__:main"`)
- DEF-009 (Makefile-Pip-Aufruf):
	- unqualifizierten `pip`-Aufruf durch interpreter-gebundenes `python -m pip` ersetzt:
		- Makefile
- DEF-013 (README fuer Windows + Start + Praxistest):
	- Windows-PowerShell-Setup, Startvarianten und praktischer Chart-Test dokumentiert:
		- README.md

Neue/angepasste Tests:
- tests/unit/interfaces/test_chart_tk.py
	- Render-Model (OHLC/Chronologie/Labels)
	- Viewport (Pan/Zoom/Reset)
	- Platzhalter-/Render-Zweige
	- Mainthread-Guard
- tests/unit/interfaces/test_desktop_tk.py
	- Chart-Render/Clear-Integration im Controller-Pfad
	- Tk-App-Methoden/Dialogfluss
	- Launcher-Verkabelung
- tests/unit/test_packaging_contract.py
	- pyproject Script-Metadaten
	- Makefile Install-Contract (`python -m pip`)

Vollstaendige Gates (nach finalem Stand):
- `python -m ruff check .`
	- Ergebnis: PASS
- `python -m mypy src tests`
	- Ergebnis: PASS (Success: no issues found in 135 source files)
- `python -m pytest`
	- Ergebnis: 356 passed
	- Coverage: 92.50% (Gate >= 90% bestanden)

Explizit unveraenderte geschuetzte Dateien:
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

Praktischer Windows-Chart-Test (manuell):
1. `python -m elliottwaver` starten.
2. In der Desktop-UI `Datei auswaehlen` klicken.
3. `engineering/testdata/swing_e2e_100.csv` laden.
4. `Analyse starten` ausfuehren.
5. Erwartung: Ergebnis-/Forecast-/Projektionstexte sichtbar und Candlestick-Chart sichtbar.
6. Chart-Bedienung pruefen: Pan links/rechts, Zoom +/-, dann `Reset`.

## 17. EP-04 Visuelle Abschlussnachpruefung (gezielt)

Status:
- Nachpruefung abgeschlossen, nachgewiesene Probleme korrigiert.

1) Ursache der "horizontalen Candles":
- Befund ist datengetrieben, kein mathematischer Render-Fehler.
- Messung auf `engineering/testdata/swing_e2e_100.csv` (100 Zeilen):
	- Preisbereich gesamt: `low_min=100.0`, `high_max=1320.0`, Spanne `1220.0`
	- Candle-Body: `min=0.0`, `median=1.0`, `max=5.0`
	- Wick-Spanne (`high-low`): `min=2.0`, `median=3.0`, `max=7.0`
	- `zero_body_count=50`, `body<=2_count=99`
- Interpretation: Sehr kleine Bodies/Wicks relativ zur Gesamtspanne fuehren visuell zu kurzen Strich-Koerpern, obwohl die Skalierung korrekt ist.

2) Gezielte Korrektur (nachgewiesenes Layoutproblem):
- Desktop-Oberflaeche auf groessenveraenderbares Vertical-Pane-Layout umgestellt.
- Analysefelder und Chart liegen jetzt in getrennten, resizablen Pane-Bereichen; Chartflaeche kann aktiv vergroessert werden.
- Datei:
	- `src/elliottwaver/interfaces/desktop_tk.py`

3) Fachpruefung Rendering (Skalierung/Koerper/Dochte/Zeitachse/Viewport):
- Deterministische Tests erweitert fuer:
	- Preis-Mapping und Chronologie
	- Mindestkoerperhoehe bei Flat-Body
	- Viewport-Grenzen (Pan/Zoom-Clamp)
	- Reset-Verhalten zurueck auf initiales Sichtfenster
	- Layout-Pane-Existenz in der Tk-App
- Dateien:
	- `tests/unit/interfaces/test_chart_tk.py`
	- `tests/unit/interfaces/test_desktop_tk.py`

4) Verifikation Normal- vs. grosse Fenstergroesse:
- Technischer Tk-Messlauf (nicht-interaktiv) nach Layout-Fix:
	- `chart_height_normal=198` bei `940x640`
	- `chart_height_large=302` bei `1400x900`
- Ergebnis: Chartflaeche waechst mit Fenstergroesse und ist nicht mehr auf einen abgeschnittenen Restbereich reduziert.

5) Schutz-/Scope-Konformitaet:
- Keine Aenderung an ForecastEngine, ProjectionEngine oder Swing-Algorithmus.
- Geschuetzte Dateien unveraendert:
	- `tests/unit/application/test_context_service.py`
	- `tests/unit/domain/context/test_elliott_context.py`

6) Vollstaendige Gates nach Nachpruefung:
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> 359 passed
- Coverage -> `92.56%` (Gate >= 90% bestanden)

Einziger reproduzierbarer Windows-Chart-Test (EP-04):
1. `python -m elliottwaver`
2. `engineering/testdata/swing_e2e_100.csv` laden
3. `Analyse starten`
4. Fenster auf normale Groesse lassen (ca. `940x640`), dann vergroessern/maximieren
5. Erwartung:
	- Analyse bleibt erfolgreich (Status abgeschlossen)
	- Chart ist in beiden Groessen sichtbar
	- Chartbereich vergroessert sich mit Fenstergroesse (resizable Pane)
6. Bedienung pruefen: mehrfach `+`, `-`, `<`, `>`, danach `Reset`

## 18. EP-05 Abschluss (DEF-010, DEF-016, CHART-003)

Status:
- EP-05 fuer den freigegebenen Scope ist umgesetzt und technisch verifiziert.

Umsetzung CHART-003 (Swing-/Pivot-Visualisierung):
- Die bestehende Chart-Komponente wurde um Overlay-Rendering erweitert, ohne neue Swing-Erkennung in der UI einzufuehren.
- Datenquelle bleibt ausschliesslich der produktive CHART-001-Datenvertrag.
- Darstellungen:
	- bestaetigte Swing-Highs/-Lows mit unterscheidbaren Markierungen
	- Verbindung bestaetigter Swing-Punkte in chronologischer Reihenfolge
	- Pivot-Punkte getrennt von bestaetigten Swings
- Koordinatenzuordnung erfolgt exakt ueber Candle-Timestamp + Preis-Mapping.
- Look-ahead-Schutz: nur Pivot-IDs aus bestaetigten Swings werden als bestaetigte Swing-Marker gezeichnet.
- Zoom/Pan/Reset fuehren alle Overlays konsistent mit.
- Hauptthread-Regel unveraendert: alle Tk-Operationen bleiben main-thread-only.
- Datei:
	- `src/elliottwaver/interfaces/chart_tk.py`

Umsetzung DEF-010 (reproduzierbare Dependencies):
- Constraints-Strategie eingefuehrt (kein zweites konkurrierendes Lock-Tool):

## 20. EP-07 Abschluss (CHART-004, DEF-001, DEF-014)

Status:
- EP-07 Scope umgesetzt und lokal technisch verifiziert.

### CHART-004 - Elliott-Wellen, Fibonacci und Forecast-Visualisierung

Geaenderte Produktionsdateien:
- `src/elliottwaver/application/chart_contract.py`
- `src/elliottwaver/interfaces/chart_tk.py`

Umsetzung:
- Chart-Datenvertrag um explizite, bereits selektierte Wellen erweitert:
	- `ChartWaveAnchor`, `ChartWave`, `TimeframeChartData.selected_waves`
	- Ableitung ausschliesslich aus `selection_result.selected_candidates` der Analyse.
- Label-Regeln ohne Heuristik:
	- `1-5` nur bei `impulse` mit genau 5 Swings.
	- `A-B-C` nur bei `corrective` mit genau 3 Swings.
	- sonst keine Wellenlabels.
- Keine kuenstliche Wellenzaehlung:
	- fehlende oder nicht sichtbare Anker werden nicht durch Swing-Punkte ersetzt.
- Chart-Renderer um Overlays erweitert:
	- selektierte Wellenlinien und Wellenlabels
	- Fibonacci-Ziellinien inkl. Ratio/Preis-Beschriftung
	- primaere/alternative Szenario-Annotation aus echten Forecast-Szenarien
- Visuelle Trennung:
	- Candles, bestaetigte Swings, Wellenoverlays und Projektionen getrennt gezeichnet.
- Look-ahead-Schutz:
	- bestehender Pivot/Swing-Confirmationschutz bleibt aktiv.
	- keine unbestaetigten Pivot-Punkte als bestaetigte Wellenmarker.
- Zoom/Pan/Reset:
	- alle neuen Overlays viewport-synchron.
- Mainthread-Sicherheit:
	- Rendering/Interaktion bleiben im Tk-Mainthread; keine Worker-Tk-Zugriffe.

Nicht geaendert:
- ForecastEngine
- ProjectionEngine
- Swing-Algorithmus

### DEF-001 - Governance-Konsistenz

Geaenderte Dokumente:
- `PROJECT_MANIFEST.md`
- `docs/project/status/CURRENT_STATUS.md`
- `docs/project/ROADMAP.md`
- `docs/project/METRICS.md`
- `docs/project/DECISIONS.md`

Umsetzung:
- Widersprueche mit dem tatsaechlichen Stand aufgeloest.
- Rollen der Governance-Dokumente explizit getrennt (Manifest/Status/Roadmap/Metrics/Decisions).
- Historische Informationen beibehalten und als historisch markiert.
- Offenes EP-06-Gate (echte GitHub-Actions-Matrix) explizit erhalten.
- Keine unbelegten Aussagen ueber ausgefuehrte GitHub-CI-Laeufe aufgenommen.

### DEF-014 - Architekturentscheidungen als ADR

Neue ADRs:
- `docs/adr/0002-desktop-controller-view-separation.md`
- `docs/adr/0003-desktop-thread-queue-after-model.md`
- `docs/adr/0004-chart-contract-and-rendering-boundary.md`
- `docs/adr/0005-dependency-ci-packaging-strategy.md`

Index-Integration:
- `docs/project/DECISIONS.md` auf ADR-Links aktualisiert.

### Neue/aktualisierte Tests

Geaenderte Testdateien:
- `tests/unit/application/test_chart_contract.py`
- `tests/unit/interfaces/test_chart_tk.py`
- `tests/unit/test_governance_contract.py` (neu)

Abgedeckte EP-07-Faelle:
- korrekte Zuordnung von Wellenlabels zu vorhandenen Ankern
- Verhalten bei fehlenden/mehrdeutigen Wellenankern
- Fibonacci-Ratio-/Preis-Mapping
- Primaer-/Alternativszenario-Annotation

## 21. DEF-EP10-004 finale Architekturkorrektur

Status:
- DEF-EP10-004 ist im freigegebenen Scope final korrigiert und technisch verifiziert.

Ausgangsfehler (vor Korrektur):
- Forecast-Nichtverfuegbarkeit wurde im Presenter ueber Exception-Textvergleich gesteuert.
- Fallback startete eine zweite Analyseausfuehrung.
- Dadurch wurden CSV-Import, Swing/Pivot/Elliott-Pipeline und Analyseorchestrierung erneut ausgefuehrt.

Finale Architekturentscheidung:
- Die fachliche Entscheidung "Forecast ja/nein" liegt in der Application-Schicht.
- `AnalysisApplication.run` bleibt streng/unveraendert (bestehende Semantik fuer bestehende Aufrufer).
- Neu: `AnalysisApplication.run_with_optional_forecast` fuehrt Analyse genau einmal aus und erzeugt Forecast nur bei strukturiertem Zustand `AnalysisStage.COMPLETED`.
- Bei nicht forecast-faehigem Analysezustand wird ein semantisch valides leeres `ForecastResult` geliefert (keine kuenstlichen Szenarien/Projektionen/Confidence).
- Der Desktop-Presenter startet keinen zweiten Analysepfad und verwendet keine Exception-Stringvergleiche mehr.

Local-First-Auswirkung:
- CSV wird pro produktivem Lauf genau einmal gelesen.
- Analyse-Pipeline wird pro produktivem Lauf genau einmal ausgefuehrt.
- Forecast wird nur dann ausgefuehrt, wenn fachlich zulaessig.

Geaenderte Produktionsdateien:
- `src/elliottwaver/application/analysis_application.py`
- `src/elliottwaver/interfaces/desktop_tk.py`
- `src/elliottwaver/bootstrap/analysis_application_factory.py`
- `src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py`

Geaenderte Testdateien:
- `tests/unit/application/test_analysis_application.py`
- `tests/unit/interfaces/test_desktop_tk.py`

Zentrale Testnachweise (neu/angepasst):
- Application-Orchestrierung (einmalige Analyse, optionaler Forecast, Reuse derselben AnalysisResponse):
	- `tests/unit/application/test_analysis_application.py`
- Desktop-Regressionsnachweise fuer produktive Aufrufzaehlungen, Fehlerklassifikation, Teilresultatdarstellung und Sequenzwechsel komplett/partial/komplett:
	- `tests/unit/interfaces/test_desktop_tk.py`

Produktiver E2E-Nachweis (ohne gemockte Analyse-/Forecast-Ergebnisse):
- Datensatz: `engineering/testdata/candlestick_patterns_e2e.csv`
	- Calls: CSV-Read=1, Analyze=1, Forecast=0
	- Candles=24, Pivots=9, Swings=8, Candlestick-Patterns=16
	- Elliott-Selektion=0, Analysezustand=`confluence`
	- Forecast verfuegbar=false, Confidence="-", Fibonacci-Projektionen=0
	- S/R-Zonen=9, Chart verfuegbar=true
	- UI-Status="Analyse abgeschlossen - Teilergebnisse verfuegbar"
	- UI-Forecast-Hinweis gesetzt
	- Pattern-Bestaetigungsstatus: nur `unknown`

- Datensatz: `engineering/testdata/swing_e2e_100.csv`
	- Calls: CSV-Read=1, Analyze=1, Forecast=1
	- Candles=100, Pivots=98, Swings=97, Candlestick-Patterns=0
	- Elliott-Selektion=1, Analysezustand=`completed`
	- Forecast verfuegbar=true, Confidence vorhanden, Fibonacci-Projektionen=2
	- S/R-Zonen=98, Chart verfuegbar=true
	- UI-Status="Analyse abgeschlossen"
	- Forecast basiert auf derselben AnalysisResponse-Instanz wie die Analyseausgabe

Negativnachweise:
- DomainError mit Forecast-Text triggert keinen Sonderpfad und bleibt Fehler.
- Unerwartete Forecast-DomainErrors werden nicht als regulaere Nichtverfuegbarkeit verschleiert.
- Ungueltige CSV-Daten bleiben Fehler.

Qualitaets-Gates (finaler Stand dieses Auftrags):
- `python -m ruff format --check .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS (Success: no issues found in 141 source files)
- `python -m pytest` -> 436 passed
- Coverage -> 92.56% (Gate >= 90% bestanden)

Explizite Zusatznachweise:
- EP-09 Regression: `tests/unit/domain/trend_hierarchy/test_trend_hierarchy.py` -> 7 passed
- EP-DEF-10 Regression: selektiver Lauf in `tests/unit/interfaces/test_desktop_tk.py` (produktive Pfade + Call-Counter + Switching) -> 5 passed
- Temporale Kausalitaet: selektive Laeufe in `tests/unit/interfaces/test_chart_tk.py` und `tests/unit/interfaces/test_desktop_tk.py` (temporal/confirmation/semantics) -> 2 passed
- Startup-Test: `tests/unit/test_main_entrypoint.py` -> 1 passed

Schutz- und Integritaetsnachweise:
- Vorher-Baseline: `engineering/_audit/sha256_pre_def_ep10_004_finalfix_20261127_230433.json`
- Nachher-Vergleich: `engineering/_audit/sha256_post_compare_def_ep10_004_finalfix_20261127_230952.json`
- Unveraendert nach SHA: beide Master-Control-Dateien, geschuetzte Tests, `test_market_data.csv`, beide produktiven E2E-Testdaten.

Verbleibende Einschraenkungen:
- Visuelle Abnahme bleibt Product-Owner-/Architektur-Review-aktivitaet.
- Produktive temporale Signalbestaetigung bleibt separat offen.
- Zeit-/Preiskoordinaten und Overlay-Clipping
- Zoom/Pan/Reset mit Overlays
- Mainthread-Sicherheit (bestehende Chart-Mainthread-Guards)
- Governance-/ADR-Konsistenz (automatisierbar)

### Validierung

Gezielte EP-07-Tests:
- `python -m pytest --no-cov tests/unit/application/test_chart_contract.py tests/unit/interfaces/test_chart_tk.py tests/unit/test_governance_contract.py`
	- Ergebnis: 34 passed

Vollstaendige Gates (nach EP-07):
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> PASS (379 passed)
- Coverage: 92.57% (>=90% Gate bestanden)

### Schutzregeln

Unveraendert belassen:
- `tests/unit/application/test_context_service.py`
- `tests/unit/domain/context/test_elliott_context.py`

### Verbleibende Risiken

- Wellenlabels werden bewusst nur bei eindeutig ableitbarer Struktur gesetzt; bei anderen Strukturen bleiben Labels leer (kein heuristisches Auffuellen).
- Forecast-Szenarien enthalten keine expliziten Zeitpfade; daher werden sie als Szenario-Annotation und nicht als kuenstliche Zukunftslinie gerendert.
- Offenes Release-Gate aus EP-06 bleibt bestehen: echte GitHub-Actions-Matrixausfuehrung ist weiterhin ausstehend.

## 19. EP-06 Abschliessende Release-Verifikation (nur technische Abnahme)

Status:
- Technische Release-Abnahme lokal ausgefuehrt.
- Scope nur EP-06 (Packaging/CI/Constraints), keine EP-07-Arbeiten.

Tatsaechlich ausgefuehrte Pruefungen (lokal):
1. Wheel-Build
- `python -m pip install -c constraints/dev.txt build==1.3.0`
- `python -m build --wheel`
- Ergebnis: PASS (`dist/elliottwaver-0.1.0-py3-none-any.whl` gebaut)

2. Isolierte Installation in neuer venv mit vorgesehenen Constraints
- Neue venv: `.wheel-release-verify-venv`
- Installation: `python -m pip install -c constraints/runtime.txt dist/<wheel>.whl`
- Ergebnis: PASS

3. Artefakt-Sanity
- `python -m pip check` in `.wheel-release-verify-venv`
- Ergebnis: PASS (`No broken requirements found.`)

4. Wheel-Smoke und CLI-Help
- `python engineering/scripts/wheel_smoke.py` in `.wheel-release-verify-venv`
- `python -m elliottwaver --help` in `.wheel-release-verify-venv`
- Ergebnis: PASS
- Nachgewiesener Defekt und Behebung:
	- Vorher unterstuetzte `src/elliottwaver/__main__.py` kein `--help` und startete direkt GUI.
	- Korrektur innerhalb Packaging-Scope: minimale `argparse`-CLI in `src/elliottwaver/__main__.py`.
	- Verhalten jetzt: `--help` beendet erfolgreich ohne GUI-Start.

5. Workflow-Konfiguration (statisch lokal geprueft)
- Geprueft: `.github/workflows/quality.yml`
- Ergebnis:
	- OS-Matrix in `quality` und `wheel-smoke`: `ubuntu-latest`, `windows-latest`
	- constraints-basierte Installation vorhanden
	- Linux headless-Testschritt vorhanden (`xvfb-run -a python -m pytest`)
	- Wheel-Smoke-Schritte vorhanden (build, isolated venv, pip check, smoke script)

6. Constraints-Konsistenz inkl. transitiver Pins (lokal nachgewiesen)
- Runtime-Pins (`constraints/runtime.txt`) gegen installierte Versionen in `.wheel-release-verify-venv` geprueft: alle Pins OK.
- Dev-Pins (`constraints/dev.txt`) gegen installierte Versionen in `.venv` geprueft: alle Pins OK.
- Wichtige Einschraenkung:
	- Nachgewiesen ist Konsistenz fuer diese lokale Windows-Umgebung.
	- Eine vollstaendige plattformuebergreifende Reproduzierbarkeit (insb. Linux-Resolverpfad) ist ohne tatsaechlichen GitHub-Actions-Lauf nicht final bewiesen.

Betroffene Korrekturdatei in dieser Abnahme:
- `src/elliottwaver/__main__.py`

Betroffene Tests (nach Korrektur):
- `python -m pytest --no-cov tests/unit/test_main_entrypoint.py tests/unit/test_packaging_contract.py`
	- Ergebnis: 8 passed

Vollstaendige Quality-Gates (nach Korrektur, lokal):
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> PASS (371 passed, Coverage 92.66%)

Geschuetzte Dateien unveraendert:
- tests/unit/application/test_context_service.py
- tests/unit/domain/context/test_elliott_context.py

GitHub Actions Ausfuehrungsstatus:
- Lokal nur Konfiguration und technische Ausfuehrbarkeit geprueft.
- Echter Matrix-Lauf in GitHub Actions in dieser Abnahme NICHT ausgefuehrt.

Verbleibende Risiken:
- Finale Linux-Wheel-Smoke-Ausfuehrung bleibt bis zum realen GitHub-Actions-Lauf ausstehend.
- Reproduzierbarkeit ist lokal nachgewiesen, aber nicht als vollstaendig plattformuebergreifend verifiziert auszuweisen.
	- Runtime-Pins: `constraints/runtime.txt`
	- Dev-Pins + Runtime-Verweis: `constraints/dev.txt`
- Installationspfad auf constraints-basiertes `python -m pip` umgestellt:
	- `Makefile`
	- `README.md`

## 22. EP-DEF-10 Abschluss und strategische Master-Control-Aktualisierung

Status:
- Technische und visuelle Abnahme von EP-DEF-10 sind erfolgt.
- Produktive temporale Signalbestaetigung bleibt offen.
- Git-Versionierung bleibt ausstehend bis separate Freigabe.

Freigegebener Dokumentationsscope dieses Auftrags:
- `ELLIOTTWAVER_MASTER_CONTROL.md` (Repository-Root) aktualisiert.
- `engineering/HANDOVER.md` aktualisiert.

Nicht geaendert in diesem Auftrag:
- Keine produktiven Python-Dateien.
- Keine bestehenden Tests.
- Keine Testdaten.
- Keine Audit-Artefakte.
- `.github/ELLIOTTWAVER_MASTER_CONTROL.md` unveraendert (leer belassen).

Ergaenzte strategische Inhalte in der Root-Master-Control:
- EP-DEF-10 Abschlussstatus und Qualitaetsstand (436 Tests, 92.56% Coverage, Ruff/MyPy/E2E PASS).
- Fuehrende Governance-Rolle der Root-Master-Control.
- Verbindliche Architekturprinzipien (Local First, Validation First, Deterministic First, Modular First, Resource Efficient, AI Ready, Cloud Ready, Cloud Optional, Scale on Demand, Human in Control, Safety First).
- Lokaler Entwicklungs-/Betriebsfokus mit Referenzhardware (i3-1215U, ~8 GB RAM, iGPU).
- Strategisches Marktuniversum (~35 Basiswerte, konfigurierbar).
- Multi-Timeframe-Zielarchitektur (bis zu 7 Zeitebenen, bis zu 245 Kombinationen, inkrementell/ressourcenschonend).
- Command-Center-Designreferenz inkl. Profilvorschlaege als Zielbild.
- Strategische Indikator-/Ampellogik und Bewertungsgrenzen.
- Strategische Anwendungsbereiche als Roadmap-Zielbild.
- Lokale Agentenarchitektur als langfristige Zielrichtung.
- Verbindliche fachliche Voraussetzungen vor produktiver Signalnutzung.
- Langfristige Validierungsstrategie (Phasen A-F).

Sicherheits-/Git-Pruefung in diesem Auftrag:
- Branch: `feature/ep10-candlestick-patterns`.
- HEAD: `1a98f88bc8266caac2ba4d729d9747a2194101f4`.
- Git-Index blieb leer.

Hinweis:
- Die Dateizuordnung fuer spaetere Git-Freigabe (EP-DEF-10 vs. geschuetzt/fremd/audit) wurde explizit als separater Abschlussbericht im Chat ausgegeben und nicht als Commit-Vorbereitung ausgefuehrt.

Umsetzung DEF-016 (Formatter-Konsolidierung):
- Black aus Dev-Dependencies entfernt.
- `[tool.black]`-Konfiguration entfernt.
- Ruff bleibt einziger Formatter-Standard.
- Makefile-Targets bereinigt (`format` nur Formatierung, `fix` fuer Lint-Fixes).
- Datei:
	- `pyproject.toml`
	- `Makefile`

Ergaenzte/angepasste Tests:
- `tests/unit/interfaces/test_chart_tk.py`
	- Swing-High-/Low-Mapping
	- Pivot-/Swing-Unterscheidung
	- Chronologische Verbindung
	- Preis-/Zeitkoordinaten
	- Zoom/Pan/Reset mit Overlays
	- Leere/unvollstaendige Overlay-Daten
	- Nicht bestaetigte Pivots (kein Leak als bestaetigte Swings)
	- Mainthread-/Lifecycle-Verhalten der View bleibt abgedeckt
- `tests/unit/test_packaging_contract.py`
	- Constraints-Dateien und Pins
	- Ruff-only Formatter-Standard
	- constraints-basierter Installationspfad

Vollstaendige Gates (EP-05):
- `python -m ruff format --check .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> 368 passed
- Coverage -> `92.65%` (Gate >= 90% bestanden)

Scope-/Schutzkonformitaet:
- Keine Aenderung an ForecastEngine, ProjectionEngine oder Swing-Algorithmus.
- Geschuetzte Dateien unveraendert:
	- `tests/unit/application/test_context_service.py`
	- `tests/unit/domain/context/test_elliott_context.py`

Verbleibendes Risiko:
- Constraints pinnen derzeit die direkten Runtime-/Dev-Werkzeugabhaengigkeiten. Fuer vollstaendige transitive Reproduzierbarkeit waere zusaetzlich ein strikt gepflegtes, voll aufgeloestes Lock-Artefakt erforderlich.

Ein reproduzierbarer Windows-Desktop-Test (EP-05):
1. `python -m pip install -c constraints/dev.txt -e ".[dev]"`
2. `python -m elliottwaver`
3. In der UI `engineering/testdata/swing_e2e_100.csv` laden und `Analyse starten`
4. Erwartung:
	- Candles sichtbar
	- bestaetigte Swing-Marker und Verbindungslinien sichtbar
	- Pivot-Marker separat sichtbar
	- Overlay bleibt bei `+`, `-`, `<`, `>` und `Reset` konsistent

## 21. EP-08 Finale Integrations- und Release-Abnahme

Status:
- Lokale technische Release-Abnahme: PASS
- GitHub-Actions-Matrix-Gate (realer Laufnachweis): OFFEN

### A) End-to-End-Funktionsverifikation (CSV -> Chart)

Ausgefuehrte Verifikationen:
- `python -m pytest --no-cov tests/unit/interfaces/test_desktop_tk.py tests/unit/application/test_chart_contract.py tests/unit/interfaces/test_chart_tk.py`
	- Ergebnis: PASS (66 passed)
- Produktiver Lauf gegen reale CSV (`engineering/testdata/swing_e2e_100.csv`) via `present_csv_analysis(...)`
	- Ergebnis: PASS
	- Nachweiswerte:
		- STATUS: `Analyse abgeschlossen`
		- CANDLES: `100`
		- SWINGS: `97`
		- PIVOTS: `98`
		- WAVES: `1`
		- SCENARIOS: `2`
		- FIB: `2`
		- NO_FAKE_PATHS: `True`

### B) Qualitaets-Gates und Packaging-Abnahme

Voll-Gates (lokal) ausgefuehrt:
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS (no issues found in 136 source files)
- `python -m pytest` -> PASS (379 passed)
- Coverage: `92.57%` (Gate >= 90% bestanden)

Wheel-/Installationspruefung (lokal) ausgefuehrt:
- `python -m build --wheel` -> PASS (`dist/elliottwaver-0.1.0-py3-none-any.whl`)
- frische venv `.wheel-ep08-verify-venv` erstellt
- `pip install -c constraints/runtime.txt <wheel>` -> PASS
- `pip check` -> PASS (`No broken requirements found.`)
- `python engineering/scripts/wheel_smoke.py` -> PASS
- `python -m elliottwaver --help` -> PASS

### C) GitHub-Actions-Gate (echter Matrix-Lauf)

Befund:
- Remote ist gesetzt (`origin https://github.com/zoran-jpg/ElliottWaver.git`).
- In der aktuellen Umgebung ist `gh` nicht installiert (`CommandNotFoundException`).
- Damit konnte kein belastbarer Nachweis eines echten Linux/Windows-GitHub-Actions-Laufs abgerufen werden.

Bewertung:
- Gate-Status: OFFEN (nicht fehlgeschlagen, aber nicht nachgewiesen).

### D) Scope-/Schutzkonformitaet

- Keine neuen Produktivfeatures im Rahmen EP-08 implementiert.
- Fokus ausschliesslich auf finaler Integration, Gates, Packaging und Nachweislage.
- Geschuetzte Dateien wurden in dieser Abnahme nicht angepasst:
	- `tests/unit/application/test_context_service.py`
	- `tests/unit/domain/context/test_elliott_context.py`

### E) Erforderliche Benutzeraktion (genau eine)

- Fuer die finale Schliessung des offenen CI-Gates ist ein echter GitHub-Actions-Lauf auf dem Ziel-Branch erforderlich.
- Autorisierte Befehle (nur Benutzer ausfuehren):
	- `git add -A`
	- `git commit -m "EP-08 final integration and release acceptance evidence"`
	- `git push origin main`

Danach den Workflow-Lauf in GitHub Actions bestaetigen (Linux/Windows-Matrix gruen) und den Gate-Status in diesem Handover auf `GESCHLOSSEN` setzen.

## 22. EP-08 Letzte Release-Sicherheitspruefung

Status:
- READY fuer kontrolliertes, explizites Staging (kein pauschales Staging).

Rahmen und Methode:
- Master-Control und bestehender Handover erneut gelesen.
- Release-Kandidaten direkt aus Git und Dateisystem ermittelt:
	- tracked modified: `git diff --name-only`
	- untracked: `git ls-files --others --exclude-standard`
- Verbindliche Ausschluesse angewendet:
	- `tests/unit/application/test_context_service.py`
	- `tests/unit/domain/context/test_elliott_context.py`
	- `ELLIOTTWAVER_MASTER_CONTROL.md`
	- `.github/ELLIOTTWAVER_MASTER_CONTROL.md`
	- `test_market_data.csv`

Automatische Allowlist-Pruefung:
- ALLOW_COUNT: 75
- DUP_COUNT: 0
- MISSING_COUNT: 0
- AMBIGUOUS_BASENAME_GROUPS: 9
	- Hinweis: erwartbar durch wiederkehrende Dateinamen wie `__init__.py`; durch vollstaendige Repo-Pfade nicht mehrdeutig.

### Maschinenpruefbare Release-Allowlist (vollstaendige Repo-relative Pfade)

1. `.github/workflows/quality.yml`
2. `.gitignore`
3. `constraints/dev.txt`
4. `constraints/runtime.txt`
5. `docs/adr/0002-desktop-controller-view-separation.md`
6. `docs/adr/0003-desktop-thread-queue-after-model.md`
7. `docs/adr/0004-chart-contract-and-rendering-boundary.md`
8. `docs/adr/0005-dependency-ci-packaging-strategy.md`
9. `docs/project/DECISIONS.md`
10. `docs/project/METRICS.md`
11. `docs/project/MS-015-DESKTOP-MVP.md`
12. `docs/project/ROADMAP.md`
13. `docs/project/status/CURRENT_STATUS.md`
14. `engineering/HANDOVER.md`
15. `engineering/scripts/wheel_smoke.py`
16. `engineering/testdata/swing_e2e_100.csv`
17. `Makefile`
18. `PROJECT_MANIFEST.md`
19. `pyproject.toml`
20. `README.md`
21. `src/elliottwaver/__main__.py`
22. `src/elliottwaver/application/__init__.py`
23. `src/elliottwaver/application/analysis_application.py`
24. `src/elliottwaver/application/chart_contract.py`
25. `src/elliottwaver/application/context_service.py`
26. `src/elliottwaver/application/forecast/__init__.py`
27. `src/elliottwaver/application/forecast/forecast_engine.py`
28. `src/elliottwaver/bootstrap/__init__.py`
29. `src/elliottwaver/bootstrap/analysis_application_factory.py`
30. `src/elliottwaver/domain/forecast/__init__.py`
31. `src/elliottwaver/domain/forecast/forecast_result.py`
32. `src/elliottwaver/domain/forecast/forecast_scenario.py`
33. `src/elliottwaver/domain/forecast/projection_quality.py`
34. `src/elliottwaver/domain/forecast/projection_target.py`
35. `src/elliottwaver/domain/forecast/scenario_type.py`
36. `src/elliottwaver/domain/projection/__init__.py`
37. `src/elliottwaver/domain/projection/fibonacci_level.py`
38. `src/elliottwaver/domain/projection/fibonacci_projection.py`
39. `src/elliottwaver/domain/projection/fibonacci_projection_engine.py`
40. `src/elliottwaver/domain/projection/projection_direction.py`
41. `src/elliottwaver/domain/projection/projection_input.py`
42. `src/elliottwaver/infrastructure/__init__.py`
43. `src/elliottwaver/infrastructure/analysis/__init__.py`
44. `src/elliottwaver/infrastructure/analysis/runtime_ports.py`
45. `src/elliottwaver/infrastructure/analysis/swing_preparation_adapter.py`
46. `src/elliottwaver/infrastructure/market_data/__init__.py`
47. `src/elliottwaver/infrastructure/market_data/csv_market_data_provider.py`
48. `src/elliottwaver/interfaces/__init__.py`
49. `src/elliottwaver/interfaces/analysis.py`
50. `src/elliottwaver/interfaces/chart_tk.py`
51. `src/elliottwaver/interfaces/desktop_tk.py`
52. `tests/unit/application/forecast/test_forecast_engine.py`
53. `tests/unit/application/test_analysis_application.py`
54. `tests/unit/application/test_chart_contract.py`
55. `tests/unit/bootstrap/test_analysis_application_factory.py`
56. `tests/unit/domain/forecast/helpers.py`
57. `tests/unit/domain/forecast/test_forecast_result.py`
58. `tests/unit/domain/forecast/test_forecast_scenario.py`
59. `tests/unit/domain/forecast/test_projection_quality.py`
60. `tests/unit/domain/forecast/test_projection_target.py`
61. `tests/unit/domain/forecast/test_scenario_type.py`
62. `tests/unit/domain/projection/test_fibonacci_level.py`
63. `tests/unit/domain/projection/test_fibonacci_projection.py`
64. `tests/unit/domain/projection/test_fibonacci_projection_engine.py`
65. `tests/unit/domain/projection/test_projection_direction.py`
66. `tests/unit/domain/projection/test_projection_input.py`

## 23. EP-DEF-12 PHASE D - Dokumentationsabnahme (2026-11-28)

Status:
- EP-DEF-12 technisch akzeptiert.
- Git-Integration/Merge ausstehend (separate Freigabe erforderlich).
- Kein neues Engineering Package gestartet.

Dokumentationsscope dieses Schritts:
- `ELLIOTTWAVER_MASTER_CONTROL.md`
- `docs/project/status/CURRENT_STATUS.md`
- `docs/project/ROADMAP.md`
- `engineering/HANDOVER.md`

Verifizierter technischer Qualitaetsstand:
- Gesamt: 516 Tests bestanden.
- Coverage: 92,77 Prozent.
- Ruff Format Check: 147 Dateien bereits formatiert.
- Ruff Check: PASS.
- MyPy: PASS (146 Dateien).

Verbindliche Vertrags- und Defektnachweise:
- T01-T40: vollstaendig nachgewiesen.
- K01-K40: vollstaendig nachgewiesen.
- DEF-EP12-001 bis DEF-EP12-006: behoben.

Bestaetigte finale Regressionstests (tatsaechliche Namen und Assertions):
- T03 Testname: `test_load_candle_records_reports_line_when_adapter_forces_opened_at_mismatch`.
- T03 Assertion: `pytest.raises(DomainError, match="Temporal semantics opened_at mismatch in CSV line 2")`.
- T10 Testname: `test_load_candle_records_reports_line_for_invalid_is_closed_value`.
- T10 Assertions: `pytest.raises(DomainError, match="Invalid is_closed value")` plus `assert "CSV line 2" in str(error_info.value)`.
- T29 Testname: `test_legacy_and_record_views_return_identical_candles`.
- T29 Assertion: `assert tuple(candles) == tuple(record.candle for record in records)`.
- T31 Testname A: `test_duplicate_rules_legacy_compatible_are_order_invariant_per_instance`.
- T31 Assertion A: identische Endzeit in beiden Call-Reihenfolgen und identische Candle-Mengenlaenge.
- T31 Testname B: `test_duplicate_rules_contradictory_are_order_invariant_per_instance`.
- T31 Assertion B: in beiden Call-Reihenfolgen jeweils `DomainError` mit Match `contradictory temporal metadata`.
- T39 Testname: `test_multiple_sequential_legacy_candles_keep_unknown_temporal_semantics`.
- T39 Assertions: fuer alle sequenziellen Legacy-Records `closed_at is None`, `available_at is None`, `is_closed is None`, Status `UNKNOWN`.

Integritaets- und Grenzbefunde:
- Historischer SHA256-Ersatznachweis: 13/13 vorhanden.
- Urspruengliche EP12-Baseline: nicht separat nachgewiesen.
- Fingerprint-Grenzen bestehen fort.
- Keine verbindliche Thread-Sicherheitsgarantie.

Offene fachliche Anschlussbereiche (nicht Teil dieser Abnahme):
- Produktive as_of-Integration bleibt offen.
- Kausale Pivot-/Swing-Erkennung bleibt offen.
- Keine Behauptung systemweiter Lookahead-Freiheit.

Roadmap-Entscheidung:
- Roadmap V3.0 bleibt unveraendert.
67. `tests/unit/infrastructure/analysis/test_runtime_ports.py`
68. `tests/unit/infrastructure/analysis/test_swing_preparation_adapter.py`
69. `tests/unit/infrastructure/market_data/test_csv_market_data_provider.py`
70. `tests/unit/interfaces/test_analysis_exports.py`
71. `tests/unit/interfaces/test_chart_tk.py`
72. `tests/unit/interfaces/test_desktop_tk.py`
73. `tests/unit/test_governance_contract.py`
74. `tests/unit/test_main_entrypoint.py`
75. `tests/unit/test_packaging_contract.py`

### Ausschluss- und Hygienepruefung

Explizit ausgeschlossen:
- `tests/unit/application/test_context_service.py` (geschuetzt)
- `tests/unit/domain/context/test_elliott_context.py` (geschuetzt)
- `ELLIOTTWAVER_MASTER_CONTROL.md` (lokal, nicht freigegeben)
- `.github/ELLIOTTWAVER_MASTER_CONTROL.md` (lokal, nicht freigegeben)
- `test_market_data.csv` (lokale Testdatei)

.gitignore-Pruefung und Nachbesserung:
- Nachgewiesener Bedarf: grosse lokale Wheel-Venvs waren untracked und damit potenziell stagiersensitiv.
- Ergaenzt in `.gitignore`:
	- `.wheel-ep08-verify-venv/`
	- `.wheel-release-verify-venv/`
	- `.wheel-smoke-venv/`
- Verifikation: `WHEEL_VENV_UNTRACKED_COUNT=0`.

### Diff-Pruefung bereits versionierter Dateien

Alle aktuell versionierten geaenderten Dateien vollstaendig geprueft.
Ergebnis:
- Keine ungeklaerten inhaltlichen Fremdartefakte in den Release-Kandidaten erkannt.
- Zwei geschuetzte Testdateien sind lokal geaendert, bleiben aber strikt ausserhalb der Allowlist.
- Umfangreiche Governance-Umschreibungen sind vorhanden, aber inhaltlich konsistent mit EP-Historie und Handover.

### Workflow-/Constraints-Korrektur (EP-08 Safety)

Datei:
- `.github/workflows/quality.yml`

Korrektur:
- Wheel-Smoke installiert das gebaute Wheel nun auch in der isolierten venv mit Runtime-Constraints:
	- Linux: `python -m pip install -c constraints/runtime.txt dist/*.whl`
	- Windows: `python -m pip install -c constraints/runtime.txt <wheel>`

Vereinbarkeit:
- Konsistent mit bestehender Packaging-Strategie und lokalem Release-Verifikationspfad.

### Re-Validierung nach Korrektur

Gezielte Tests:
- `python -m pytest --no-cov tests/unit/test_packaging_contract.py tests/unit/test_main_entrypoint.py`
	- Ergebnis: 8 passed

Vollstaendige Quality-Gates:
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> PASS (379 passed)
- Coverage: 92.57%

### Branch-/Remote-Risiko-Pruefung (ohne Branch-Wechsel)

- Branch: `main`
- HEAD: `0eb2795e1134e4bda4f5fe414a624b7e17efd27a`
- Upstream: `origin/main`
- Remote gesetzt: `origin https://github.com/zoran-jpg/ElliottWaver.git`

Erkannte Risiken:
- Working tree weiterhin bewusst dirty; daher nur streng explizites Staging gegen die obige 75-Pfade-Allowlist.
- Zeilenendungswarnungen (CRLF/LF) koennen Diffs aufblaehen, sind aber durch dateigenaue Allowlist beherrschbar.
- GitHub-Actions-Live-Gate weiterhin OFFEN bis zu einem echten gehosteten Matrix-Lauf.

## 23. EP-08 Kontrollierter lokaler Release-Commit

Commit-Status:
- Lokaler Commit erstellt auf Branch `release/ep08-preflight`.
- Commit: `2a5ab9b`
- Nachricht: `EP-08 validated integration and release candidate`
- Umfang: 75 Dateien, exakt gemaess Allowlist.

Index-Sicherheitspruefung vor Commit:
- Staged-Pfade gegen Allowlist: exakt (keine fehlenden, keine zusaetzlichen).
- Geschuetzte Tests ausgeschlossen:
	- `tests/unit/application/test_context_service.py`
	- `tests/unit/domain/context/test_elliott_context.py`
- Master-Control-Kopien ausgeschlossen:
	- `ELLIOTTWAVER_MASTER_CONTROL.md`
	- `.github/ELLIOTTWAVER_MASTER_CONTROL.md`
- Lokale Artefakte ausgeschlossen (u. a. Wheel-Venvs, lokale Testdatei).

Hinweis:
- Diese Handover-Notiz wurde nach dem Commit erstellt und ist bewusst nicht als zweiter Commit aufgenommen.

## 24. EP-09 Abschluss - Support/Resistance im bestehenden Chart

Status:
- Fachliche EP-09-Abnahme (technisch): PASS
- Offene visuelle Product-Owner-Abnahme unter Windows: AUSSTEHEND

Implementierte Funktionen:
- Deterministische Support-/Resistance-Zonenableitung aus bestaetigten Swing-Pivots.
- Mapping der Zonen in den unveraenderlichen Chart-Contract je Timeframe.
- Darstellung als dezente horizontalen Zonenbaender im bestehenden Candlestick-Chart.
- Ein-/Ausblendung ueber Checkbox `S/R Zonen` (Standardzustand: EIN).
- Kompatibilitaet mit bestehenden Navigationen (`+`, `-`, `<`, `>`, `Reset`).
- Bestehende Elliott-Wellen-, Fibonacci- und Szenario-Overlays bleiben aktiv.

Verwendete Berechnungsregeln:
- Eingaben fuer Zonen stammen ausschliesslich aus `prepared_swings` (damit nur bestaetigte Pivot-Punkte).
- Keine Lookahead-Nutzung ueber unbestaetigte Rohkerzen-Pivots; nicht in Swings enthaltene Pivots werden nicht verarbeitet.
- Support-Band: von Kerzentief bis Kerzenkoerper-Unterkante (`min(open, close)`).
- Resistance-Band: von Kerzenkoerper-Oberkante (`max(open, close)`) bis Kerzenhoch.
- Deduplizierung ueber Pivot-ID (ein Pivot erzeugt maximal einen Rohzonenbeitrag).
- Zusammenfassen benachbarter/ueberlappender Zonen pro Typ deterministisch (sortierte Aggregation, stabile Pivot-ID-Menge).
- Renderer positioniert Zonen ueber dieselbe Preis-Mapping-Funktion wie Candles/Overlays (konsistente Preisachse).

Geaenderte EP-09-Dateien:
- `src/elliottwaver/application/support_resistance.py`
- `src/elliottwaver/application/chart_contract.py`
- `src/elliottwaver/interfaces/chart_tk.py`
- `tests/unit/application/test_support_resistance.py`
- `tests/unit/application/test_chart_contract.py`
- `tests/unit/interfaces/test_chart_tk.py`
- `tests/unit/interfaces/test_desktop_tk.py`

Testergebnisse (aktueller Lauf):
- `python -m ruff format --check .` -> PASS (`139 files already formatted`)
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS (`no issues found in 138 source files`)
- `python -m pytest` -> PASS (`386 passed`)
- Coverage: `92.58%` (Gate >= 90% bestanden)

Separater Integrationstest mit Engineering-Fixture:
- Kommando: `present_csv_analysis(Path("engineering/testdata/swing_e2e_100.csv"))` (direkter Aufruf)
- Ergebnis:
	- `STATUS=Analyse abgeschlossen`
	- `ERROR=None`
	- `HAS_CHART=True`
	- `TIMEFRAME=1h`
	- `CANDLES=100`
	- `SWINGS=97`
	- `ZONES=98`
	- `ZONE_TYPES=['resistance', 'support']`

Bekannte Einschraenkungen:
- Das Domain-Modell fuehrt derzeit keinen expliziten `confirmed_at`-Zeitstempel pro Pivot/Swing; gearbeitet wird mit bestaetigten Swing-Pivots und deren Extremzeitstempel (`pivot.timestamp`).
- Die technische No-Lookahead-Bedingung ist ueber die bestaetigte Swing-Eingabe erfuellt, die gesonderte Darstellung eines expliziten Bestaetigungszeitpunkts ist jedoch nicht Teil des aktuellen Modells.

Offene visuelle Windows-Abnahme (Product Owner):
1. `python -m elliottwaver` starten.
2. Datei `engineering/testdata/swing_e2e_100.csv` laden und Analyse starten.
3. Pruefen: Candles, Swing-/Pivot-Overlays, Elliott/Fibonacci/Szenarien weiterhin sichtbar.
4. Checkbox `S/R Zonen` EIN/AUS schalten und pruefen, dass nur Zonen ein-/ausgeblendet werden.
5. Mit `+`, `-`, `<`, `>`, `Reset` interagieren und pruefen, dass Zonen/Overlays konsistent bleiben.
6. Ergebnis als visuell akzeptiert oder nachzubessern protokollieren.

### 24.1 EP-09 Visual Fix (Lesbarkeit) - 2026-11-21

Ursachenanalyse (vor Korrektur):
- Auf `engineering/testdata/swing_e2e_100.csv` entstanden `98` Zonen (`49` Support, `49` Resistance), weil praktisch jeder bestaetigte Pivot genau einen Zonenkandidaten erzeugte.
- Die grossflaechige Ueberdeckung entstand primaer durch Rendering (alle Zonen gleichzeitig, horizontale Vollbreite) und Zeichenreihenfolge: Zonen wurden ueber Candles gezeichnet.
- Beschriftung wurde fuer jede sichtbare Zone gezeichnet, was bei vielen Zonen zu starker visueller Verdichtung fuehrte.
- In dieser Fixture war Zonenbreite je Kandidat klein (`width=1`), d. h. die Hauptursache war nicht ein einzelner ueberbreiter Merge, sondern die gleichzeitige Anzeige vieler Bander.

Umgesetzte Korrekturen:
- Fachliche Kandidaten bleiben vollstaendig erhalten (keine Datenverluste im Chart-Contract).
- Anzeigeauswahl getrennt von Fachkandidaten:
	- Relevanzranking aus Beruehrungen (`touch_count`), Aktualitaet (`last_timestamp`) und Preisnaehe zum aktuellen Viewport-Rechtsrandpreis.
	- Sichtbarkeitslimit: maximal `5` Support + `5` Resistance gleichzeitig.
	- Zonen mit `last_timestamp` nach dem aktuellen Viewport-Rechtsrand werden im Viewport nicht angezeigt.
- Aggregation gehaertet:
	- Merge nur bei Ueberlappung und nur solange eine konfigurierbare Maximalbreite nicht ueberschritten wird (`DEFAULT_MAX_ZONE_WIDTH_RATIO=0.03`).
	- Dadurch wird transitive Ausweitung zu ueberbreiten Sammelzonen begrenzt.
- Rendering verbessert:
	- Zonen werden als Hintergrundband vor Candles gezeichnet.
	- Support in dezentem Tuerkis, Resistance in dezentem Orange, hohe Transparenzwirkung via `stipple`.
	- Kurzlabel auf `SUP xN`/`RES xN` reduziert.
	- Label-Drosselung bei engem vertikalem Abstand oder zu niedriger Bandhoehe.

Geaenderte Dateien (Visual Fix):
- `src/elliottwaver/application/support_resistance.py`
- `src/elliottwaver/interfaces/chart_tk.py`
- `tests/unit/application/test_support_resistance.py`
- `tests/unit/interfaces/test_chart_tk.py`

## 25. EP-10 Fortschritt - Candlestick Patterns (ohne Commit/Push)

Status:
- Technische Umsetzung im aktuellen Scope: PASS
- Git-Aktion: kein Commit, kein Push (gem. Vorgabe)

Umgesetzte Punkte:
- Neuer Domain-Baustein fuer deterministische Kerzenformations-Erkennung:
	- `src/elliottwaver/domain/patterns/candlestick_patterns.py`
	- `src/elliottwaver/domain/patterns/__init__.py`
- Mapping in den Chart-Vertrag erweitert um immutable Pattern-Payloads:
	- `src/elliottwaver/application/chart_contract.py`
	- `src/elliottwaver/application/__init__.py`
- Chart-Renderer erweitert um Pattern-Marker und UI-Toggle `Kerzenformationen` (default EIN):
	- `src/elliottwaver/interfaces/chart_tk.py`

Tests (neu/erweitert):
- Neu: `tests/unit/domain/patterns/test_candlestick_patterns.py`
- Erweitert: `tests/unit/application/test_chart_contract.py`
- Erweitert: `tests/unit/interfaces/test_chart_tk.py`

Validierung (vollstaendige Gates):
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> PASS (`403 passed`)
- Coverage: `91.73%` (Gate >= 90% bestanden)

Explizit nicht geaendert (geschuetzt):
- `tests/unit/application/test_context_service.py`
- `tests/unit/domain/context/test_elliott_context.py`

## 25.1 EP-10 Qualitaetsgate und Architektur-Nachpruefung (2026-11-27)

Scope der Nachpruefung:
- Vollstaendiger Soll-Ist-Abgleich der implementierten Candlestick-Patterns.
- Git-Sicherheitsnachweis ohne Git-Korrekturen.
- Erweiterte Formations-Tests (positiv/negativ/grenzwertig).
- Neue E2E-Fixture fuer deterministische Pattern-Erkennung.
- Engulfing-Dochtgrenze (30%) in der eigentlichen Erkennungsregel nachgezogen.

Nachgezogene/aktualisierte Dateien:
- `engineering/testdata/candlestick_patterns_e2e.csv`
- `tests/unit/domain/patterns/test_candlestick_patterns.py`
- `tests/unit/interfaces/test_chart_tk.py`
- `tests/unit/interfaces/test_desktop_tk.py`

Explizite Nachpruefungen:
- EP-10 Fixture-Integration:
	- `tests/unit/interfaces/test_desktop_tk.py::test_candlestick_fixture_detects_expected_pattern_families`
	- Ergebnis: PASS
- Prefix-Invariance auf Fixture:
	- `tests/unit/interfaces/test_desktop_tk.py::test_candlestick_pattern_fixture_is_prefix_invariant`
	- Ergebnis: PASS
- EP-09 Regression (S/R auf vorhandener Engineering-Fixture):
	- `tests/unit/interfaces/test_desktop_tk.py::test_present_csv_analysis_populates_support_resistance_zones_from_engineering_fixture`
	- Ergebnis: PASS

Qualitaetsgates (aktueller Lauf):
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> PASS (`419 passed`)
- Coverage: `92.40%` (Gate >= 90% bestanden)

Startup-Check:
- `python -m elliottwaver` gestartet.
- Ergebnis: Prozess startet ohne unmittelbaren Traceback/Abbruch.
- Hinweis: UI-Prozess bleibt erwartungsgemaess aktiv bis manuell beendet.

Status (nur fuer diese Nachpruefung):
- Technische Abnahme: BLOCKED (offene EP-10-Anforderungsabweichungen dokumentiert, z. B. fehlender bestaetigter Zeitstempel und fehlender nachgewiesener Piano-Filter im Domain-Config-Vertrag)
- Visuelle Abnahme: OFFEN
- Git-Versionierung: NICHT FREIGEGEBEN
- `tests/unit/interfaces/test_desktop_tk.py`

Zusatztests (neu/erweitert):
- Sichtbarkeitslimit `5+5` fuer Zonen im Render-Modell.
- Deterministische Relevanzauswahl.
- Kandidaten bleiben im Contract unverkuerzt erhalten (Fixture-Test `>10` Zonen).
- Hintergrund-Zeichenreihenfolge (Zonen vor Candles).
- Begrenzung transitive Merge-Ausdehnung.
- Bestehende Toggle-/Zoom-/Pan-/Reset-Tests weiterhin grün.

Validierung nach Korrektur:
- `python -m ruff format --check .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS (`no issues found in 138 source files`)
- `python -m pytest` -> PASS (`391 passed`)
- Coverage: `92.61%` (Gate >= 90% bestanden)

Expliziter Integrationsnachweis (`engineering/testdata/swing_e2e_100.csv`):
- `STATUS=Analyse abgeschlossen`
- `ERROR=None`
- `HAS_CHART=True`
- `CANDLES=100`, `SWINGS=97`
- Fachkandidaten: `49` Support + `49` Resistance (`98` total)
- Sichtbare Zonen im aktuellen Viewport: `5` Support + `5` Resistance (`10` total)

Einschraenkung Bestaetigungszeitpunkt:
- Das aktuelle Modell enthaelt fuer Pivots/Swings keinen expliziten `confirmed_at`-Zeitstempel.
- Vorhanden sind Extremzeitstempel (`pivot.timestamp`) und durch den Adapter nur bereits bestaetigte Swings.
- Damit kann historische Erstsichtbarkeit streng nach Bestaetigungszeitpunkt derzeit nicht vollstaendig modelliert werden, ohne Datenvertragserweiterung.
- Saubere spaetere Erweiterung: `confirmed_at` in Pivot/Swing (oder separate Confirmation-Metadaten) aufnehmen, in ChartContract durchreichen und Zonensichtbarkeit pro Viewport daran binden.

### EP-09 Final Visual Polish

Status:
- Umsetzung abgeschlossen und technisch verifiziert.

Umsetzungsschwerpunkte:
- Sichtbarkeitsregel auf Standard `3+3` (Support/Resistance) umgestellt.
- Technische Obergrenze je Richtung als konfigurierbarer Parameter eingefuehrt, hart auf `max 5` begrenzt.
- Kandidatenmenge bleibt unveraendert; Begrenzung wirkt nur auf die Anzeigeauswahl im Renderer.
- Deterministische Relevanzselektion beibehalten (touch_count, recency, proximity) ohne Zukunftsdaten.
- Visuelle Entflechtung ergaenzt:
	- Stark ueberlappende oder auf der Preisachse praktisch nicht unterscheidbare Zonen desselben Typs werden nicht gleichzeitig angezeigt.
	- Bei Kollisionen bleibt die hoeherrangige Zone erhalten.
- Label-Interferenz reduziert:
	- Zonenlabels standardmaessig deaktiviert (keine In-Zone-Textkollisionen im Normalfall).
	- Optionales Labeling bleibt technisch verfuegbar.
- Zeichenreihenfolge unveraendert korrekt: Zonen im Hintergrund, Candles/Overlays darueber.

Betroffene Dateien:
- `src/elliottwaver/interfaces/chart_tk.py`
- `tests/unit/interfaces/test_chart_tk.py`

Ergaenzte/angepasste Testnachweise:
- Default-Limit `3+3` fuer sichtbare Zonen.
- Konfigurierbarkeit bis `5+5` (mit harter Obergrenze).
- Weniger als `3` sichtbar, wenn Distinktheit fehlt (starke Ueberlappung).
- Keine gleichzeitige Anzeige stark ueberlappender gleichartiger Zonen.
- Deterministische Auswahl bei identischem Input.
- Kandidaten bleiben unverkuerzt (Display-Limit wirkt nicht auf die fachliche Menge).
- Zoom/Pan/Reset und Checkbox-Verhalten bleiben stabil.
- Keine S/R-Label-Interferenz im Default.

Validierung (vollstaendige Gates):
- `python -m ruff format .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS
- `python -m pytest` -> PASS (`395 passed`)
- Coverage: `92.60%` (Gate >= 90% bestanden)

Expliziter Integrationsnachweis (`engineering/testdata/swing_e2e_100.csv`):
- `python -m pytest --no-cov tests/unit/interfaces/test_desktop_tk.py -k "populates_support_resistance_zones_from_engineering_fixture"`
- Ergebnis: `1 passed` (Fixture-basierte Pipeline ueber `present_csv_analysis` erfolgreich)

Startup-Check:
- `python -m elliottwaver` gestartet.
- Kein unmittelbarer Traceback beim Start beobachtet; Prozess laeuft erwartungsgemaess in der UI-Hauptschleife und wurde fuer die Session-Beendigung kontrolliert beendet.

### 25.2 EP-10 Architekturkorrektur (DEF-EP10-001/002/003) und finales Quality Gate - 2026-11-27

Status:
- Technische Abnahme: BLOCKED
- Visuelle Abnahme: OFFEN
- Git-Versionierung: NICHT FREIGEGEBEN

Git-Sicherheitspruefung:
- Branch: `feature/ep10-candlestick-patterns` (erwartet)
- HEAD: `1a98f88bc8266caac2ba4d729d9747a2194101f4` (erwartet)
- Git-Index: leer (keine staged Aenderungen)

Architekturentscheidung DEF-EP10-001 (Zeitstempelsemantik):
- Umgesetzt wurde eine kleinste rueckwaertskompatible Erweiterung nur im Pattern-Domain-Modul.
- Geometrische Erkennung bleibt unveraendert und deterministisch.
- Zeitliche Bestaetigung ist nun optional und explizit uebergebbar ueber `CandleTemporalSemantics` + `as_of`.
- Ohne hinreichende Semantik bleibt der Status explizit `unknown`.
- `confirmed_at` wird nur gesetzt, wenn alle benoetigten Kerzen geschlossen und verfuegbar sind und `as_of` den maximalen `available_at`-Zeitpunkt erreicht.
- Keine Ableitung von `closed_at` aus Kerzenabstaenden.
- Keine Nutzung der Systemuhr in der historischen Bestaetigungslogik.

Umgesetzte Dateien (dieser Auftrag):
- `src/elliottwaver/domain/patterns/candlestick_patterns.py`
- `src/elliottwaver/domain/patterns/__init__.py`
- `tests/unit/domain/patterns/test_candlestick_patterns.py`
- `tests/unit/interfaces/test_desktop_tk.py`
- `engineering/testdata/candlestick_patterns_temporal_semantics.csv`

DEF-EP10-001 Nachweise:
- Bekannte Kerzenschlusszeit / bekannte Verfuegbarkeit -> `confirmed`
- Unbekannte Semantik -> `unknown`
- Offene Kerze (`is_closed=false`) -> `pending`
- Mehrkerzenformation -> Bestaetigung erst nach spaetestem `available_at`
- Historische As-of-Analyse -> `pending` vor, `confirmed` ab Verfuegbarkeit
- Zeitzonenvalidierung -> nur UTC akzeptiert
- Datenluecken und unregelmaessige Abstaende -> keine impliziten Zeitableitungen, geometrische Erkennung bleibt stabil
- Prefix-Invariance bleibt erhalten

DEF-EP10-002 (Piano-Filter):
- Fachlich wirksamer Domain-Filter: `min_engulfing_body_factor = 1.20` inkl. Grenzfalltests (positiv/negativ/boundary).
- Der vorhandene UI-Pixelabstandsfilter ist rein visuelle Marker-Dichtebegrenzung und kein Trading-/Domain-Filter.
- Domain-Klassifikation bleibt von UI-Renderlogik getrennt.
- Bewertung: Kein zusaetzlicher redundanter Domain-Filter eingefuehrt.

DEF-EP10-003 (Governance-Kollision, read-only geprueft):
- `docs/project/engineering-packages/EP-010-MULTI-TIMEFRAME-CONFLUENCE-ENGINE.md` belegt EP-010 als Confluence-Paket.
- Die aktuelle Candlestick-Implementierung wird als EP-10-Nachpruefung gefuehrt und kollidiert damit in der Nummernlogik.
- `ELLIOTTWAVER_MASTER_CONTROL.md` (Projektstamm) ist inhaltlich befuellt.
- `.github/ELLIOTTWAVER_MASTER_CONTROL.md` ist leer (0 Bytes).
- Empfehlung:
	- Eine einzige fuehrende Master-Control-Datei festlegen (Projektstamm bevorzugt, da inhaltlich gefuellt).
	- Kuenftige Paketnummern eindeutig trennen (z. B. `EP-CANDLE-010A` oder neues eindeutiges EP-Label), statt bestehende EP-010-Zuordnung doppelt zu belegen.

Quality-Gates (vollstaendiger Lauf):
- `python -m ruff format --check .` -> PASS
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS (`no issues found in 141 source files`)
- `python -m pytest` -> PASS (`426 passed`)
- Coverage: `92.32%` (Gate >= 90% bestanden)

Gezielte Nachweise:
- EP-10-E2E + Prefix + As-of/Temporal:
	- `python -m pytest --no-cov tests/unit/interfaces/test_desktop_tk.py -k "candlestick_fixture_detects_expected_pattern_families or temporal_semantics_fixture_supports_as_of_confirmation_and_unknown_states or candlestick_pattern_fixture_is_prefix_invariant"` -> PASS
- EP-09-Regression:
	- `python -m pytest --no-cov tests/unit/interfaces/test_desktop_tk.py -k "present_csv_analysis_populates_support_resistance_zones_from_engineering_fixture"` -> PASS
- Zeitstempel-/Kausalitaetstests:
	- `python -m pytest --no-cov tests/unit/domain/patterns/test_candlestick_patterns.py -k "temporal_semantics or prefix_invariant or sets_unknown_confirmation_timestamp_semantics"` -> PASS

Startup-Test:
- `python -m elliottwaver` gestartet.
- Ergebnis: kein unmittelbarer Traceback; Prozess bleibt erwartungsgemaess aktiv bis manueller Beendigung.

SHA256-Schutzpruefung:
- Pre-Baseline: `engineering/_audit/sha256_pre.json`
- Post-Vergleich: `engineering/_audit/sha256_post_compare.json`
- Unveraendert bestaetigt (u. a. geschuetzt):
	- `tests/unit/application/test_context_service.py`
	- `tests/unit/domain/context/test_elliott_context.py`
	- `ELLIOTTWAVER_MASTER_CONTROL.md`
	- `.github/ELLIOTTWAVER_MASTER_CONTROL.md`
	- `test_market_data.csv`

Restrisiken / verbleibende Einschraenkungen:
- Die neue Zeitsemantik-Bestaetigung ist derzeit im Pattern-Domain-Modul und in Tests nachgewiesen; eine durchgaengige Datenvertragsweitergabe ueber alle Adapter bleibt ein separater Architektur-/Backlog-Schritt.
- Governance-Kollision (EP-010-Zuordnung) ist dokumentiert, aber ohne separate Freigabe bewusst nicht strukturell geaendert.

### 25.3 EP-DEF-10 finale Freigabevorbereitung (2026-11-27)

Architekturentscheidungen (uebernommen):
- Das aktuelle Candlestick-Paket wird logisch als `EP-DEF-10` gefuehrt.
- Das urspruengliche `EP-010` bleibt unveraendert dem Paket `EP-010-MULTI-TIMEFRAME-CONFLUENCE-ENGINE` zugeordnet.
- `ELLIOTTWAVER_MASTER_CONTROL.md` im Projektstamm ist kuenftig fuehrendes Steuerungsdokument.
- `.github/ELLIOTTWAVER_MASTER_CONTROL.md` bleibt unveraendert.
- Geometrische Candlestick-Erkennung ist fuer den vereinbarten Analyseumfang akzeptiert.
- Optionale temporale Domain-Architektur bleibt erhalten.
- Produktive Zeitintegration ist als spaeteres verpflichtendes Engineering-Paket zurueckgestellt.

Einzige zulaessige funktionale Ergaenzung (umgesetzt):
- UI-Hinweis bei aktivierten Kerzenformationen zur zeitlichen Aussagekraft ergaenzt:
	- unknown: `Kerzenformationen: geometrische Erkennung - zeitliche Bestaetigung nicht verfuegbar.`
	- pending: `Kerzenformationen: geometrische Erkennung - zeitliche Bestaetigung ausstehend.`
	- confirmed: `Kerzenformationen: geometrische Erkennung - zeitlich bestaetigt.`
	- gemischt: `Kerzenformationen: geometrische Erkennung - zeitlicher Status gemischt.`

Betroffene Dateien (dieser Schritt):
- `src/elliottwaver/interfaces/chart_tk.py`
- `tests/unit/interfaces/test_chart_tk.py`

Gezielter Testnachweis Statusdarstellung:
- `tests/unit/interfaces/test_chart_tk.py::test_chart_view_displays_candlestick_temporal_status_hint`

Zurueckgestellte Pflichtanforderungen vor produktiver signalbasierter Konfluenzbewertung oder historischer Strategievalidierung:
- Produktive Integration der Candle-Zeitsemantik.
- Explizite As-of-Auswertung.
- Kausale Verfuegbarkeit saemtlicher verwendeter Kontextkerzen.
- Kausale Bestaetigung und Verfuegbarkeit der Support/Resistance-Zonen.
- Keine Nutzung unbekannter oder zukuenftiger Informationen als bestaetigte Handelssignale.

Hinweis Master-Control-Strategietext:
- Der bereits erstellte strategische Textvorschlag ist fuer spaetere Uebernahme vorgemerkt; in diesem Schritt wurden keine Master-Control-Dateien geaendert.

## 26. EP-DEF-11 Architekturabnahme und Abschlussvorbereitung (2026-11-28)

Status:
- Fachliche Architekturabnahme fuer EP-DEF-11 ist erteilt.
- DEF-EP11-001 bis DEF-EP11-004 sind fachlich abgeschlossen.
- GitHub-Integration ist weiterhin nicht freigegeben.

### 26.1 Zielsetzung EP-DEF-11

Ziel war die Einfuehrung einer gemeinsamen, unveraenderlichen temporalen Semantik fuer Candle-Verfuegbarkeit in der Domain, inkl. klarer Statussemantik (unknown/pending/confirmed), validierter Zeitinvarianten und reproduzierbarer As-of-Bewertung.

### 26.2 Technisches Ergebnis

Gemeinsames Domain-VO:
- `src/elliottwaver/domain/market/candle_availability.py`

Temporale Invarianten:
- `opened_at` muss UTC-aware sein.
- `closed_at` (falls bekannt) muss UTC-aware sein und strikt nach `opened_at` liegen.
- `available_at` (falls bekannt) muss UTC-aware sein.
- `available_at` darf nicht vor `opened_at` liegen.
- Falls `closed_at` bekannt ist, darf `available_at` nicht vor `closed_at` liegen.
- `is_closed=False` bei bekanntem `closed_at` ist unzulaessig.

Statussemantik:
- `pending` bei laufender Candle (`is_closed=False`).
- `unknown` bei fehlenden erforderlichen Metadaten oder `as_of=None` in nicht-laufenden Pfaden.
- `confirmed` nur bei vollstaendigen Metadaten und `available_at <= as_of`.

Strikte as_of-Validierung:
- Jeder uebergebene `as_of`-Wert ungleich `None` wird vor jeglicher Statusrueckgabe auf UTC-Konformitaet geprueft.
- Ungueltiges `as_of` fuehrt in allen relevanten Pfaden zu `DomainError`.

Rueckwaertskompatibilitaet und Wiederverwendung:
- Pattern-Engine nutzt die gemeinsame temporale Semantik.
- Rueckwaertskompatible Imports fuer bestehende Pattern-Aufrufer bleiben erhalten.

### 26.3 Behebung der vier Defekte

- DEF-EP11-001: Invariante `available_at >= opened_at` durchgesetzt.
- DEF-EP11-002: Regressionstest fuer `available_at == closed_at` ergaenzt.
- DEF-EP11-003: Regressionstest fuer laufende Candle mit bekanntem `available_at` ergaenzt (bleibt `pending`).
- DEF-EP11-004: Globale strikte `as_of`-Validierung umgesetzt; fruehe Rueckgabepfade validieren `as_of` ebenfalls.

### 26.4 Quality-Gate-Ergebnisse (abgenommener Stand)

- `python -m ruff format --check .` -> PASS (144 Dateien bereits formatiert)
- `python -m ruff check .` -> PASS
- `python -m mypy src tests` -> PASS (143 Dateien)
- `python -m pytest --no-cov <temporale/pattern regression>` -> PASS (53 passed)
- `python -m pytest tests/unit/test_main_entrypoint.py --no-cov` -> PASS
- `python -m pytest` -> PASS (466 passed)
- Coverage: 92.73% (Gate >= 90% bestanden)
- Grenzfallmatrix A-L: 12/12 PASS
- Gemeldete Exit-Codes: 0

### 26.5 Verbleibende fachliche Grenzen

Verbindliche Klarstellung:
- Die gemeinsame temporale Semantik allein garantiert noch keine durchgaengige Lookahead-Freiheit der produktiven Analysekette.
- Die produktive Integration in CSV-Provider, Pivot-/Swing-Erkennung, Support/Resistance und nachgelagerte Analysekomponenten bleibt Gegenstand weiterer explizit freizugebender Engineering Packages.
- Es wird keine produktive Signal- oder Strategievalidierung aus EP-DEF-11 allein abgeleitet.

### 26.6 Projektcontrolling (gemessene Copilot-Korrekturzeiten)

- DEF-EP11-001 bis DEF-EP11-003:
	- Soll: 15-30 Minuten
	- Ist: 98 Sekunden
- DEF-EP11-004:
	- Soll: 5-10 Minuten
	- Ist: 80 Sekunden
- Gesamt:
	- Soll: 20-40 Minuten
	- Ist: 178 Sekunden
	- Abweichung gegen Soll-Mittelwert: -90.1%

Hinweis:
- Diese Zeiten sind ausschliesslich gemessene Copilot-Korrekturzeiten und nicht der vollstaendige Projektaufwand.
- Roadmap V3.0 bleibt unveraendert.

### 26.7 EP-DEF-11 Datei-Allowlist fuer isolierte Git-Integration

Tatsaechlich zu EP-DEF-11 gehoerende Dateien:
- `src/elliottwaver/domain/market/candle_availability.py`
- `src/elliottwaver/domain/market/__init__.py`
- `src/elliottwaver/domain/patterns/candlestick_patterns.py`
- `src/elliottwaver/domain/patterns/__init__.py`
- `tests/unit/domain/market/test_candle_availability.py`
- `tests/unit/domain/patterns/test_candlestick_patterns.py`

### 26.8 Auszuschliessende lokale Dateien

Explizit auszuschliessen:
- `tests/unit/application/test_context_service.py`
- `tests/unit/domain/context/test_elliott_context.py`
- `.github/ELLIOTTWAVER_MASTER_CONTROL.md`
- `test_market_data.csv`
- alle Dateien unter `engineering/_audit/`
- alle paketfremden lokalen Dateien ausserhalb der EP-DEF-11-Allowlist

## 27. DEF-GOV-001 Kontrollierte Dokumentationssynchronisation (2026-11-28)

Status:
- Laufende Dokumentationskorrektur zur operativen Synchronisation freigegeben.
- Keine funktionale Implementierung freigegeben.
- EP-DEF-12 bleibt in Architekturplanung.

Synchronisierte operative Referenzbasis:
- Merge-Basis `origin/main`: `f9431e0d83f3dead0f912926d817abff867a5206`
- Feature-Commit EP-DEF-11: `e78b8118350b26ed4795597749fcef236be63e7a`
- Tree: `7cc8305111e6805a1495a7b77bc0892f137871bc`
- Pull Request #4: erfolgreich integriert.

Abgenommener Qualitaetsstand (fortgeschrieben, unveraendert):
- 466 Tests bestanden.
- Coverage: 92.73%.
- Feature-CI: 4/4 erfolgreich.
- Main-CI: 4/4 erfolgreich.
- Tree-Identitaet nachgewiesen.
- Integritaetspruefung ohne Abweichungen.

Operative Klarstellung:
- Historische Paketnachweise in diesem Dokument bleiben erhalten.
- Dieser Abschnitt synchronisiert nur veraltete operative Statusangaben.
- Roadmap V3.0 Ziele, Termine und Budgets bleiben unveraendert.

Verbleibende fachliche Grenzen (unveraendert):
- Die gemeinsame temporale Candle-Semantik garantiert noch keine durchgaengige Lookahead-Freiheit.
- Produktive Marktdatenintegration sowie kausale Pivot-/Swing-, S/R- und Analyseintegration stehen aus.
- Keine produktive Signalvalidierung.
- Keine Strategie- oder Profitabilitaetsvalidierung.

## 28. DEF-GOV-001 Abschluss und EP-DEF-12 Aktivierung (2026-11-28)

Status:
- DEF-GOV-001 ist technisch abgeschlossen.
- Erfolgreiche Post-Merge-Verifikation ist dokumentiert.
- Feature-CI und Main-CI jeweils 4/4 erfolgreich bestaetigt.
- Neue verbindliche Entwicklungsbasis gesetzt: `origin/main` `db66bd6372363740b40624d81f065922f7c8ceb0`, Tree `648ce8ed3447e12e69b09a64e7ebbe4dad677db0`.
- EP-DEF-12 ist aktiv und zur Implementierung freigegeben.

Klarstellung:
- Historische Nachweise bleiben unveraendert erhalten.
- Roadmap V3.0 Ziele, Termine und Budgets bleiben unveraendert.

## SLOBODA-P1-01 R1 — Vier lokale CSV-Quellen

Basis `b229bb5e4cd6bb29efe0f34f9e71b9790383ae38`, Branch `codex/p1-01-four-csv`.
Der separate Einstieg `build_multi_csv_analysis_application` in
`bootstrap/analysis_application_factory.py` liefert Anwendung und AnalysisRequest.
Vier verschiedene Dateien werden anhand ihrer Inhalte genau einem Symbol und
den Zeitrahmen 5m, 15m, 1h und 4h zugeordnet. Start, Ende und Stichtag sind in UTC
anzugeben. Die Anwendung verwendet den gemeinsamen Bereich ohne Zuschnitt.

Der Adapter vergleicht Dateiidentität, Größe, Änderungszeit und SHA-256 vor und
nach dem Gesamtimport. Für aktualisierte Daten ist ein neuer Lauf erforderlich.
Die bestehende kausale Auswahl begrenzt die Kerzenzahl erst nach der Bestätigung.
Die synthetischen Kontrollen in den Provider- und Bootstrap-Tests prüfen unter
anderem Dateitausch, Zukunftserweiterung und leere Stichtagsergebnisse.
Keine Echtmarktvalidierung, Aggregation oder Änderung der UI und Forecast-Regeln.
Prüfprotokoll und Integritätswerte stehen in der Auftragszentrale unter P1-01 R1.

### SLOBODA-P1-01 R1-K2 — Gemeinsame Zeitspanne

Für jede vorhandene Kerze gilt zur Strukturprüfung das halboffene Intervall
`[opened_at, opened_at + Dauer)` mit 5, 15, 60 oder 240 Minuten. Die vier
Quellen müssen sich für eine positive Dauer überschneiden. Der Bootstrap
prüft nach der UTC-Validierung am selben Snapshot, ob auch im angeforderten
Bereich eine solche Spanne liegt. Lücken bleiben offen. Reine Grenzberührung,
fehlende Überschneidung und Zeitüberlauf führen vor der Analyse zu DomainError.

Die Prüfung lässt die Anfragegrenzen und den inklusiven opened_at-Filter
unverändert. Sie ist unabhängig von as_of und maximum_candles. Aus nominalen
Intervallen folgen weder Handelssitzungen noch closed_at, available_at oder
is_closed. Leere Stichtagsergebnisse bleiben zulässig. Spätere Zeilen können
die strukturelle Gültigkeit herstellen. Bei bereits gültigen Quellen bleiben
die kausalen Regeln für frühere Stichtage unverändert. Synthetische Tests
prüfen Lücken, Grenzfälle, versetzte Öffnungen und unveränderte Anfragegrenzen.

## SLOBODA IND-03A-INTEGRATION-R2-CONNECTOR — EMA20/50 candidate

- PO authorized this one-time publication route on 2026-12-17. Base `fb2e1c7f0ec04b4882a504fc227a4d9b89db038c`; R1 checkout publication paused, no parallel push. Draft only; no merge authorized.
- R6 patch SHA-256 `034b7d23f5a594f51d7286f9bdb9f5a239936e0b8a0c6dc8290335ada0ece74f`. Exact new source SHA-256 `bc7ba1231ddd7442abefa81d9a6d3beb3a06b174f6268088f4f4bc065eee2e0f`; exact new test SHA-256 `9ae8d4071a954567aa0bc4523c597125cfe6ced9c6121036485b3dfb76639d6c`. Pure EMA kernel only; no analysis, UI, data, forecast, dependencies or CI changes.
- DOT's Linux R6 pytest report: Python 3.12.16, 736 passed (25 new), 93.14% overall coverage, 100% indicator module. ATLAS reviewed patch, hashes and reported evidence; no independent full-suite rerun. R1 preflight reports Ruff Format (153 files), Ruff Check and MyPy (152 source files) PASS at identical candidate bytes. Candidate Windows/Ubuntu quality and wheel jobs remain acceptance gates; verify all four on the exact draft head, at least 736 tests and branch coverage >=90% per quality job.
- R2 publishes the verified artifact through the existing GitHub app without transferring credentials to the Cloud checkout. Only these two new files and this documentation addition are allowed. No merge, local checkout changes, RSI implementation or browser integration.

## BROWSER-A1-REBASE-01 — isolated offline browser reference (2026-12-18)

- New reference only, approved separately. Base
  `a29b848f040335e0050a6623dfd549b4b6a81b62`; tree
  `120b542e148ac89e234988fa207139eebfb5fb30`. No historical A1 PASS is asserted.
- The allowed code files are `src/elliottwaver/interfaces/browser_snapshot.py`,
  `engineering/browser_preview/snapshot.html`,
  `engineering/browser_preview/test_snapshot.mjs`, and
  `tests/unit/interfaces/test_browser_snapshot.py` plus this note.
  Engine, existing tests, protected Windows checkout, V6 and the separate wide HTML preview
  are unchanged. No live feed, new analysis, browser production integration, PR or merge.
- The existing CSV application produces its usual `AnalysisApplicationResult`;
  `build_chart_data_contract` is the renderer boundary. Every contract field is exported
  with Decimal values as strings, UTC timestamps, status/nulls and original IDs. Both
  self-contained HTML files embed the exact companion JSON bytes. Base64 is transport only;
  CSP disallows network. JS projects existing values to pixels, not to new indicators,
  waves, zones or forecast. Global forecasts are not assigned to a chart timeframe.
- A1_4TF: accepted original `SLOBODA_FT01_4CSV_Praxistest.zip` SHA-256
  `84b5706541429df754d12f22a214fb64195bb05559d2893fd399d4976146f0ac`,
  EUR/USD, 4 × 30 closed candles, from 2026-01-01 to the explicit
  2026-01-06T00:00:00Z cutoff. Output has 21 S/R zones and two selected waves; no forecast.
  This small fixture shows EMA20, not a fully warmed EMA50.
- A1_FORECAST: existing eight-candle EUR/USD 1h case from
  `test_desktop_controller_productive_csv_to_forecast_pipeline_remains_functional`;
  open explicitly labelled LEGACY, no causal claim. Output: two forecast scenarios and two
  Fibonacci projections. No grafting of this forecast onto the four-timeframe case.
- A1-02/03: Python checks actual engine output, exact embedded bytes, positive and absent
  forecast and partial/missing data. A1-04: four nonempty synthetic prefixes with distinct
  future closes agree at cutoff and diverge visibly at the later cutoff. Timestamp
  comparisons in the browser include microseconds. A1-05: `test_snapshot.mjs` confirms
  byte identity, crop/pan/focus/layers/resize invariance and no browser network requests.
- A1-06: Chromium 143 local-file render checked at 900x640, 1280x720 and 1920x1080;
  screenshot evidence packaged privately. Both HTML files need only a browser.
  Independent owner-side Firefox remains separate. A1-07 cross-platform CI awaits
  separate Draft-PR approval; do not mark A1 PASS or start A2 on this evidence alone.

Reproduction in the isolated checkout after checking the base SHA and original archive:

```bash
PYTHONPATH=src python -m elliottwaver.interfaces.browser_snapshot \
  --engine-sha "$(git rev-parse HEAD)" --template engineering/browser_preview/snapshot.html \
  --output /tmp/A1/four --start 2026-01-01T00:00:00Z \
  --end 2026-01-06T00:00:00Z --as-of 2026-01-06T00:00:00Z <four-original-csv-paths>
PYTHONPATH=src python -m elliottwaver.interfaces.browser_snapshot \
  --engine-sha "$(git rev-parse HEAD)" --template engineering/browser_preview/snapshot.html \
  --output /tmp/A1/legacy <legacy-reference.csv>
node engineering/browser_preview/test_snapshot.mjs /tmp/A1
```

For actual browser checks, set `A1_CHROMIUM` to an available Chromium executable and
`A1_PLAYWRIGHT` to an existing Playwright module's absolute `index.mjs` path. Those
are verification tools, not dependencies of the offline HTML. The export's
`generated_at` is actual run provenance, not a comparable market value. Preserve
each generated JSON/HTML pair byte-for-byte; fresh runs can have new metadata.
