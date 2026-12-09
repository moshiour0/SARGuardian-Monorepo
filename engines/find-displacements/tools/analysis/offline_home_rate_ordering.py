#!/usr/bin/env python3
"""Offline home-rate ordering evaluation — ANALYSIS ONLY, NOT production.

Implements the single-key home-rate ordering specified in
``master-validation/phase6-ranking/ranking-proposal.md`` ("Design target")
exactly, and evaluates it on retained run artifacts (stage2-result.json +
candidates.geojson). It is an offline evaluation script:

- It is never imported by, and never wired into, any production path: no
  screen, Stage 2, aggregate, API, or dashboard code calls it.
- Its output is a display-ordering evaluation, not a validated ranking. It
  must not be presented as a ranking capability, a priority score, or a risk
  probability, and it must not be shown in any user-facing list.
- No weights, no composite score, no hazard score. Movement-anomaly
  priority, evidence quality, hazard context, and expert-review priority
  stay separate; this script orders on one key only (home pooled rate).

Ordering key (single key, no composite):
  home-series inverse-variance pooled GOFF rate, mm/day, descending — the
  Stage 2 pooled estimator (stage2_flagged_velocity.py, lines 470-487),
  applied to the polygon's home series only. No cross-track averaging, no
  max-pair substitution. Input: per-pair interval rates and standard errors
  from stage2-result.json (MEASURED/BELOW_FLOOR pairs with finite SE > 0
  only). Units: mm/day throughout.

Tie-breaks (deterministic, in order):
  (1) more usable home pairs first;
  (2) smaller pooled SE first;
  (3) larger pixels_approx first (from candidates.geojson; skipped with a
      recorded note when pixels are unavailable);
  (4) candidate ID ascending.

Missing-data rules:
  A polygon with no usable home pair has no rate and is listed AFTER all
  rated polygons, in file order, explicitly marked "no velocity - unranked",
  never zero-filled and never silently dropped. A polygon whose home series
  is WITHHELD on a cross-track has no cross-track rate; that is reported,
  not imputed.

Track rule: the ordering is per home series and is labelled with the track.
A track-independent ordering does not exist while cross-track rates are
uncorrelated; this script also emits the per-home-series sub-orderings and
a cross-track rank table for every Top-10 candidate.

Usage (read-only on the artifacts; writes only --out):
  python offline_home_rate_ordering.py \
      --stage2 <stage2-result.json> --candidates <candidates.geojson> \
      --run-label FD-23 \
      --positive-a GOFF_PR_P05023_A098_F016_BW4000_SH-C009 \
      --positive-b GOFF_PR_P05023_A098_F016_BW4000_SH-C009,GOFF_PR_P05023_A098_F016_BW4000_SH-C023 \
      --out offline-ordering-fd23.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

SCHEMA_VERSION = "sarguardian-offline-home-rate-ordering/1.0"
PRE_REGISTRATION = "candidate-ranking-pre-registration-v1.0"
UNRANKED_MARK = "no velocity - unranked"

# Frozen spec, mirrored in docs/policies/candidate-ranking-pre-registration-v1.0.json.
# test_candidate_ranking_pre_registration.py asserts the JSON and these
# constants agree; change the spec only by freezing a new pre-registration
# version, never by editing either file in place.
ORDERING_KEY = "home-series inverse-variance pooled GOFF rate, mm/day, descending"
TIE_BREAKS = [
    "more usable home pairs first",
    "smaller pooled SE first",
    "larger pixels_approx first",
    "candidate ID ascending",
]
MISSING_DATA_RULE = (
    "Polygons with no usable home pair are listed after all rated "
    "polygons, in file order, marked 'no velocity - unranked'; never "
    "zero-filled, never silently dropped."
)


def series_id_from_key(series_key):
    """["PR","048","D","074","2000","SH","P05023"] -> GOFF_PR_P05023_D048_F074_BW2000_SH."""
    if not series_key or len(series_key) < 7:
        return None
    return (
        f"GOFF_{series_key[0]}_{series_key[6]}_{series_key[2]}{series_key[1]}"
        f"_F{series_key[3]}_BW{series_key[4]}_{series_key[5]}"
    )


def pool_interval_rates(pairs):
    """Inverse-variance pool, Stage 2 rule (MEASURED/BELOW_FLOOR, finite SE > 0).

    Returns {"rate","se","lo","hi","n","usable"} or None when no pair is usable.
    "usable" keeps the (rate, se) pairs so leave-one-pair-out can re-pool.
    """
    usable = []
    for pair in pairs or []:
        if pair.get("status") not in {"MEASURED", "BELOW_FLOOR"}:
            continue
        rate = pair.get("interval_rate_mm_day")
        se = pair.get("interval_rate_standard_error_mm_day")
        if rate is None or se is None:
            continue
        try:
            rate = float(rate)
            se = float(se)
        except (TypeError, ValueError):
            continue
        if not (math.isfinite(rate) and math.isfinite(se)) or se <= 0:
            continue
        usable.append((rate, se))
    if not usable:
        return None
    weights = [1.0 / (se * se) for _, se in usable]
    total_weight = sum(weights)
    rate = sum(w * r for w, (r, _) in zip(weights, usable)) / total_weight
    se = math.sqrt(1.0 / total_weight)
    return {
        "rate": rate,
        "se": se,
        "lo": rate - 1.96 * se,
        "hi": rate + 1.96 * se,
        "n": len(usable),
        "usable": usable,
    }


def home_entry(polygon):
    """The GOFF series entry whose series matches the polygon's home series."""
    home_id = polygon.get("series_id")
    if home_id:
        for entry in polygon.get("goff", []):
            if series_id_from_key(entry.get("series_key")) == home_id:
                return entry
    measured = [g for g in polygon.get("goff", []) if g.get("status") == "MEASURED"]
    if measured:
        return measured[0]
    goff = polygon.get("goff", [])
    return goff[0] if goff else None


