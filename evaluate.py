#!/usr/bin/env python3
"""
VibeTunes — Reliability Evaluation Test Harness

Runs 8 predefined test cases against the recommendation system and
prints a structured pass/fail report with per-test confidence scores.

Usage:
    python evaluate.py

Exit code 0 = all tests passed, 1 = one or more failures.
Results are also written to evaluation_results.json.
"""

import json
import os
import sys
import time

# Ensure the project root is on the path so imports resolve correctly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

# ── Test cases ────────────────────────────────────────────────────────────────

TEST_CASES = [
    {
        "id": "TC-001",
        "description": "Standard chill/relaxing mood",
        "mood": "I want something chill and relaxing after a long day",
        "expected_energy": "low",
        "expected_keywords": ["chill", "relax", "lo-fi", "ambient", "calm"],
    },
    {
        "id": "TC-002",
        "description": "High-energy workout mood",
        "mood": "I need super high energy music for an intense workout at the gym",
        "expected_energy": "high",
        "expected_keywords": ["energy", "workout", "intense", "gym", "power"],
    },
    {
        "id": "TC-003",
        "description": "Sad / heartbreak mood",
        "mood": "feeling really sad and heartbroken today, need something emotional",
        "expected_energy": "low",
        "expected_keywords": ["sad", "emotional", "slow", "acoustic", "melancholic"],
    },
    {
        "id": "TC-004",
        "description": "Focus and study mood",
        "mood": "I need to focus on studying and need concentration music",
        "expected_energy": "medium",
        "expected_keywords": ["focus", "study", "instrumental", "concentration", "calm"],
    },
    {
        "id": "TC-005",
        "description": "Party / dance mood",
        "mood": "going to a big party tonight, I want to dance and have fun",
        "expected_energy": "high",
        "expected_keywords": ["party", "dance", "fun", "upbeat", "happy"],
    },
    {
        "id": "TC-006",
        "description": "Romantic / date night mood",
        "mood": "date night vibes, I want something romantic and intimate",
        "expected_energy": "medium",
        "expected_keywords": ["romantic", "love", "soul", "smooth", "intimate"],
    },
    {
        "id": "TC-007",
        "description": "Edge case — minimal one-word input",
        "mood": "music",
        "expected_energy": None,   # no specific expectation — just checks no crash
        "expected_keywords": [],
    },
    {
        "id": "TC-008",
        "description": "Complex / mixed emotion",
        "mood": "happy but nostalgic, like remembering a great summer from years ago",
        "expected_energy": "medium",
        "expected_keywords": ["nostalgic", "happy", "warm", "feel-good", "indie"],
    },
]

# ── Evaluation helpers ─────────────────────────────────────────────────────────

def evaluate_mood_analysis(
    mood_analysis: str,
    expected_energy,
    expected_keywords: list,
) -> dict:
    """Score a mood analysis string against expectations."""
    text = mood_analysis.lower()
    result = {
        "has_genre":   "genre"  in text,
        "has_energy":  "energy" in text,
        "has_tempo":   "tempo"  in text,
        "has_notes":   "note"   in text or "vibe" in text or "additional" in text,
        "keyword_hits": 0,
        "keyword_total": len(expected_keywords),
        "energy_match": None,
    }
    for kw in expected_keywords:
        if kw in text:
            result["keyword_hits"] += 1
    if expected_energy:
        result["energy_match"] = expected_energy in text
    return result


def confidence_score(eval_result: dict) -> float:
    """Return a 0.0–1.0 confidence score."""
    numerator, denominator = 0.0, 0

    for key in ("has_genre", "has_energy", "has_tempo", "has_notes"):
        numerator += 1.0 if eval_result[key] else 0.0
        denominator += 1

    if eval_result["keyword_total"] > 0:
        numerator += eval_result["keyword_hits"] / eval_result["keyword_total"]
        denominator += 1

    if eval_result["energy_match"] is not None:
        numerator += 1.0 if eval_result["energy_match"] else 0.0
        denominator += 1

    return round(numerator / denominator, 3) if denominator else 0.0


