**GO WITH CHANGES.** Freeze the all-hours lead, conditional on Step A. It has broader coverage and avoids selecting the `ct:02-10` window after inspecting hourly results. The lead is still a selected winner. The dev in-sample White Reality Check was p = 0.086 across 13,824 grid variants, and the reported max-t test differs from the declared max-PF/random-entry guard. The owner previously researched the check years. Treat this as a replication screen.

**Exact freeze edits**

- Replace “PROTOCOL.md validation gates” and the later “Pass criteria” shorthand with “This freeze’s eight binding gates adopt the protocol’s four proposed validation thresholds under both fill rules. Touch is the official engine baseline and `--through 1` is a binding entry sensitivity. PASS only advances this candidate to the owner’s holdout decision.”
- Replace the rounding and audit bullets with “Gate on raw net PF, passes divided by finished rolling attempts, and subscription cost divided by sequential passes. Nonfinite results fail. Report rolling passes, failures and open attempts, and sequential passes, failures and cost. Audit ten evenly spaced trades per fill rule, including signal timing and entry eligibility. Any discrepancy blocks PASS.”
- Replace the retry bullet with “Capture both runs before reviewing either. Retry only an execution failure before any validation output is observable, with identical inputs and code. Record every outcome. A revealed miss ends this candidate on these years. A later bug invalidates the result without restoring eligibility to pass on these years.”
- Add “Before execution, pin CLI, strategy loader, baseline CSVs, bar inputs and runtime versions. Any mismatch stops the run.”

**Limits.** Binding strict fills is fair if agreed upfront. It changes entry eligibility and can change which subsequent orders trade. Both modes still assume target touches fill and stops have no slippage. Rolling starts overlap and omit open attempts. One favorable stretch can drive both Combine metrics, while both red years and concentrated profits can pass. Centering each saved dev in-sample net distribution at zero and using a day-clustered normal approximation for `wins − 1.10 × losses` gives about **23% per PF gate** at 325 trades. That gives an approximate ceiling for all eight under this model. The two modes share trades, so multiplying their probabilities is inappropriate. The CSVs lack intratrade paths for estimating the joint Combine rate.

**Code and evidence.** `09ca16a` can change trades. Touch withdrawals and revised ambiguous outside-candle ordering can change the 1h/4h/1d level book. `7783a53` looks behavior-preserving for RLM’s completed-candle, nonprovisional calls. The index IDs match the dev in-sample 691 wins and 558 losses, but local mtime is **00:05:36 +0800**, before both source mtimes. Even a later export checks only touch, 13 columns at tolerance, and excludes paths. All eight documented SHA-256 prefixes match. Recomputed touch/strict hashes are `cf2072f0d8a5`/`93984786b9a6` now and `2851bcbfb212`/`d5975c0524dc` at `7ef3d79`.

**Boundaries.** Both periods cold-start ATR, swings and levels. CME-day filtering discards loader padding. I found no end look-ahead. Unfinished candles cannot confirm swings, and the engine closes remaining positions on the final loaded bar.

**Step A after approval**

```bash
for n in 0 1; do
  .venv/bin/python -m cltester.cli test rlm --period dev --through "$n" \
    --set sig_tf=1h reg=confirm sources=all weight=flat tol=0.4 score=50 \
    clv=0.6 entry=close stop=band exit=r1 session=all
done
```

Verify the printed hashes. Compare each new `dev_<hash>.csv` to its corresponding logged baseline, ordered rows and every column exactly, with matching missing values. Stop before validation on any difference.

Static review only. Bar inputs, raw-bar audits and path equality remain unverified.