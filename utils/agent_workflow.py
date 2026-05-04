"""
Agentic recommendation pipeline for VibeTunes.

Implements multi-step reasoning with fully observable intermediate steps:
  Step 1 — Knowledge Retrieval (RAG)
  Step 2 — Mood Analysis (Claude + RAG context)
  Step 3 — Search Query Planning
  Step 4 — Track Retrieval (Spotify)
  Step 5 — Track Evaluation & Ranking
  Step 6 — Explanation Generation (Claude + RAG context)

Each step records its input, output, duration, and reasoning so the full
decision chain is transparent and auditable.
"""

import logging
import time

from utils.rag_helper import retrieve_context, format_context
from utils.spotify_helper import search_tracks

logger = logging.getLogger(__name__)

FALLBACK_IMAGE = (
    "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4"
    "?auto=format&fit=crop&w=200&q=80"
)


def _normalize_track(track: dict) -> dict:
    """Convert a raw Spotify track dict to a clean, frontend-ready dict."""
    images = track.get("album", {}).get("images", [])
    return {
        "id": track.get("id", ""),
        "title": track.get("name", "Unknown"),
        "artist": (
            track["artists"][0]["name"] if track.get("artists") else "Unknown"
        ),
        "image": images[0]["url"] if images else FALLBACK_IMAGE,
        "preview": track.get("preview_url") or "",
        "spotify_url": track.get("external_urls", {}).get("spotify", ""),
        "popularity": track.get("popularity", 0),
    }


def _track_quality_score(track: dict) -> float:
    """
    Heuristic quality score for ranking candidate tracks.
    Rewards: Spotify preview availability, album art, and popularity.
    """
    score = 0.0
    if track.get("preview_url"):
        score += 2.0
    if track.get("album", {}).get("images"):
        score += 1.0
    score += track.get("popularity", 0) / 50.0  # normalise 0-100 → 0-2
    return score


