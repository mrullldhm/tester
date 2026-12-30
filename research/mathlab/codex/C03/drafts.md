# C03 independent breaker drafts

Discovery audit, June 2010–December 2017. C02 notation and CT conventions apply. $V(t)$ is bar volume, $r_t=C(t)-O(t)$, and $Q_{.8}$ is C02’s past 60-day quantile. Signal windows are inclusive and require every bar on the same contract. Each hold is 60 clock minutes. The audit uses $O$ of the first hold bar and $C$ of the last, with both on the signal contract.

| Rank and model | Signals / usable holds | Signals/year, 2011–17 | SD of absolute move (ticks) | RMS move (ticks) | Gross ticks for p=.0125 |
|---|---:|---:|---:|---:|---:|
| 1. Noon flow disagreement | 382 / 377 | 51.6 | 21.83 | 31.94 | 6.09 |
| 2. Pre-EIA inventory unwind | 387 / 387 | 51.0 | 22.95 | 33.85 | 6.26 |
| 3. Opening impact asymmetry | 397 / 397 | 53.4 | 32.64 | 47.36 | 7.73 |
| 4. Friday short covering | 368 / 366 | 48.6 | 9.60 | 14.16 | 4.06 |

One-sided planning estimate $2.404+2.2414\,\mathrm{RMS}(|\Delta|)/\sqrt{n_{\rm usable}}$ assumes independent, symmetric null moves. Absolute-move SD uses $n-1$. The estimate excludes stops and fills. The frozen daily block test decides. Kill any candidate below 120 trades, below 7 gross ticks, or failing the stressed discovery gates.

**1. Noon flow disagreement.** Over 11:30–11:59 let $F=\sum(V(t)-\bar V)r_t$, $D=C(11{:}59)-O(11{:}30)$, $Z=|F|1_{\{FD\le0\}}$. At 11:59 require $Z>Q_{.8}(Z)$, side $\operatorname{sign}(F)$, hold 12:00–12:59. Persistent execution can move price once opposing light-volume flow clears. The side cannot follow nonzero $D$, unlike the return-following signals in H01 and H10. Calendar none. Kill if one high-volume minute accounts for the effect.

**2. Pre-EIA inventory unwind.** For release minute $T$, sum over $[T-120,T-61]$, with offsets in minutes. Set $X=\sum V(t)[C(T-61)-C(t)]$. At $T-61$, require $X\ne0$, side $-\operatorname{sign}(X)$, hold $T-60$ through $T-1$. Dealers may unload pre-report inventory toward the volume-weighted price as risk limits tighten. H09 uses the release reaction and H11 uses the settlement push. Calendar inputs/eia_wpsr.csv, with 59 rule-dated signals. Kill if timestamps cannot be verified or matched non-release hours show the same effect. [EIA archive](https://www.eia.gov/petroleum/supply/weekly/archive/)

**3. Opening impact asymmetry.** Over 08:30–08:59 define $I_\pm=\sum_{\pm r_t>0}|r_t|/\sum_{\pm r_t>0}V(t)$. A zero denominator gives no signal or past observation. Set $X=(I_+-I_-)/(I_++I_-)$. At 08:59 require $|X|>Q_{.8}(|X|)$, side $\operatorname{sign}(X)$, hold 09:00–09:59. Thinner one-sided liquidity gives comparable subsequent flow greater impact in that direction. H04 measures drift. Either drift sign can yield either impact sign. Calendar none. Kill if a trade-level depth check contradicts the inferred asymmetry.

**4. Friday short covering.** At 13:59 set $S(d)=1_{\{\operatorname{weekday}(d)=\mathrm{Fri}\}}$, with zero meaning no trade. Hold 14:00–14:59. Short holders may buy before weekend gap risk. The fixed calendar sign is independent of the price moves driving H06 and H11. Calendar CT weekdays. I would refuse this myself. A 7–9 tick mean needs 49–64% of RMS, with no observable positioning filter. [Weekend risk mechanism](https://onlinelibrary.wiley.com/doi/10.1002/fut.70128)

Seven to nine ticks is 15–28% of RMS for ranks 1–3. That leaves room for a concentrated flow effect, with no directional evidence from this audit.
