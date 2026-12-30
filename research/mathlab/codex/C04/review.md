# H17 breaker review

**Fix before freeze.** Discovery requires five positive full years, but the spec identifies only four eligible full years. Freeze an attainable gate and its denominator before scoring.

**Features, sampling, training start, penalty and scaling are met.** The build uses all 15 specified columns at six hourly slots, starts history on 2010-06-01, and refits each scored year on earlier complete labeled rows with ridge penalty 3000 and no intercept. Standardization uses training population moments. Slot scaling and volume baselines use prior days only. Freeze zero denominators as missing and zero training standard deviations as unit scale. VWAP uses all available session bars with the specified endpoint contract check.

**Purge and hurdle are met.** Labels end within their trading day. Scoring never requires today's label or its future bars. A signal requires an absolute forecast strictly above $48.08 per CL after undoing slot scaling. The prefix check preserved the signal inputs with the forward label removed.

**Label alignment is partial.** The label matches next-minute open to the 60th held bar's close on uninterrupted, unstopped open fills. Limits, stops, missing minutes, roll and session exits can change those prices or bars. Freeze this as a price-move proxy explicitly.

**Exits are met under the written engine convention.** The tape uses the fill bar as bar one, touch limits, signal-anchored stops including gaps, and flatten, roll and day-end exits. State the engine offset explicitly as 59 bars after fill. Last-bar exits assume the boundary is known when that bar closes.

**Pre-freeze hurdle change.** Acceptable for exploratory discovery. Counts informed the switch from twice stressed cost to one times stressed cost after the draft missed the 120-trade gate. The revised hurdle has a cost basis, and only those two thresholds were tried before any profit or forecast accuracy was examined. Disclose the count-based adjustment, freeze 2.404 ticks, and carry it unchanged into confirm.
