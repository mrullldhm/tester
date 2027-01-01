Round 4: attack the RLM freeze and its limits. Repo /home/mrullldhm/personal/tradingview-tester.
STATIC REVIEW ONLY. The owner has not allowed any run. Do NOT run a backtest, signals(), the CLI `test` command, or
any script under studies/. Do NOT open any bar data (data/) or load any period. You may read code, docs, git history,
results/ledger.csv and saved dev trade files (results/rlm/dev_*.csv). Do not edit files. Do not use git commands that change
state.
Read: docs/strategies/rlm/README.md (section "Check-years freeze 2022-2024"), docs/PROTOCOL.md, docs/ENGINE.md,
docs/SWINGS.md, studies/rlm/findings.md, strategies/rlm.py, cltester/{cli,strategy,swings,engine,topstep,metrics,data}.py.
Context: the ledger hash 2851bcbfb212 is reproduced by rlm.py at commit 7ef3d79. rlm.py changed in 09ca16a and
swings.py in 09ca16a and 7783a53 (outside-candle touch invalidation). Claude's evidence that dev trades are unchanged:
web/tools/export_rlm_trades.py asserts equality with the saved run and wrote results/rlm/web-all-hours/index.json
(691+558=1,249) on 2026-11-21 21:34, after the last mtime of rlm.py (01:54) and swings.py (21:19).
Tasks:
1. Attack the choice. Is the all-hours lead the right one version? Any reason it is not a fair freeze?
2. Attack the limits. Loopholes, wrong readings of PROTOCOL.md, ways a lucky or no-edge version passes, ways the
   wording lets us wriggle after a fail. Is making strict fills binding fair? Estimate roughly how often a zero-edge
   version would pass, from the dev trade files (about 325 trades expected in 3 years).
3. Read the two code diffs. Could they change this version's dev trades (reg=confirm, sources=all)? Is Claude's
   evidence sound, and what does it not cover? Verify the frozen hashes and file sha256 values.
4. Is anything in validation different from dev in code terms (cold start, period cut, look-ahead at the end)?
5. State exactly how you would do the Step A reproduction check once allowed (command, comparison). Do not run it.
Reply <= 600 words, verdict first: GO, GO WITH CHANGES (list exact text changes) or NO GO. Label every performance
number in-sample.