def load_run(stage2_path, candidates_path):
    """Load one run's polygons with home pooled rates and Stage 1 pixels."""
    stage2 = json.loads(Path(stage2_path).read_text(encoding="utf-8"))
    screen = {}
    pixels_available = False
    if candidates_path:
        geojson = json.loads(Path(candidates_path).read_text(encoding="utf-8"))
        for feature in geojson.get("features", []):
            props = feature.get("properties", {})
            cid = props.get("candidate_id")
            if cid:
                screen[cid] = props
        pixels_available = any(
            isinstance(p.get("pixels_approx"), (int, float)) for p in screen.values()
        )
    rows = []
    for file_index, polygon in enumerate(stage2.get("polygons", []), 1):
        cid = polygon.get("candidate_id")
        props = screen.get(cid, {})
        home = home_entry(polygon)
        pooled = pool_interval_rates(home.get("pairs", [])) if home else None
        per_series = {}
        for entry in polygon.get("goff", []):
            sid = series_id_from_key(entry.get("series_key"))
            if sid is None:
                continue
            pooled_series = pool_interval_rates(entry.get("pairs", []))
            per_series[sid] = {
                "status": entry.get("status"),
                "rate": pooled_series["rate"] if pooled_series else None,
                "se": pooled_series["se"] if pooled_series else None,
                "n": pooled_series["n"] if pooled_series else 0,
            }
        pixels = props.get("pixels_approx")
        rows.append(
            {
                "file_index": file_index,
                "candidate_id": cid,
                "series_id": polygon.get("series_id"),
                "status": polygon.get("status"),
                "pixels_approx": int(pixels) if isinstance(pixels, (int, float)) else None,
                "area_km2_approx": props.get("area_km2_approx"),
                "pairs_with_candidate": props.get("pairs_with_candidate"),
                "pair_persistence_median": props.get("pair_persistence_median"),
                "mean_cross_pair_directional_coherence": props.get(
                    "mean_cross_pair_directional_coherence"
                ),
                "home_pooled": pooled,
                "per_series": per_series,
                "home_pairs_usable": pooled["usable"] if pooled else [],
            }
        )
    return {
        "stage2_status": stage2.get("status"),
        "contract_version": stage2.get("contract_version"),
        "flagging_policy_version": stage2.get("flagging_policy_version"),
        "science_revision": stage2.get("science_revision"),
        "originating_job_id": stage2.get("originating_job_id"),
        "pixels_available": pixels_available,
        "rows": rows,
    }


