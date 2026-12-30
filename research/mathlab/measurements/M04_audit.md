# M04 audit: can we get honest forecasts for the weekly oil report? (2026-12-30)

**Ruling: FAIL. M04 is closed without joining any forecast to a price.** Nothing was bought. Codex set the limits before the file was looked at
(`../codex/M04/audit_plan.md`) and ruled afterwards (`../codex/M04/audit_ruling.md`).

## The free source

A copy of the Forex Factory calendar on Hugging Face (`Ehsanrs2/Forex_Factory_Calendar`, 2007 to April 2025, checksum verified). It holds forecast and
result for "Crude Oil Inventories". An earlier note here said no free archive exists; that was wrong.
Extractor: `../inputs/ff_forecasts.py` -> `data/mathlab/eia_forecasts.csv` (local only; the terms of Forex Factory could not be read).

| Check, 2010-06..2017 | Result | Limit set before | |
|---|---|---|---|
| Release day and minute match our calendar | 373 of 373 rows, no duplicates | every accepted row | pass |
| Releases covered | 373 of 395; the other 22 rows carry the Tuesday API time instead | 375 passing every check | **fail** |
| Result equals EIA's own series | 83% within 0.05M, 93% within 0.3M; today's series is revised | first prints proven | **not proven** |
| Forecast fixed before the release | no copy from before a release found; the web archive refused our requests (429) | proof for every row | **fail** |
| Which poll, and when taken | unknown | named poll, taken after the API report | **fail** |
| Looks filled in afterwards? | no: correlation with the result 0.56, 10 exact hits, average surprise 0.07M | - | plausible |
| Six dates drawn by seed, against news of the day | 3 match within 0.2M, 1 article gives another poll, 2 not found | - | plausible |

## The weakness that better data from the same poll would not cure

The poll is taken before Tuesday's API report, the EIA report follows on Wednesday. 9 September 2010: poll +0.7M, API that evening -7.3M,
EIA -1.9M. Against the poll that is a bullish surprise, against what traders knew by then a bearish one. The true surprise needs a forecast made
**after** the API report.

## Paid sources, as far as public pages show

| Source | What | Price found | Fits? |
|---|---|---|---|
| Finance Calendar | US consensus history from 2010, 26 series | $29 a month | **no crude oil**, and it says itself that old forecasts are not verified as pre-release |
| Trading Economics | calendar with consensus | sources disagree: about $149-$399 a month, calendar perhaps only in the top plan | history depth and time stamps unknown |
| API weekly bulletin (API, via LSEG or ICE) | the Tuesday numbers, history from 1976 | $3,193, single subscriber, 2025 catalogue | half of what is needed |
| LSEG (Reuters polls), Bloomberg | poll histories, most likely with dates | none public | ask sales; most likely far above the value of the idea |

## Why not measure anyway?

Claude proposed one look as a kill test: the owner would only ever have such a public forecast. Codex refused: errors in the forecast can hide a real
effect, so a null would kill only this copy, and a positive would prove nothing. By the rules the more pessimistic side stands.

## Why not buy?

- The effect must survive a feasible entry. The papers found say the reaction takes minutes, lasts about 25, and partly reverses.
- About 390 releases to 2017 can only show a skill of about 0.14 or more; the account needs 0.17-0.21 at that frequency.
- H09, which followed the first five minutes, had a skill of 0.075 +/- 0.074.

## The three questions

1. **Why did it stop?** Not for lack of a forecast column, but for lack of proof when and by whom it was made.
2. **Which belief was damaged?** "The surprise is result minus forecast." After the API report the public forecast is out of date.
3. **What would be structurally different?** Information that is recorded by the exchange at the moment it happens, so its time cannot be doubted:
   the buyer or seller side of every trade.