def run_recommendation_agent(mood_text: str, client, limit: int = 5) -> dict:
    """
    Run the full agentic recommendation pipeline.

    Args:
        mood_text: Free-form mood description from the user.
        client:    Initialized anthropic.Anthropic client.
        limit:     Number of final recommendations to return.

    Returns:
        {
            "mood_analysis": str,
            "recommendations": list[dict],
            "agent_steps": list[dict],   # full step log
            "rag_context_used": list[str],
            "total_duration_ms": int,
        }
    """
    steps = []
    pipeline_start = time.time()

    # ── Step 1: Knowledge Retrieval (RAG) ────────────────────────────────
    logger.info("[Agent] Step 1: Retrieving knowledge context (RAG)")
    t0 = time.time()
    raw_docs = retrieve_context(mood_text, top_k=3)
    context_str = format_context(raw_docs)
    step1_ms = int((time.time() - t0) * 1000)

    steps.append({
        "step": 1,
        "name": "Knowledge Retrieval (RAG)",
        "input": mood_text,
        "output": f"Retrieved {len(raw_docs)} relevant knowledge documents",
        "documents": [{"topic": d["topic"], "tags": d["tags"]} for d in raw_docs],
        "duration_ms": step1_ms,
        "reasoning": (
            "Searched the music knowledge base for genre, BPM, and mood-science "
            "documents relevant to the user's input to ground the AI response."
        ),
    })
    logger.info(
        "[Agent] Step 1 complete — %d docs retrieved (%dms)", len(raw_docs), step1_ms
    )

    # ── Step 2: Mood Analysis (Claude + RAG context) ─────────────────────
    logger.info("[Agent] Step 2: Analyzing mood with Claude")
    t0 = time.time()

    mood_prompt = f"""{context_str}

Using the music knowledge above, analyze this mood description and extract music search characteristics.

User mood: "{mood_text}"

Respond ONLY in this exact format (no extra text):
- Genre: [2-3 genre suggestions]
- Energy: [low / medium / high]
- Tempo: [slow / medium / fast]
- BPM Range: [estimated range, e.g. 80-100]
- Valence: [low / medium / high]
- Search Keywords: [5-6 Spotify-ready keywords]
- Notes: [one sentence capturing the overall vibe]"""

    try:
        response = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=280,
            messages=[{"role": "user", "content": mood_prompt}],
        )
        mood_analysis = response.content[0].text.strip()
    except Exception as exc:
        logger.error("[Agent] Step 2 Claude call failed: %s", exc)
        mood_analysis = (
            f"- Genre: pop\n- Energy: medium\n- Tempo: medium\n"
            f"- BPM Range: 100-120\n- Valence: medium\n"
            f"- Search Keywords: {mood_text}\n- Notes: Default fallback analysis."
        )

    step2_ms = int((time.time() - t0) * 1000)
    steps.append({
        "step": 2,
        "name": "Mood Analysis",
        "input": mood_text,
        "output": mood_analysis,
        "duration_ms": step2_ms,
        "reasoning": (
            "Claude analyzed the mood text enriched with RAG context to extract "
            "structured musical attributes (genre, energy, tempo, valence)."
        ),
    })
    logger.info("[Agent] Step 2 complete (%dms)", step2_ms)

    # ── Step 3: Search Query Planning ────────────────────────────────────
    logger.info("[Agent] Step 3: Planning Spotify search query")
    t0 = time.time()

    search_query = mood_text  # safe fallback
    for line in mood_analysis.splitlines():
        if "search keywords" in line.lower():
            parts = line.split(":", 1)
            if len(parts) > 1:
                search_query = parts[1].strip().strip("[]")
            break

    step3_ms = int((time.time() - t0) * 1000)
    steps.append({
        "step": 3,
        "name": "Search Query Planning",
        "input": mood_analysis,
        "output": f"Planned query: '{search_query}'",
        "duration_ms": step3_ms,
        "reasoning": (
            "Extracted the 'Search Keywords' line from mood analysis to build "
            "an optimised Spotify query string."
        ),
    })
    logger.info("[Agent] Step 3 complete — query='%s' (%dms)", search_query, step3_ms)

    # ── Step 4: Track Retrieval (Spotify) ───────────────────────────────
    logger.info("[Agent] Step 4: Fetching tracks from Spotify")
    t0 = time.time()
    candidate_tracks = search_tracks(search_query, limit=limit + 3)
    step4_ms = int((time.time() - t0) * 1000)

    steps.append({
        "step": 4,
        "name": "Track Retrieval",
        "input": search_query,
        "output": f"Retrieved {len(candidate_tracks)} candidate tracks from Spotify",
        "duration_ms": step4_ms,
        "reasoning": "Queried Spotify with the planned search string to fetch raw candidate tracks.",
    })
    logger.info(
        "[Agent] Step 4 complete — %d tracks found (%dms)",
        len(candidate_tracks),
        step4_ms,
    )

    # ── Step 5: Track Evaluation & Ranking ──────────────────────────────
    logger.info("[Agent] Step 5: Evaluating and ranking tracks")
    t0 = time.time()

    ranked = sorted(candidate_tracks, key=_track_quality_score, reverse=True)[:limit]
    normalized = [_normalize_track(t) for t in ranked]

    step5_ms = int((time.time() - t0) * 1000)
    steps.append({
        "step": 5,
        "name": "Track Evaluation & Ranking",
        "input": f"{len(candidate_tracks)} candidate tracks",
        "output": f"Selected top {len(normalized)} tracks",
        "criteria": [
            "preview_url available (+2)",
            "album art present (+1)",
            "popularity score (+0 to +2)",
        ],
        "duration_ms": step5_ms,
        "reasoning": (
            "Ranked tracks by a quality heuristic that rewards preview availability, "
            "album art, and Spotify popularity, then selected the top candidates."
        ),
    })
    logger.info("[Agent] Step 5 complete — %d tracks selected (%dms)", len(normalized), step5_ms)

    # ── Step 6: Explanation Generation (Claude + RAG context) ────────────
    logger.info("[Agent] Step 6: Generating per-track explanations")
    t0 = time.time()
    recommendations = []

    for track in normalized:
        exp_prompt = f"""{context_str}

Explain in 2-3 friendly sentences why "{track['title']}" by {track['artist']} fits this mood:
"{mood_text}"

Focus on specific musical qualities (tempo, energy, emotional feel) that match. Be concise and conversational."""

        try:
            exp_resp = client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=150,
                messages=[{"role": "user", "content": exp_prompt}],
            )
            explanation = exp_resp.content[0].text.strip()
        except Exception as exc:
            logger.warning(
                "[Agent] Explanation failed for '%s': %s", track["title"], exc
            )
            explanation = (
                f"'{track['title']}' captures the energy and feel of your mood perfectly."
            )

        track["explanation"] = explanation
        recommendations.append(track)

    step6_ms = int((time.time() - t0) * 1000)
    steps.append({
        "step": 6,
        "name": "Explanation Generation",
        "input": f"{len(normalized)} selected tracks",
        "output": f"Generated contextual explanations for {len(recommendations)} tracks",
        "duration_ms": step6_ms,
        "reasoning": (
            "For each track, Claude generated a personalized explanation grounded "
            "in the RAG context, linking song attributes to the user's mood."
        ),
    })
    logger.info("[Agent] Step 6 complete (%dms)", step6_ms)

    total_ms = int((time.time() - pipeline_start) * 1000)
    logger.info("[Agent] Pipeline complete in %dms", total_ms)

    return {
        "mood_analysis": mood_analysis,
        "recommendations": recommendations,
        "agent_steps": steps,
        "rag_context_used": [d["topic"] for d in raw_docs],
        "total_duration_ms": total_ms,
    }
