# Round 3 blind declaration

E3 is **retreat / no retreat**. At the signal close, for a sell, test whether
the kth child's high is strictly below the preceding completed child's high.
For a buy, test whether its low is strictly above the preceding child's low.
Ties are no retreat. For k=1 use the final observed child of the previous
eligible parent, including across a session boundary in the same contract.
If the immediately preceding child within the parent has no bars, E3 is
undefined for that order. E1 and E2 retain those orders.

A child that cannot revisit its predecessor's extreme may indicate that the
push into the forming parent's edge has lost momentum. A strict fill then
tests whether a retest reverses despite trading through the limit. I expect
retreat to beat no retreat. There are 48 E3 strict cells, for 192 strict cells
total, plus their 192 touch counterparts.

Apply the frozen gates to gross ticks using discovery BH over all 192 strict
cells. Also test excess against matched mirrors with the same discovery BH
family, and run both screens on each mirror with the others as its benchmark.
Show each mirrored path separately. Use the round 2 convention of crediting a
better opening price on an eligible limit fill.
