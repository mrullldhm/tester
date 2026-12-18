# Trade journal

Owner's own CL trades (and skipped setups), logged so recurring reasons can become testable rules.
CL only (MCL banned).

## Status in the protocol

Journal trades are **idea generation only**. They never count as dev, validation or holdout evidence. A rule found
here gets a hypothesis doc (`docs/strategies/TEMPLATE.md`) and then the normal dev → validation → holdout path. Dates used to discover a rule are never its forward evidence:
forward testing uses only dates after the rule is frozen.

## Columns

Times: `YYYY-MM-DD HH:MM` in CT. Evening trades (after 17:00 CT) belong to the next trading day; Claude derives
`trading_day` and session from the timestamp, so do not log them.

| column | meaning | example |
|---|---|---|
| trade_id | `YYYYMMDD-N`, calendar date + order in the day | 20261215-1 |
| raw_symbol | contract traded (CL only) | CLG7 |
| entry_ts_ct | fill time; for skipped/expired: time setup seen | 2026-12-15 09:42 |
| side | long / short | long |
| entry_type | limit / market / stop (market and stop are noted as outside the limit-only engine) | limit |
| contracts | contracts | 1 |
| entry, stop, target | **planned** prices when the order was placed | 57.20, 57.05, 57.50 |
| order_expiry | when an unfilled order would be cancelled | 10:05 |
| status | filled / skipped / cancelled / expired | filled |
| exit_ts_ct, exit_price | actual exit (average if partials, details in notes) | 2026-12-15 10:15, 57.50 |
| exit_reason | target / stop / manual / flatten (scheduled) / session_close | target |
| net_usd | after fees, from TopstepX | 290.00 |
| setup | one-line thesis, the reason to enter | 15m swing low swept then reclaimed PDL |
| levels | each reference as `name@price@tf`, `;`-separated | swing_low@57.08@15m;PDL@57.15@1D |
| decision_logged_at | time `setup` was written (CT); edits after the exit go in notes as `review:` | 2026-12-15 09:40 |
| screenshot | file in `screenshots/` named by trade_id | 20261215-1.png |
| notes | partials, moved stop/target (with time), why skipped, mood | stop moved to BE 09:58 |

MAE/MFE, sweep depth and swing pivot times are derived by Claude from 1m bars, not logged by hand.

## Rules

1. Log every trade, wins and losses. Partial logging (only good trades) makes the journal useless.
2. Log skipped setups too (`status=skipped`): every time the setup appears while you watch, not only the ones you remember.
3. Write `setup` before the exit and fill `decision_logged_at`. Never rewrite it after; add `review:` in notes.
4. Screenshot at entry, file named after `trade_id`.
5. Prefer concrete words: "15m swing low" not "support", "swept by 3 ticks" not "looked weak".

## Weekly review

Claude matches each row to raw 1m bars (`data/`, by `raw_symbol`), checks prices and times, and asks follow-ups until every
`levels` item is something code can detect. After about 30–50 rows, repeated reasons become candidate rules.

Bars must cover the trade dates. New bars come from Databento, which costs money: Claude shows the quoted cost
and waits for the owner's yes before any download.