def _sort_key(row, rate_key="rate"):
    """Sort key for the proposal ordering.

    Rated rows only: (-rate, -usable pairs, pooled SE, -pixels, candidate ID).
    pixels_approx None sorts as -infinity (after any real pixel count) when
    pixels are unavailable for a row; the caller records that.
    """
    pooled = row["home_pooled"]
    rate = pooled[rate_key] if rate_key == "rate" else pooled["rate"] - 1.96 * pooled["se"]
    pixels = row["pixels_approx"]
    return (
        -rate,
        -pooled["n"],
        pooled["se"],
        -(pixels if pixels is not None else -1),
        row["candidate_id"],
    )


def order_rows(rows, rate_key="rate"):
    """Full ordering: rated polygons by the proposal key, then unrated in file order.

    Returns a list of row dicts with "rank" (1-based position in the full
    list) and "unranked" (True exactly for polygons with no usable home pair).
    """
    rated = [r for r in rows if r["home_pooled"] is not None]
    unrated = [r for r in rows if r["home_pooled"] is None]
    rated_sorted = sorted(rated, key=lambda r: _sort_key(r, rate_key))
    ordered = rated_sorted + sorted(unrated, key=lambda r: r["file_index"])
    for rank, row in enumerate(ordered, 1):
        row["rank"] = rank
        row["unranked"] = row["home_pooled"] is None
    return ordered


def per_series_orderings(rows):
    """Per-home-series sub-orderings: each series' polygons by home rate.

    Returns {series_id: [{candidate_id, in_series_rank, home_rate, ...}]}.
    Unrated polygons in a series are listed after the rated ones of that
    series, in file order, marked unranked — the same missing-data rule,
    applied within the series.
    """
    by_series = {}
    for row in rows:
        by_series.setdefault(row["series_id"], []).append(row)
    out = {}
    for series_id, members in sorted(by_series.items(), key=lambda kv: str(kv[0])):
        rated = [r for r in members if r["home_pooled"] is not None]
        unrated = [r for r in members if r["home_pooled"] is None]
        ordered = sorted(rated, key=lambda r: _sort_key(r)) + sorted(
            unrated, key=lambda r: r["file_index"]
        )
        out[str(series_id)] = [
            {
                "in_series_rank": i,
                "candidate_id": r["candidate_id"],
                "home_rate_mm_day": r["home_pooled"]["rate"] if r["home_pooled"] else None,
                "home_se_mm_day": r["home_pooled"]["se"] if r["home_pooled"] else None,
                "usable_home_pairs": r["home_pooled"]["n"] if r["home_pooled"] else 0,
                "pixels_approx": r["pixels_approx"],
                "unranked": r["home_pooled"] is None,
                "unranked_mark": UNRANKED_MARK if r["home_pooled"] is None else None,
            }
            for i, r in enumerate(ordered, 1)
        ]
    return out


