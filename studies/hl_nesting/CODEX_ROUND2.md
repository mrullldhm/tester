# Codex round 2: attack
Same hard rules as CODEX_BRIEF.md (dev only, no git, ulimit -v 3500000, write only under studies/hl_nesting/codex/).
You may now read studies/hl_nesting/claude/ (run.py, lead.py, live.py, edge_fade.py and .txt/.csv outputs) and round 2 of
docs/studies/hl_nesting/README.md. edge_fade outputs may land while you work.
1. Audit Claude's code for look-ahead, wrong nulls, indexing, fill and exit bugs. Reproduce any claimed bug with numbers.
2. Independently reimplement test D (edge fade) from the spec only, before reading edge_fade.py; compare n and mean ticks per cell.
3. Challenge Claude's claims: (a) range extension is below the coin on all pairs; (b) by the block-mirror test the
   reversion is spread over scales, not only 1m bounce; (c) no child-close rule passes all 4 pairs and pays costs;
   (d) Claude's criticism of you: your rules enter only at child closes and average over parent context, so you could
   miss an edge at the extreme itself. Concede or rebut each, with evidence.
4. State your final vote: is there a consistent high/low pattern, is it tradable, what should the owner do next.
Write studies/hl_nesting/codex/round2.md, max 80 lines.
