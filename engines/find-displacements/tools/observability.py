"""Observability state machine for Find Displacements flag results.

Prepared in round 26 (2026-12-08) and wired in round 27. It adds no new
data collection and changes no flagging gate: it derives a four-state
observability verdict from fields already present in every
``screen-summary.json`` produced by the AOI-wide screen (schema
``sarguardian-find-displacements-aoi-screen/1.0``).

States (paper section 6, problem 8 of the round-25 scientific-problems
plan):

- ``FLAGGED_CANDIDATE`` — at least one policy-grade candidate component
  was flagged. The flag is a persistent anomalous-displacement
  candidate for human review, not a confirmed movement.
- ``NO_CANDIDATE_ADEQUATE_OBSERVABILITY`` — no candidate was flagged,
  and at least one series could have tested persistence (pair_count >=
  minimum_pairs_for_persistence, valid pixels present, series status
  EXPLORATORY_RANKING_ONLY). This is a no-flag result under adequate
  observability; it is still not proof of stability.
- ``INSUFFICIENT_OBSERVABILITY`` — no candidate was flagged and no
  series could have tested persistence (every series has too few pairs
  or no valid pixels). No observability verdict can be drawn.
- ``PROCESSING_FAILED`` — the screen itself did not complete
  (top-level status is not COMPLETED_EXPLORATORY_RANKING).

Plug-in point: ``run_aoi_wide_screen`` in
``aoi_wide_displacement_screen.py`` attaches the returned dict to the
screen summary as ``observability`` before ``screen-summary.json`` is
written, so the state flows into the dashboard manifest assembled by
``aggregate_aoi_run.py``. The aggregate fallback for a failed screen
derives the same field, so a failed screen reports
``PROCESSING_FAILED`` instead of carrying no observability field. The
dashboard renders the state and the reason string verbatim; it must
not render INSUFFICIENT_OBSERVABILITY or NO_CANDIDATE_* as "stable".

Note on the prepared patch: its draft named
``apps/api/science_adapter/run_displacement.py`` ``run_job`` as the
plug-in point, but that worker never loads a screen summary — its
candidate screening is recorded as SKIPPED_UNSUPPORTED_CUSTOM_AOI —
so no state can be derived there. The wiring therefore lands where
the screen summary is actually produced, with no change to
``run_displacement.py``.

No tokens, no network calls, no new dependencies. Pure function over
a dict; the test file exercises it against the stored FD-23, FD-24,
FD-25, FD-26, FD-27 and FD-28 screen summaries (series fields
recorded as literals) and against the screen function itself.
"""

from __future__ import annotations

from typing import Any

FLAGGED_CANDIDATE = "FLAGGED_CANDIDATE"
NO_CANDIDATE_ADEQUATE_OBSERVABILITY = "NO_CANDIDATE_ADEQUATE_OBSERVABILITY"
INSUFFICIENT_OBSERVABILITY = "INSUFFICIENT_OBSERVABILITY"
PROCESSING_FAILED = "PROCESSING_FAILED"

_COMPLETED = "COMPLETED_EXPLORATORY_RANKING"
_RANKING_ONLY = "EXPLORATORY_RANKING_ONLY"


def _series_testable(series: dict[str, Any]) -> bool:
    """True when one series could have tested persistence at all."""
    pair_count = int(series.get("pair_count") or 0)
    minimum_pairs = int(
        series.get("minimum_pairs_for_persistence")
        or series.get("minimum_pairs") or 2
    )
    valid_union = int(series.get("valid_union_pixels") or 0)
    return (
        series.get("status") == _RANKING_ONLY
        and pair_count >= minimum_pairs
        and valid_union > 0
    )


def derive_observability_state(screen_summary: dict[str, Any]) -> dict[str, Any]:
    """Derive the observability state of one Find Displacements screen.

    Input is a parsed ``screen-summary.json`` dict. Returns a dict with
    ``state``, a human-readable ``reason``, the ``candidate_count``, the
    number of testable series, and a per-series breakdown.
    """
    candidate_count = int(screen_summary.get("candidate_count") or 0)
    series = screen_summary.get("series") or []
    breakdown = [
        {
            "series_id": s.get("series_id"),
            "status": s.get("status"),
            "pair_count": int(s.get("pair_count") or 0),
            "valid_union_pixels": int(s.get("valid_union_pixels") or 0),
            "candidate_components": int(s.get("candidate_components") or 0),
            "testable": _series_testable(s),
        }
        for s in series
    ]
    testable = sum(1 for b in breakdown if b["testable"])

    if screen_summary.get("status") != _COMPLETED:
        state = PROCESSING_FAILED
        reason = (
            "Screen did not complete (status "
            f"{screen_summary.get('status')!r}); no flag or no-flag "
            "verdict can be drawn."
        )
    elif candidate_count > 0:
        state = FLAGGED_CANDIDATE
        reason = (
            f"{candidate_count} policy-grade candidate component(s) "
            "flagged; a flag is a persistent anomalous-displacement "
            "candidate for human review, not a confirmed movement."
        )
    elif testable > 0:
        state = NO_CANDIDATE_ADEQUATE_OBSERVABILITY
        reason = (
            "No candidate flagged, and "
            f"{testable} of {len(breakdown)} series could have tested "
            "persistence (≥2 pairs, valid pixels present). This is a "
            "no-flag result under adequate observability; it is not "
            "proof of stability."
        )
    else:
        state = INSUFFICIENT_OBSERVABILITY
        reason = (
            "No candidate flagged and no series could have tested "
            "persistence (every series has too few pairs or no valid "
            "pixels). No observability verdict can be drawn."
        )

    return {
        "state": state,
        "reason": reason,
        "candidate_count": candidate_count,
        "testable_series": testable,
        "series_count": len(breakdown),
        "series": breakdown,
    }
