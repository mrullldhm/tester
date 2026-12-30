# M04 forecast audit

Freeze these gates before inspection. Use only the Forex Factory copy and its provenance, EIA’s published weekly stock series, and `research/mathlab/inputs/eia_wpsr.csv`. No purchase, measurement, or price join.

- **Backfill, corrections, 2025 scrape.** Require an immutable pre-release snapshot or timestamped version history for each accepted Forecast, with its exact value fixed strictly before EIA. Exclude every unverifiable row. A single retrospective scrape with only event timestamps fails provenance even if all values look plausible.
- **Time zone and calendar.** Require a documented source zone. Convert to America/Chicago with historical DST. Every accepted row must map uniquely to a scheduled release within one minute, including holiday shifts. Zero unresolved duplicate or ambiguous matches.
- **Revisions and units.** Require the EIA weekly US commercial crude stock change excluding SPR, in million barrels. Check Actual against the change reconstructed from that release’s stock levels and Previous against the value known before release, within half the displayed increment. Exclude discrepancies or missing vintages. Latest history alone cannot establish first prints.
- **Poll and API staleness.** Require a named poll, documented aggregation and cutoff, and evidence its information cutoff falls after that week’s API release (normally Tuesday evening) and before EIA. Exclude rows with unknown poll meaning, cutoff, or API publication time. Forecast values alone cannot verify these facts.
- **Coverage.** Pass only with at least 375 distinct releases meeting every gate.

**Power.** June 2010 through December 2017 has 395 scheduled releases. For one frozen test with independent weekly standardized returns, SE ≈ 0.05 and the 95% margin ≈ 0.10 at 375–395 releases. At 80% power, the smallest detectable skill versus zero is ≈ 0.14–0.15. That can detect 0.17–0.21 versus zero. An estimate near zero rules out both hurdles. Clearing either with the lower 95% bound at 80% power takes true skill ≈ 0.31–0.35.

**Kill case.** Even perfect forecasts may explain a jump already reflected in CL by the first executable quote. At roughly 50 trades a year, any remaining move must still clear spread and slippage and meet the Combine’s skill hurdle.
