"""
Claude AI helper for VibeTunes.

Provides two public functions used by the standard (non-agentic) route:
  - parse_mood()             — analyze mood text → structured music attributes
  - explain_recommendation() — explain why a song fits a mood

Both functions now retrieve RAG context from the music knowledge base
before calling Claude, so responses are grounded in domain knowledge.
"""

import logging
import os

import anthropic
from dotenv import load_dotenv

from utils.rag_helper import retrieve_context, format_context

load_dotenv()

logger = logging.getLogger(__name__)

API_KEY = os.getenv("ANTHROPIC_API_KEY")

try:
    client = anthropic.Anthropic(api_key=API_KEY)
    logger.info("Anthropic client initialized")
except Exception as exc:
    logger.warning("Anthropic client failed to initialize: %s", exc)
    client = None

MAX_MOOD_LENGTH = 500  # guardrail: reject unreasonably long inputs


def parse_mood(user_input: str) -> str:
    """
    Analyze a user mood description and return structured music attributes.

    Uses RAG to retrieve relevant genre/science context before calling
    Claude, grounding the analysis in domain knowledge.

    Returns a structured string with Genre, Energy, Tempo, and Notes.
    """
    # Guardrail: trim and validate length
    user_input = user_input.strip()[:MAX_MOOD_LENGTH]

    # RAG retrieval
    docs = retrieve_context(user_input, top_k=3)
    context_str = format_context(docs)
    if docs:
        logger.debug("parse_mood: retrieved %d RAG docs: %s", len(docs), [d["topic"] for d in docs])

    prompt = f"""{context_str}

Analyze this mood description and suggest music characteristics that match it.

User input: "{user_input}"

Provide a concise response in this format:
- Genre: [suggestions]
- Energy: [low / medium / high]
- Tempo: [slow / medium / fast]
- Additional notes: [brief explanation]"""

    if client is None:
        logger.error("parse_mood: Anthropic client unavailable")
        return "Unable to analyze mood — Anthropic API key not configured."

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        result = response.content[0].text.strip()
        logger.info("parse_mood: success for input='%s...'", user_input[:40])
        return result
    except Exception as exc:
        logger.error("parse_mood error: %s", exc)
        return "Unable to analyze mood. Defaulting to upbeat pop music."


def explain_recommendation(song_name: str, artist: str, mood_analysis: str) -> str:
    """
    Explain why a specific song fits the user's mood analysis.

    Uses RAG context to make the explanation more musically informed.

    Returns a short, friendly 2–3 sentence explanation.
    """
    # Retrieve context based on the mood analysis text
    docs = retrieve_context(mood_analysis, top_k=2)
    context_str = format_context(docs)

    prompt = f"""{context_str}

Explain in simple, friendly language why "{song_name}" by {artist} would be a good match for this mood:

{mood_analysis}

Keep the explanation to 2-3 sentences. Make it conversational and reference specific musical qualities like energy, tempo, or emotional feel."""

    if client is None:
        return f'"{song_name}" by {artist} matches your mood based on its energy and style.'

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=150,
            messages=[{"role": "user", "content": prompt}],
        )
        result = response.content[0].text.strip()
        logger.debug("explain_recommendation: success for '%s'", song_name)
        return result
    except Exception as exc:
        logger.error("explain_recommendation error: %s", exc)
        return f'"{song_name}" by {artist} matches your mood based on its energy and style.'
