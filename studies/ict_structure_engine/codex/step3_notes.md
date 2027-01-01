# Step 3 · discovery, 2010-06 through 2017 (in-sample)

**Stop here.** Both versions score **cannot work** under rule 8 at 1 CL and the specified stress cost. Even the fee-only case needs skill above 0.30 for both versions. These are required skills from the payoff model, with no observed trade returns.

## Usable signals and stops

The previous filter compared Chicago clock minutes directly to 15:10 CT and incorrectly excluded evening entries from the next trading day's session.

Of 802 owner and 465 script signals, each loses one to the roll filter and none to completion or a next bar outside its own session. The cutoff at session minute 1330 (15:10 CT) removes another 8 owner and 4 script signals. Using the next observed minute or the next clock minute gives the same eligible rows. The remaining **793 owner** signals span 667 days and **460 script** signals span 416 days, out of 1,942 trading days.

Stops are in ticks, grouped by Chicago trading year. Multiply by three for targets and by $10 for dollars per CL.

| Version | Year | Usable | Mean | Median | P10 | P90 |
|---|---:|---:|---:|---:|---:|---:|
| owner | 2010 | 63 | 9.89 | 9 | 4 | 15 |
| owner | 2011 | 126 | 13.16 | 10.5 | 5 | 24 |
| owner | 2012 | 121 | 9.87 | 7 | 4 | 19 |
| owner | 2013 | 91 | 8.13 | 7 | 3 | 14 |
| owner | 2014 | 110 | 9.22 | 8 | 3 | 17.1 |
| owner | 2015 | 94 | 7.91 | 6 | 3 | 16 |
| owner | 2016 | 99 | 7.25 | 6 | 3 | 12 |
| owner | 2017 | 89 | 5.35 | 4 | 2 | 10.2 |
| **owner** | **All** | **793** | **9.04** | **7** | **3** | **17** |
| script | 2010 | 29 | 12.00 | 11 | 4.8 | 16.2 |
| script | 2011 | 57 | 13.23 | 11 | 5 | 22.8 |
| script | 2012 | 69 | 11.45 | 11 | 4 | 20.2 |
| script | 2013 | 71 | 8.46 | 8 | 3 | 14 |
| script | 2014 | 66 | 10.08 | 7 | 3 | 19.5 |
| script | 2015 | 60 | 11.27 | 9 | 4 | 22.1 |
| script | 2016 | 55 | 7.53 | 7 | 3.4 | 12 |
| script | 2017 | 53 | 5.00 | 4 | 2 | 9 |
| **script** | **All** | **460** | **9.81** | **8** | **3** | **18.1** |

## Break-even and the Combine

E is gross average in R. Each grid cell uses 12,000 random starts. Pass rate is the share of first attempts that pass. Days and cost run through the first pass, including failed attempts and restarts. Days count trading dates inclusively. Billing uses elapsed calendar dates, preserving the calendar gaps across the wrap.

| Version | Cost case | Break-even E | Needed t | Needed E | Needed skill | Pass rate | Median days | Mean cost/pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| owner | Owner | 0.045 | 0.24 | 0.544 | 0.306 | 99.55% | 176 | $481.04 |
| owner | Stress | 0.266 | 0.34 | 0.793 | 0.411 | 99.16% | 172 | $481.97 |
| script | Owner | 0.041 | 0.34 | 0.793 | 0.411 | 99.95% | 175 | $482.23 |
| script | Stress | 0.245 | 0.44 | 1.043 | 0.503 | 99.88% | 163 | $473.54 |

Median days among first-attempt passes at those four rows are 175, 171, 175 and 163. Cost binds in every case. In stress, owner first reaches a 50% pass rate at t = 0.18 (skill 0.236), at $1,434.07 per pass. Script first reaches it at t = 0.16 (skill 0.212), at $2,283.78 per pass. The grid point just before each stress threshold costs $526.64 and $500.54, respectively. At the last grid point below skill 0.30, stress costs $996.82 and $1,288.13 per pass. The needed stress probabilities are 66.4% to reach +1R and then 56.7% to reach +3R for owner, and 70.7% and 63.0% for script.

## What step 4 could see

Two fair-coin standard errors are **0.100R owner** and **0.132R script**. These are about 2.2× and 3.2× fee-only break-even, respectively. Stress break-even is 0.266R and 0.245R, about 2.6× and 1.9× the two-SE widths. The needed stress effects are about 7.9× those widths for both versions. The sample could miss a fee-only edge, and the chance of distinguishing an effect right at stress break-even would still be limited. A clean effect near the Combine requirement should be large enough to see if the test's noise is close to the specified ruler.