def loo_rank_ranges(rows, ordered):
    """Leave-one-pair-out re-pooling and re-ordering.

    For every polygon and every usable home pair, drop that pair, re-pool
    the polygon, re-order the full list, and record the polygon's new rank.
    Returns {candidate_id: {base_rank, rank_min, rank_max, max_shift, ...}}
    plus the largest single rank shift in the run and the distinct Top-5 sets.
    """
    base_rank = {r["candidate_id"]: r["rank"] for r in ordered}
    ranges = {r["candidate_id"]: [r["rank"]] for r in ordered}
    top5_sets = set()
    top5_sets.add(tuple(r["candidate_id"] for r in ordered[:5]))
    max_shift = {"shift": 0, "candidate_id": None, "base_rank": None, "new_rank": None}
    n_variants = 0
    for row in rows:
        usable = row["home_pairs_usable"]
        for drop_index in range(len(usable)):
            remaining = [p for i, p in enumerate(usable) if i != drop_index]
            if not remaining:
                continue
            weights = [1.0 / (se * se) for _, se in remaining]
            total_weight = sum(weights)
            new_rate = sum(w * r for w, (r, _) in zip(weights, remaining)) / total_weight
            new_se = math.sqrt(1.0 / total_weight)
            variant_rows = []
            for other in rows:
                if other["candidate_id"] == row["candidate_id"]:
                    variant_rows.append(
                        {
                            **other,
                            "home_pooled": {
                                "rate": new_rate,
                                "se": new_se,
                                "n": len(remaining),
                            },
                        }
                    )
                else:
                    variant_rows.append(other)
            variant_ordered = order_rows(variant_rows)
            n_variants += 1
            top5_sets.add(tuple(r["candidate_id"] for r in variant_ordered[:5]))
            for v in variant_ordered:
                ranges[v["candidate_id"]].append(v["rank"])
                shift = abs(v["rank"] - base_rank[v["candidate_id"]])
                if shift > max_shift["shift"]:
                    max_shift = {
                        "shift": shift,
                        "candidate_id": v["candidate_id"],
                        "base_rank": base_rank[v["candidate_id"]],
                        "new_rank": v["rank"],
                    }
    out = {}
    for cid, ranks in ranges.items():
        out[cid] = {
            "base_rank": base_rank[cid],
            "rank_min": min(ranks),
            "rank_max": max(ranks),
            "max_shift": max(ranks) - min(ranks) if len(ranks) > 1 else 0,
        }
    return {
        "n_variants": n_variants,
        "per_candidate": out,
        "max_rank_shift": max_shift,
        "n_distinct_top5_sets": len(top5_sets),
        "distinct_top5_sets": sorted(list(top5_sets)),
    }


def rank_metrics(ordered, positives):
    """Recall@k / Precision@k / MRR / NDCG for one labelling.

    Returns None when the run has no positives (metrics undefined, not zero).
    """
    if not positives:
        return None
    positions = {}
    for row in ordered:
        if row["candidate_id"] in positives:
            positions[row["candidate_id"]] = row["rank"]
    n_pos = len(positives)

    def recall(k):
        return sum(1 for r in positions.values() if r <= k) / n_pos

    def precision(k):
        return sum(1 for r in positions.values() if r <= k) / k

    def dcg(k):
        total = 0.0
        for rank in positions.values():
            if rank <= k:
                total += 1.0 / math.log2(rank + 1)
        return total

    def idcg(k):
        # Ideal DCG: positives at ranks 1..min(n_pos, k).
        return sum(1.0 / math.log2(i + 1) for i in range(1, min(n_pos, k) + 1))

    mrr = sum(1.0 / r for r in positions.values()) / n_pos if positions else 0.0
    return {
        "n_positive": n_pos,
        "ranks_of_positives": sorted(positions.values()),
        "recall@1": recall(1),
        "recall@3": recall(3),
        "recall@5": recall(5),
        "precision@1": precision(1),
        "precision@3": precision(3),
        "precision@5": precision(5),
        "mrr": mrr,
        "ndcg@5": (dcg(5) / idcg(5)) if idcg(5) else 0.0,
        "ndcg@10": (dcg(10) / idcg(10)) if idcg(10) else 0.0,
        "ndcg@all": (dcg(len(ordered)) / idcg(len(ordered))) if idcg(len(ordered)) else 0.0,
    }