def passed(eval_result: dict, confidence: float, tracks_found: int) -> bool:
    """A test passes when structured output is present, confidence ≥ 0.40, and tracks exist."""
    return (
        eval_result["has_genre"]
        and eval_result["has_energy"]
        and confidence >= 0.40
        and tracks_found > 0
    )

# ── Main runner ───────────────────────────────────────────────────────────────

def run_evaluation() -> bool:
    print("=" * 62)
    print("  VibeTunes — Reliability Evaluation Test Harness")
    print("=" * 62)
    print()

    try:
        from utils.claude_helper import parse_mood
        from utils.spotify_helper import search_tracks
    except Exception as exc:
        print(f"FATAL: Could not import helpers — {exc}")
        print("Make sure your .env file has ANTHROPIC_API_KEY and SPOTIFY_* set.")
        sys.exit(1)

    results = []

    for tc in TEST_CASES:
        print(f"  [{tc['id']}] {tc['description']}")
        t0 = time.time()
        error_msg = None

        try:
            mood_analysis = parse_mood(tc["mood"])
            eval_result = evaluate_mood_analysis(
                mood_analysis, tc["expected_energy"], tc["expected_keywords"]
            )
            conf = confidence_score(eval_result)
            tracks = search_tracks(tc["mood"], limit=3)
            n_tracks = len(tracks)
            ok = passed(eval_result, conf, n_tracks)
        except Exception as exc:
            mood_analysis = ""
            eval_result = {
                "has_genre": False, "has_energy": False,
                "has_tempo": False, "has_notes": False,
                "keyword_hits": 0, "keyword_total": len(tc["expected_keywords"]),
                "energy_match": None,
            }
            conf = 0.0
            n_tracks = 0
            ok = False
            error_msg = str(exc)

        duration_ms = int((time.time() - t0) * 1000)
        status = "PASS ✓" if ok else "FAIL ✗"
        print(f"         Status    : {status}")
        print(f"         Confidence: {conf:.2f}  |  Tracks found: {n_tracks}  |  Time: {duration_ms}ms")

        kw_total = eval_result["keyword_total"]
        if kw_total:
            print(f"         Keywords  : {eval_result['keyword_hits']}/{kw_total} matched")
        if eval_result["energy_match"] is not None:
            em_sym = "✓" if eval_result["energy_match"] else "✗"
            print(f"         Energy    : expected='{tc['expected_energy']}' match={em_sym}")
        if error_msg:
            print(f"         Error     : {error_msg}")
        print()

        results.append({
            "id": tc["id"],
            "description": tc["description"],
            "passed": ok,
            "confidence": conf,
            "tracks_found": n_tracks,
            "eval": eval_result,
            "duration_ms": duration_ms,
            "error": error_msg,
        })

    # ── Summary ───────────────────────────────────────────────────────────
    total = len(results)
    n_passed = sum(1 for r in results if r["passed"])
    avg_conf = round(sum(r["confidence"] for r in results) / total, 3)
    avg_ms = round(sum(r["duration_ms"] for r in results) / total)

    print("=" * 62)
    print(f"  RESULTS  : {n_passed}/{total} tests passed")
    print(f"  Avg confidence : {avg_conf:.2f}")
    print(f"  Avg response   : {avg_ms}ms")

    failed = [r for r in results if not r["passed"]]
    if failed:
        print()
        print("  Failed tests:")
        for r in failed:
            print(f"    - {r['id']} ({r['description']}): confidence={r['confidence']:.2f}, tracks={r['tracks_found']}")
    else:
        print()
        print("  All tests passed!")
    print("=" * 62)

    # ── Persist results ───────────────────────────────────────────────────
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation_results.json")
    with open(out_path, "w") as fh:
        json.dump(
            {
                "summary": {
                    "passed": n_passed,
                    "total": total,
                    "avg_confidence": avg_conf,
                    "avg_duration_ms": avg_ms,
                },
                "results": results,
            },
            fh,
            indent=2,
        )
    print(f"\n  Detailed results saved to: {out_path}")

    return n_passed == total


if __name__ == "__main__":
    all_passed = run_evaluation()
    sys.exit(0 if all_passed else 1)
