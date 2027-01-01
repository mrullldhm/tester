# TwinFrame Step 2

## Pine and README

- Rule 1 and Port notes specify the live replay and CL block alignment. Pine uses TradingView timeframe changes. Rule 8 calls for rebuilding after each closed 5m candle, while the chart source rebuilds only under `barstate.islast` (L1581–1582).
- Rule 2 describes early blocks at the start of history. Pine requires at least three prior candles and also requires a prior candle before the selected source (L580–602). The first ATR fallback for zone work is the first true range (L686–698). Under the defaults no zone can form on that first close.
- Rule 3 groups by side and kind. Pine additionally separates inversions and compares their original source identity for duplicates. Inversions can replace one another at the gap overlap threshold. The inherit-on-replacement condition in Pine is any confirmed zone replacing an unconfirmed one, which only affects blocks under these defaults (L495–520).
- Rule 6 describes age from a pool's pivot. The native Pine code stores confirmation index minus eight. This equals the pivot index for script swings. Owner pools use the actual owner pivot index, which can have a different confirmation lag. Day and week ranges follow the specified local trading-day aggregation in place of TradingView's requested series.
- Rules 4, 5 and 7 agree with the Pine event logic under the defaults. Body-close gap mitigation leaves the intrabar FVG removal branches inactive. The score uses the closing HTF count and trend. The view tests in Rule 8 require strict interior intersection, as in Pine.

## Replay choices

- Event timestamps are the 5m opens returned by `tf_candles` (the first observed minute in sparse buckets). Counts use UTC timestamp years. Asia and London range transitions follow Pine's observed 5m session-membership changes using London local time.
- Owner swings use the per-side highest previously observed candle number to admit a new swing. An older observed level keeps its break status if it returns. An older level first seen below that watermark receives no new break or pool.
- In `all`, each renewal records the first eligible 1m hit. When several orders of one side are hit, the highest buy limit or lowest sell limit wins. A simultaneous opposite hit records both sides. `best` selects from the eligible list before looking for a hit.
- Order removals count 5m placement opportunities after the near-edge test, before minute lifetimes or fills. Contract is applied first. The first-touch column counts additional removals. For `best`, a filter removes the order opportunity only when every remaining candidate fails it. The next eligible zone can otherwise take its place.

## Events

| Version | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| owner/liq | 431 | 869 | 938 | 758 | 762 | 750 | 731 | 788 | 6027 |
| owner/noliq | 380 | 776 | 852 | 681 | 697 | 680 | 625 | 714 | 5405 |
| script/liq | 373 | 753 | 800 | 618 | 677 | 642 | 668 | 771 | 5302 |
| script/noliq | 368 | 726 | 781 | 600 | 641 | 627 | 628 | 736 | 5107 |

## Entries

| Version | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| owner/liq/all | 78 | 160 | 170 | 171 | 141 | 166 | 174 | 139 | 1199 |
| owner/liq/best | 57 | 114 | 120 | 126 | 97 | 112 | 99 | 95 | 820 |
| owner/noliq/all | 74 | 150 | 156 | 152 | 128 | 153 | 145 | 125 | 1083 |
| owner/noliq/best | 53 | 87 | 101 | 103 | 91 | 100 | 81 | 73 | 689 |
| script/liq/all | 63 | 134 | 162 | 132 | 130 | 141 | 151 | 132 | 1045 |
| script/liq/best | 47 | 96 | 130 | 97 | 100 | 104 | 94 | 84 | 752 |
| script/noliq/all | 65 | 132 | 152 | 130 | 118 | 139 | 149 | 123 | 1008 |
| script/noliq/best | 47 | 91 | 117 | 90 | 81 | 98 | 91 | 73 | 688 |

## Order removals

| Version | Near-edge pass | Contract removed | First touch removed | Allowed |
| --- | --- | --- | --- | --- |
| owner/liq/all | 1221393 | 215812 | 490437 | 515144 |
| owner/liq/best | 503234 | 55764 | 113907 | 333563 |
| owner/noliq/all | 1223899 | 223674 | 479004 | 521221 |
| owner/noliq/best | 503258 | 57574 | 110483 | 335201 |
| script/liq/all | 1186665 | 217985 | 498231 | 470449 |
| script/liq/best | 496660 | 59146 | 123011 | 314503 |
| script/noliq/all | 1186572 | 219738 | 484731 | 482103 |
| script/noliq/best | 496757 | 60463 | 119039 | 317255 |

## Look-ahead tests

Replayed each prefix from the start and compared every output field through the cut. Events were included only when their 5m candle was available by that minute. The full replay used 2,576,766 minute bars through 2017-12-29 21:59 UTC.

| Last minute (UTC) | Matching events | Matching entries |
| --- | --- | --- |
| 2010-06-09 19:15 | 0 | 0 |
| 2010-06-09 19:16 | 0 | 8 |
| 2010-06-20 23:53 | 159 | 46 |
| 2010-06-21 00:00 | 159 | 46 |
| 2010-06-21 21:14 | 165 | 46 |
| 2010-06-21 22:00 | 165 | 46 |
| 2010-07-01 00:01 | 233 | 71 |
| 2017-12-29 21:57 | 21841 | 7284 |