def _ranks(values):
    """Average ranks for Spearman (1-based, ties averaged)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman(xs, ys):
    """Spearman rho (stdlib only). Returns (rho, n)."""
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    n = len(pairs)
    if n < 3:
        return None, n
    rx = _ranks([p[0] for p in pairs])
    ry = _ranks([p[1] for p in pairs])
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    if den == 0:
        return None, n
    return num / den, n


def cross_track_table(rows, top_ids):
    """For each Top-10 candidate: its rank under each measured series.

    A series' ordering pools that series' rates over every polygon measured
    in it (same pooled estimator, same tie-breaks within the series).
    A polygon not measured in a series has no rate there (null, not imputed).
    """
    series_ids = sorted({s for r in rows for s in r["per_series"]})
    table = {}
    for cid in top_ids:
        entry = {"candidate_id": cid, "ranks": {}, "rates": {}}
        for sid in series_ids:
            measured = []
            for row in rows:
                info = row["per_series"].get(sid)
                if info and info["rate"] is not None:
                    measured.append((row["candidate_id"], info["rate"], info["n"], info["se"]))
            measured.sort(key=lambda t: (-t[1], -t[2], t[3], t[0]))
            rank = next((i for i, t in enumerate(measured, 1) if t[0] == cid), None)
            rate = next((t[1] for t in measured if t[0] == cid), None)
            entry["ranks"][sid] = rank
            entry["rates"][sid] = rate
            entry.setdefault("n_measured", {})[sid] = len(measured)
        table[cid] = entry
    cross_rho = {}
    series_pairs = [
        (a, b) for i, a in enumerate(series_ids) for b in series_ids[i + 1 :]
    ]
    for a, b in series_pairs:
        xs, ys = [], []
        for row in rows:
            ra = row["per_series"].get(a, {}).get("rate")
            rb = row["per_series"].get(b, {}).get("rate")
            if ra is not None and rb is not None:
                xs.append(ra)
                ys.append(rb)
        rho, n = spearman(xs, ys)
        cross_rho[f"{a}__vs__{b}"] = {"rho": rho, "n_pairs": n}
    return {"candidates": table, "cross_track_spearman": cross_rho}


def evaluate(stage2_path, candidates_path, run_label, positives_a, positives_b):
    """Run the full offline evaluation for one run. Returns the result dict."""
    run = load_run(stage2_path, candidates_path)
    rows = run["rows"]
    ordered = order_rows([dict(r) for r in rows])
    lcb_ordered = order_rows([dict(r) for r in rows], rate_key="lcb")
    loo = loo_rank_ranges(rows, ordered)
    top10 = [r["candidate_id"] for r in ordered[:10]]
    cross = cross_track_table(rows, top10)

    def public_row(row):
        pooled = row["home_pooled"]
        return {
            "rank": row["rank"],
            "candidate_id": row["candidate_id"],
            "home_series": row["series_id"],
            "status": row["status"],
            "home_rate_mm_day": pooled["rate"] if pooled else None,
            "home_se_mm_day": pooled["se"] if pooled else None,
            "home_lo_mm_day": pooled["lo"] if pooled else None,
            "home_hi_mm_day": pooled["hi"] if pooled else None,
            "usable_home_pairs": pooled["n"] if pooled else 0,
            "pixels_approx": row["pixels_approx"],
            "unranked": row["unranked"],
            "unranked_mark": UNRANKED_MARK if row["unranked"] else None,
        }

    lcb_top10 = [r["candidate_id"] for r in lcb_ordered[:10]]
    point_top10 = [r["candidate_id"] for r in ordered[:10]]
    stability_flags = []
    for row in ordered[:5]:
        info = loo["per_candidate"][row["candidate_id"]]
        if info["rank_max"] - info["rank_min"] > 5:
            stability_flags.append(
                {
                    "candidate_id": row["candidate_id"],
                    "base_rank": row["rank"],
                    "rank_min": info["rank_min"],
                    "rank_max": info["rank_max"],
                }
            )
    return {
        "schema_version": SCHEMA_VERSION,
        "pre_registration": PRE_REGISTRATION,
        "run_label": run_label,
        "stage2_path": str(stage2_path),
        "candidates_path": str(candidates_path) if candidates_path else None,
        "stage2_status": run["stage2_status"],
        "contract_version": run["contract_version"],
        "flagging_policy_version": run["flagging_policy_version"],
        "science_revision": run["science_revision"],
        "originating_job_id": run["originating_job_id"],
        "pixels_available": run["pixels_available"],
        "n_candidates": len(rows),
        "n_rated": sum(1 for r in rows if r["home_pooled"] is not None),
        "n_unranked": sum(1 for r in rows if r["home_pooled"] is None),
        "ordering_key": ORDERING_KEY,
        "tie_breaks": list(TIE_BREAKS),
        "missing_data_rule": MISSING_DATA_RULE,
        "ordering": [public_row(r) for r in ordered],
        "per_home_series_orderings": per_series_orderings(rows),
        "metrics_labelling_A": rank_metrics(ordered, set(positives_a)),
        "metrics_labelling_B": rank_metrics(ordered, set(positives_b)),
        "labelling_A_positives": sorted(positives_a),
        "labelling_B_positives": sorted(positives_b),
        "loo": loo,
        "stability_bar_existing_data": {
            "bar": "no Top-5 candidate moves by > 5 positions under leave-one-pair-out",
            "top5_max_shift_exceeds_5": stability_flags,
            "passes_on_existing_data": not stability_flags,
        },
        "lcb_ordering": {
            "top10": lcb_top10,
            "point_rate_top10": point_top10,
            "top10_disagreements": [
                {"position": i + 1, "point_rate": p, "lcb": l}
                for i, (p, l) in enumerate(zip(point_top10, lcb_top10))
                if p != l
            ],
        },
        "cross_track": cross,
        "note": (
            "OFFLINE EVALUATION ONLY. This ordering is the design target from "
            "the ranking proposal, evaluated post hoc on retained artifacts. "
            "It is NOT a validated ranking, NOT wired into any production "
            "path, and must not be shown in the dashboard or quoted as a "
            "priority order."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage2", required=True, help="stage2-result.json path")
    parser.add_argument("--candidates", help="candidates.geojson path (Stage 1)")
    parser.add_argument("--run-label", required=True)
    parser.add_argument("--positive-a", default="",
                        help="comma-separated candidate IDs, labelling A")
    parser.add_argument("--positive-b", default="",
                        help="comma-separated candidate IDs, labelling B")
    parser.add_argument("--out", required=True, help="output JSON path")
    args = parser.parse_args()
    positives_a = [c for c in args.positive_a.split(",") if c.strip()]
    positives_b = [c for c in args.positive_b.split(",") if c.strip()]
    result = evaluate(
        Path(args.stage2),
        Path(args.candidates) if args.candidates else None,
        args.run_label,
        positives_a,
        positives_b,
    )
    Path(args.out).write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"run={args.run_label} n={result['n_candidates']} "
          f"rated={result['n_rated']} unranked={result['n_unranked']}")
    for label in ("metrics_labelling_A", "metrics_labelling_B"):
        metrics = result[label]
        if metrics is None:
            print(f"{label}: undefined (no positives)")
        else:
            print(f"{label}: ranks={metrics['ranks_of_positives']} "
                  f"recall@3={metrics['recall@3']} recall@5={metrics['recall@5']} "
                  f"mrr={metrics['mrr']:.4f} ndcg@5={metrics['ndcg@5']:.4f}")
    print(f"loo variants={result['loo']['n_variants']} "
          f"max_shift={result['loo']['max_rank_shift']}")
    print(f"stability bar on existing data: "
          f"{'PASS' if result['stability_bar_existing_data']['passes_on_existing_data'] else 'FAIL'}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
