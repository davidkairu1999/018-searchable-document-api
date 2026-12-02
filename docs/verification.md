# Verification — Project 018

Observed with Python 3.12 and the pinned project-local environment. Evidence recorded at 2026-12-02T07:23:10.338723+00:00.

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 57 passed |
| Statement coverage | 453/511 = 88.65% |
| Branch coverage | 84/114 = 73.68% |
| Combined coverage | 85.92% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

The project Python3.12 runtime reports SQLite3.46.0; an actual in-memory FTS5 probe with unicode61 remove_diacritics2 matched cafe to Café. Tests cover native trigger-driven indexing, title-weighted ranking and exact-score ID ties, safe AND keywords/literal operator words, malformed-query rejection, tag pagination, bounded plain-text excerpts, no-op UTC timestamps, and rollback of document/index/tag creation, updates and deletion. Full QA and installed wheel were rerun after the final startup capability-probe ordering refinement.


Actual clean installed-wheel HTTP demo verified document creation and normalized tags, case-insensitive multiword keyword search with a tag filter, cafe matching Café, transactional index changes after editing, no-op timestamp preservation, removal of deleted documents from search, and rejection of phrase syntax (422). All content was synthetic; no external documents or websites were accessed and no AI service was used.

The [actual installed HTTP transcript](demo.txt) and rendered image use synthetic data.
Tests and demonstrations use only in-process or owned loopback services. Dependency
installation and vulnerability auditing are separate network-enabled development steps.
The reproducible quality commands are in README and `.github/workflows/ci.yml`.

Coverage measures in-process execution. Installed subprocess paths are verified
separately and are not added to the percentages. Uncovered defensive/error paths
remain visible in the generated coverage report; no arbitrary target was imposed.
Starlette emits an observed deprecation warning for its HTTPX-based TestClient
compatibility; the pinned supported combination passes and the warning is not
suppressed. Dependency versions are pinned, not hash locked. Audit results describe
known advisories at execution time and do not guarantee future vulnerability absence.

Public release, matching CI and consolidated portfolio/index evidence are recorded
in [project-report.md](project-report.md). Personal documentation review, code
walkthrough and the reserved independent challenge remain pending.
