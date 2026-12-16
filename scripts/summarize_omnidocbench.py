"""Print the OmniDocBench leaderboard metrics from the official evaluator output.

Uses the page-level "ALL" values of <result>/predictions_quick_match_metric_result.json, the same
numbers the leaderboard reports:
    Overall = ((1 - Text Edit) * 100 + Formula CDM + Table TEDS) / 3

    python scripts/summarize_omnidocbench.py result/predictions_quick_match_metric_result.json
"""
import json
import sys


def main():
    path = sys.argv[1]
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    page = lambda block, metric: d[block]["page"][metric]["ALL"]  # noqa: E731
    text = page("text_block", "Edit_dist")
    cdm = page("display_formula", "CDM") * 100
    teds = page("table", "TEDS") * 100
    teds_s = page("table", "TEDS_structure_only") * 100
    ro = page("reading_order", "Edit_dist")
    overall = ((1 - text) * 100 + cdm + teds) / 3
    fallback = d.get("match_debug", {}).get("text_match_fallback_counts", {})
    print(f"Overall      {overall:.4f}")
    print(f"Text Edit    {text:.5f}")
    print(f"Formula CDM  {cdm:.4f}")
    print(f"Table TEDS   {teds:.4f}")
    print(f"Table TEDS-S {teds_s:.4f}")
    print(f"ReadOrder    {ro:.5f}")
    if fallback:
        print(f"match fallbacks: {fallback}")


if __name__ == "__main__":
    main()
