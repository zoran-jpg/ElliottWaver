# Project roadmap

## Document role

`ROADMAP.md` captures planned and in-progress package progression.
It is a planning document, not a source of verified quality metrics.

## Operational package progression

- EP-DEF-01: Completed
  - Scope covered: productive analysis flow and CSV parsing centralization.
- EP-DEF-02: Completed
  - Scope covered: desktop responsiveness and controller/view responsibility split.
- EP-DEF-03: Completed (local verification)
  - Scope covered: packaging and CI release gates.
  - Open gate: real GitHub Actions matrix execution remains pending.
- EP-DEF-04: Completed
  - Scope covered: interface boundary hardening and test quality improvements.
- EP-DEF-05: Completed
  - Scope covered: governance/documentation foundations.
- EP-DEF-06: Completed
  - Scope covered: interpreter-bound pip usage, constraints-based reproducibility, Ruff-only formatter strategy.
- EP-DEF-11: Completed (accepted post-merge)
  - Scope covered: shared temporal domain and candle availability semantics.
  - Merge baseline: `f9431e0d83f3dead0f912926d817abff867a5206`
  - Accepted feature source: `e78b8118350b26ed4795597749fcef236be63e7a`
  - Accepted tree: `7cc8305111e6805a1495a7b77bc0892f137871bc`
  - Quality baseline: 466 passed, 92.73% coverage, feature CI 4/4, main CI 4/4.
- DEF-GOV-001: Completed
  - Scope: controlled synchronization of operational documentation with successful post-merge verification.
- EP-DEF-12: Completed (official on main)
  - Scope: temporal market data integration within the approved implementation allowlist.
  - Main integration commit: `ed8514f657bbf1c2decb54a68ee3d2a03908b8bf`.
  - Verified acceptance baseline: 516 passed, 92,77 Prozent coverage, Ruff format/check PASS, MyPy PASS.
  - Contract verification: T01-T40 and K01-K40 complete.
  - Closure status: DEF-EP12-001 to DEF-EP12-006 fixed.
  - Verified constraints retained: shared record cache and binding duplicate rules.
  - Remaining boundaries: fingerprint limits and no formal thread-safety guarantee.
  - Open product follow-up remains outside this package: productive as_of integration and causal pivot/swing integration.
- EP-DEF-13: Completed (official on main)
  - Scope: pivot/swing time model hardening and causal swing-preparation adapter validation.
  - Defect closure: DEF-EP13-001 fixed.
  - Validation baseline: C01-C10 PASS, 553 tests, 92.53% coverage, all defined gates PASS.
  - Main completion baseline: `890163e699a8a09d23ff001a971928831cadc1e5` / tree `c7d73e29684b703ecba988b91890efc00c9c90d8`.
  - RMDV relation: concept documented, no real market-data validation run claimed.
- EP-DEF-14: Technically and visually accepted
  - Scope: productive as_of integration, causal guardrails, desktop error cleanup, and final validation.
  - Defect closure: DEF-EP14-001 to DEF-EP14-008 fixed.
  - Validation baseline: 576 tests, 92.22% coverage, 6/6 gates PASS, 6/6 practical tests PASS.
  - Scope guard retained: candlestick patterns and support/resistance remain geometric (not causality-constrained).
  - Governance notes: documented temporary gate/scope deviation with explicit corrective closure.
- EP15: Officially completed
  - Scope: context/prefix causality hardening, productive verification, and documentation/preflight closure.
  - Defect/governance closure: DEF-EP15-001 to DEF-EP15-006 and GOV-EP15-001.
  - Validation baseline: 600 tests, 92.24% coverage, 6/6 gates PASS, 5/5 practical tests PASS.
  - Temporal correction retained: confirmation timestamp corrected from 08:05 UTC to 11:30 UTC in productive path.
  - Scope boundaries retained: geometric rules unchanged, support/resistance remains non-causal, RMDV without real market-data validation.
  - EP17 follow-up note: prefix-performance optimization remains planned.
- EP16: Code accepted on main, post-merge CI and local synchronization complete; formal documentation closure pending (81927)
  - Scope: causal SR hardening/reporting, merge-regression codification, final integrity completion, and documentation/preflight synchronization.
  - Current local validation: 637 tests, 92.35% coverage, 6/6 gates PASS, TM01-TM10 and visual 3/3 accepted. Historical baseline: 618 tests, 92.22%.
  - Integrity baseline: original 81844 protected hash set rechecked (13/13 MATCH).
  - Practice-data verification: EP14/EP15 CSVs matched 81838; EP16 merge practice CSV matched expected SHA256.
  - Known operational note: recent terminal exit-code-1 event traced to missing `rg` binary in PowerShell PATH.
  - Scope boundary retained: no system-wide causality claim; evidence remains contract/path-specific.
  - Accepted code baseline: PR #10 merged; main `8ecf6dccc4ada7b7daaa948f873db5f6fcd222ff`; tree `6be296cb50f16411beabd719e9d230f1dbf3af20`. Local synchronization 81926 PASS.
  - Closure rule: official completion takes effect upon validated documentation integration, applicable CI acceptance and PO confirmation, without another status-only commit. Chapter 01: 6/8 (75%) before that event; 7/8 (87.5%) upon confirmed closure. No change to strategic Roadmap V3.0.
- EP17: Planned; blocked until EP16 formal documentation closure and separate Product Owner specification/approval. System-wide causality validation and prefix performance follow-up. Four-chart cockpit follows.
- EP-08+ and further strategic packages: Planned
  - To be activated only after explicit Product Owner approval.

## Planning notes

- Forecast/projection domain engines are considered stable and not part of active refactoring scope unless a verified engine defect appears.
- Roadmap V3.0 strategic goals, timelines, and time budgets remain unchanged.
- Optimization directives 81901/81902 are binding implementation guardrails for all future packages and do not change Roadmap V3.0 scope.
- EP-DEF-11 closure does not imply complete causal look-ahead safety for the full production chain.
- EP-DEF-12 technical acceptance does not imply system-wide look-ahead freedom for the full production chain.
- EP16 technical acceptance does not imply system-wide look-ahead freedom for the full production chain.
- Historical planning note (superseded for verified EP12-EP16 paths): productive temporal market-data integration, causal pivot/swing and support/resistance integration, and downstream causal analysis integration were pending explicit packages. Remaining system-wide validation is EP17; no full-chain causal claim.