## Assumptions that can move the verdict

| Assumption | Direction and size |
|---|---|
| All signals fill and all are traded | **Flattering** for opportunity and likely for edge. A five-minute limit misses runaways and can select pullbacks that keep going. Staying flat before a new entry can further cut frequency. There are 126 owner and 44 script signals that share a trading day with an earlier signal, so those are upper bounds on same-day skips from a prior trade. Fill losses can affect the rest too. Fewer trades can also spare the account some drawdowns. |
| Signal close and stop fix R, with exact fills and no gaps | **Flattering** if stops gap or bars touch both levels and the stop goes first. **Unfair** if entry receives meaningful limit price improvement. A one-tick change is 14.3% of the owner median R and 12.5% of the script median R. The one roll exclusion per version is negligible on count. Old-contract levels can still affect signal quality, and post-entry roll exits are absent. Direction of those exclusions is unknown. |
| Fixed cost across trades | **Flattering** where actual execution exceeds the assumed costs. **Unfair** where it is cheaper or exits at scratch cost less. Each extra tick adds about 0.111R owner or 0.102R script to break-even. At the mean 2017 stop the stress cost is 0.45–0.48R, compared with about 0.18R in 2011. The fee and billing inputs are the study's assumed Topstep rules. |
| Instant break-even protection at +1R, then unlimited time for the barrier model | **Flattering** on protection. The actual stop move can wait for the 5m close, up to four more minutes, and a scratch can become a full loss. Ignoring the 15:10 flatten is **flattering** when it lets wins finish and **unfair** when it lets losses finish. A cutoff can replace outcomes across the −1R to +3R range. Mapping just 5% of all trades from target to flat would cost 0.15R in gross E. |
| One constant push, with independent draws and only three exits | **Flattering** if losses cluster, high-skill episodes fade, or the model overstates follow-through after +1R. **Unfair** if reversals to the stop are rarer, positive outcomes cluster, or strong signals carry the larger stops. There is no measured bound here. Moving 5 percentage points of trades from −1R to +3R changes E by 0.20R. The calendar preserves signal clustering, while the draws omit return clustering. Treating all exits as occurring before the next trade and within the same day can favor either version through timing of P&L. |
| Combine uses realized trade exits, then checks the day-end target | **Flattering** on drawdown. A future winner or scratch can dip through the live loss limit. The gross model can hide nearly one R of early adverse excursion, up to $950 owner or $510 script at the largest recorded stop, before any gaps. The rule assumptions can cut either way: for example, a 50% consistency cap would be **flattering** to the strategy as currently simulated at 55%, understating the consistency-adjusted target by up to 10% relative to the 55% target. |
| Wrapped discovery dates, unlimited resets and calendar billing | **Flattering** for eventual success because there is no deadline and the same opportunity schedule recurs indefinitely. At t = 0 the stress median through retries is 11,376.5 and 13,534.5 trading days. **Unfair** if real billing or restart terms are cheaper or faster. One charge changes cost by $49. Uniform trading-day starts and the synthetic seam can favor or hurt the strategy if real starts and later opportunities differ. |
| Grid and benchmark | The grid is **unfair** by up to one 0.02 t step if the underlying crossing is monotone. First-attempt Monte Carlo error is at most about ±0.9 percentage points at 95%, in either direction. D01 used dollar RMS across trades. Directly comparing its values to the specified R skill is **unfair** here because matching its dollar normalization under this model multiplies the two needed stress ratios by 0.786 and 0.807, giving 0.323 and 0.406. Both still exceed 0.30. The D01 best 0.12 ± 0.07 is a noisy benchmark. A hard boundary can be unfair to a genuinely stronger setup or flattering if the historical best benefited from selection. |
| Step 4's fair-coin precision | **Flattering** if returns are dependent or the matched control adds noise. Halving effective n raises the two-SE widths to about 0.142R and 0.187R. **Unfair** if pairing cancels enough noise or the real exits have lower variance. Two SE is a precision scale. Power depends on the alternative, the control and the matching design. |

I would stop before step 4. The cost gate requires stress skill of 0.411–0.503, roughly 3.4–4.2 times the best point estimate in D01. Both stress ratios exceed 0.30 even with D01's dollar normalization. The arithmetic supports stopping this specific 1 CL trade plan.
