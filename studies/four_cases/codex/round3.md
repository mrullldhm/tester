# Round 3 verdict
CL dev only, in-sample. Discovery 2010–16, judge 2017–21. **No rule passed on all four chains.**
3,983,238 minute bars across 1,685 discovery and 1,291 judge days, counted as max dense day ID + 1. Each retained swing's right candle was available before parent open. Early frozen snapshots matched the owner API on truncated data.

## Primary comparison
Each entry shows **n @ gross ticks**, Codex / Claude. Positive follows the break. Length is one parent duration from entry.

| TF | Swing | Parent, discovery | Parent, judge | Length, discovery | Length, judge |
|---|---|---:|---:|---:|---:|
| 4h | taken now | 729@−4.04 / 732@−4.11 | 668@−2.49 / 666@−2.57 | 729@−4.76 / 732@−5.11 | 668@−1.14 / 666@−1.15 |
| 4h | still above | 3,934@+0.03 / 3,873@+0.01 | 3,002@+0.66 / 3,000@+0.68 | 3,934@−0.48 / 3,873@−0.51 | 3,002@−0.03 / 3,000@+0.02 |
| 4h | old | 1,298@+1.28 / 1,288@+1.37 | 935@−0.50 / 934@−0.49 | 1,298@+0.86 / 1,288@+1.02 | 935@+0.23 / 934@+0.13 |
| 1h | taken now | 3,802@+0.10 / 3,805@+0.09 | 2,948@−0.01 / 2,948@−0.02 | 3,804@−0.02 / 3,805@−0.04 | 2,948@+0.14 / 2,948@+0.12 |
| 1h | still above | 16,005@−0.47 / 15,753@−0.49 | 12,551@−0.36 / 12,519@−0.35 | 16,011@−0.70 / 15,753@−0.73 | 12,552@−0.11 / 12,519@−0.11 |
| 1h | old | 6,928@−0.19 / 6,871@−0.22 | 4,967@−0.04 / 4,963@−0.04 | 6,928@−0.15 / 6,871@−0.15 | 4,968@−0.46 / 4,963@−0.50 |
| 15m | taken now | 15,064@+0.30 / 14,983@+0.30 | 11,513@−0.03 / 11,508@−0.02 | 15,081@+0.41 / 14,986@+0.38 | 11,515@−0.10 / 11,509@−0.13 |
| 15m | still above | 61,000@−0.15 / 59,802@−0.16 | 47,266@−0.11 / 47,129@−0.11 | 61,170@−0.21 / 59,830@−0.22 | 47,279@−0.15 / 47,134@−0.15 |
| 15m | old | 22,026@−0.24 / 21,819@−0.25 | 17,049@−0.12 / 17,026@−0.11 | 22,053@−0.38 / 21,828@−0.39 | 17,058@−0.18 / 17,027@−0.21 |
| 5m | taken now | 38,809@+0.10 / 37,489@+0.09 | 29,007@−0.04 / 28,837@−0.04 | 39,055@+0.20 / 37,541@+0.21 | 29,038@−0.12 / 28,841@−0.11 |
| 5m | still above | 197,097@−0.09 / 188,943@−0.10 | 151,527@−0.07 / 150,477@−0.07 | 198,916@−0.14 / 189,483@−0.14 | 151,761@−0.12 / 150,556@−0.12 |
| 5m | old | 62,889@−0.30 / 61,547@−0.32 | 49,152@−0.18 / 48,978@−0.19 | 63,273@−0.22 / 61,634@−0.21 | 49,193@−0.19 / 48,985@−0.21 |

## Passes and coins
- At 5% BH across 120 discovery cells, 49/104 spec cells and 6/16 rival cells passed. Of these, 19 spec and 4 rival cells kept their sign with judge p < .05. Claude had 47/104 discovery hits and 21 repeats. Both runners had zero repeats at 1.4 ticks.
- The only Codex primary group with a common sign was the still-above length fade. In 4h, 1h, 15m, 5m order it made 0.03, 0.11, 0.15, 0.12 ticks in judge (p .97, .60, .004, < .001). Claude's 4h estimate went 0.02 tick the other way.
- The 4h taken-now parent-end fade made 2.49 ticks with p = .154. The largest significant judge move across all 120 cells was 0.36 tick in absolute value. None of the eight entries at the swing break itself repeated after discovery BH.
- All four coins had zero BH hits and zero groups with a common sign. Two coins still produced isolated judge cells meeting p < .05, 1.4 ticks, and matching discovery signs (one and five cells). The real repeats were too small to pay.
- Old swings ended one-sided most often and still-above swings least often on every chain, in the real tape and in the four-coin average during judge. On 5m the real shares for old, taken, still above were 94.0%, 93.1%, 90.9%, against coin averages of 93.6%, 92.8%, 90.1%. The CSV has all final-case shares.

## Rival
Aligned length returns in judge were −0.14, +0.04, −0.09, −0.21 ticks from 4h down to 5m. All four rival repeats were on 5m. No rival cell met the cost hurdle and no rival group kept the same sign across chains.

## Mismatches and bugs
- Claude's path-study filter requires deeper child history and a valid previous *case* even though this test only needs the previous candle's range. It requires a print in the scheduled child closing minute. Codex accepts the next print's close in a gap and uses the range visible then. These filters change eligibility and can change the first one-sided child. The largest count gaps were 9,433 in discovery and 1,205 in judge, both for 5m still above at the length exit.
- Claude indexes the timed close from the signal minute, shortening the hold if the entry open is delayed by missing minutes. In continuous trading its mark is at the same nominal time as Codex's open. Claude also caps at the last pre-15:10 close. Codex uses the first available cutoff open. Claude's swing contract check uses the swing candle's first minute, so it can admit a roll-spanning swing candle. Codex checks both ends.
- Claude's final-case percentages inherit its trading filters. Codex counts post-cutoff signals for final cases and counts eligible fills separately. The largest primary mean differences were 0.35 tick in discovery and 0.09 tick in judge. The only judge sign disagreement was the 4h still-above length cell.
- The first Codex attempt repeatedly converted whole-tape timestamps to Python objects and was stopped. The completed runs used native UTC datetime values internally. The independent snapshot comparison covered an early sample, alongside the right-candle check on every retained point.

**Vote:** Close the four-case plus swing strategy idea. Earlier rounds found some value for forecasting candle shape and Round 3 found small short-horizon fades. The tests yielded no rule that pays 1.4 ticks across all four chains.
