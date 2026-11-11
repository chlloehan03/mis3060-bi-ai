# HW06 Part D — Model Metadata

Measure documented: **Measure 9 — AUM-Weighted Alpha** (and its dependent **Measure 10 — Alpha Signal**).

## 1. Drafting / testing assistant (this session)

| Item | Value |
|---|---|
| Assistant | Claude (Anthropic) |
| Configured model identifier | `claude-opus-5-5` (Claude Opus 5.5) |
| Note on model identity | The session was configured for `claude-opus-5-5`. The assistant cannot independently confirm which model served each individual turn; this row records the configured identifier, not a per-turn guarantee. |
| Model knowledge cutoff (stated) | June 2026 |
| Interface | Claude app, running a cloud workspace that was **linked to my Windows computer** through the Claude desktop app |
| Access granted | One connected folder only: `C:\MIS3060\mis3060-bi-ai` |
| How Claude touched my files | Read files and ran read-only Python profiling through the linked-computer shell; wrote new scripts only after I approved; edited `01`/`02` only for the two fixes I requested |
| Session date | Wednesday, 11 November 2026 (America/New_York), approx. 00:22–12:05 local |
| Python used by Claude for read-only profiling | pandas 2.3.3 (linked-computer shell) |

## 2. Where the code was actually run (by me)

| Item | Value |
|---|---|
| Editor | VS Code on Windows |
| Python / pandas | Python 3.13.9, pandas 3.1.0 (from `hw06/reports/alpha_edge_tests_console.txt`) |
| Power BI | Power BI Desktop, `hw06/powerbi/hw06.pbix`, DAX query view for single-date / single-client checks |

## 3. Independent reviewer

| Item | Value |
|---|---|
| Tool | Claude Code in VS Code (separate session, did not see the drafting conversation) |
| Model identifier | Unknown — not recorded at the time of the review |
| Date | Wednesday, 11 November 2026 |
| Status | Completed |
| Transcript | Not included in the repository; the main findings are summarised from my notes in `verification.md` §4 |

## 4. Input data fingerprints (from the edge-test run)

First 16 hex characters of SHA-256, printed by `03_test_alpha_edge_cases.py`:

| File (hw04/data/clean/) | SHA-256 (prefix) |
|---|---|
| dim_date.csv | 88aa6f6d498cfb62 |
| dim_client.csv | d1e8ecba5a61a7ad |
| fact_portfolio_snapshot.csv | 7c4ded5879db40bb |
| fact_fees.csv | f55c882c007ed6fa |
| fact_transactions.csv | 8afa3aea2824945f |

## 5. Provenance of the DAX

The DAX for AUM-Weighted Alpha in `hw06/powerbi/measures.md` **existed before this Claude session**. This session did not write, edit, or debug that DAX. Claude's role here was to build an *independent pandas implementation* of the same business rules, reconcile it against Power BI, and design edge-case tests.
