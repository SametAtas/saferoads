from __future__ import annotations

import pandas as pd

# Safe System prescribes that a posted limit should not exceed the speed at
# which a road user who makes a mistake can still survive the crash for that
# road's context. The recommended limit is therefore the context's Safe System
# reference speed (safe_speed_kmh) - already vision-corrected where street
# imagery lifted a structurally divided road to the motorway reference. Turning
# the diagnostic ("this limit is misaligned") into a prescription ("set it to
# X") is what makes the output a tool a ministry can act on rather than a report.


def recommend_limits(scored: pd.DataFrame) -> pd.DataFrame:
    """Append a prescriptive recommended limit and the change from the posted one.

    recommended_limit_kmh is the Safe System reference for the segment's context.
    recommended_change_kmh = recommended - posted: a negative value means "lower
    the posted limit by this many km/h to the survivable speed"; a value >= 0
    means the posted limit is already at or below the survivable reference and
    needs no reduction. Input frame is not mutated.
    """
    out = scored.copy()
    out["recommended_limit_kmh"] = out["safe_speed_kmh"]
    out["recommended_change_kmh"] = out["recommended_limit_kmh"] - out["posted_limit_kmh"]
    return out
