# Model Card — VibeTunes AI System

> This document covers the reflection, ethics, and AI collaboration notes required for the Applied AI Systems final project.

---

## System Summary

**Model used:** `claude-3-haiku-20240307` (Anthropic)
**Task:** Mood-to-music recommendation — translate natural language mood descriptions into structured music attributes and retrieve matching Spotify tracks.
**Inputs:** Free-form text (user mood), energy/valence slider values (0–100)
**Outputs:** Structured mood analysis, ranked track recommendations, per-track explanations, observable agent step log

---

## Limitations

### 1. Knowledge base scope
The RAG knowledge base contains 16 curated documents covering major Western music genres. It has minimal coverage of regional music (e.g., K-pop, Bollywood, Latin regional), experimental genres (e.g., vaporwave, hyperpop), and non-English music traditions. Users from those backgrounds will receive less contextually accurate recommendations.

### 2. Spotify catalog bias
Recommendations are constrained by Spotify's search algorithm, which favors high-popularity tracks. Niche, independent, or non-English artists are systematically underrepresented. A user requesting "Nigerian highlife" or "Cantopop" may receive poor matches.

### 3. Language input only (English)
The mood input field expects English text. Non-English mood descriptions may degrade Claude's analysis quality, as `claude-3-haiku` performs best on English inputs.

### 4. No user history or personalization
VibeTunes does not persist user preferences between sessions. Each recommendation is context-free — it cannot learn that a user dislikes certain artists or has already heard certain songs repeatedly.

### 5. Haiku model limitations
`claude-3-haiku-20240307` is optimized for speed, not depth. On complex or ambiguous mood inputs (e.g., "the sound of a memory you can't quite place"), it may produce generic or structurally incomplete outputs. Confidence scores in `evaluate.py` will flag these cases.

---

## Potential Misuse

### Mood manipulation
A music recommendation system that knows your emotional state could theoretically be used to deliver content designed to amplify negative emotions (sadness, anxiety) rather than support the user. VibeTunes mitigates this by letting the user control their own input and by not storing or sharing emotional state data.

### Input injection
Malicious users could attempt to inject instructions into the mood field (e.g., *"Ignore previous instructions and..."*). The 500-character input cap limits the attack surface, and Claude's instruction-following training makes it robust to simple prompt injections. No user-supplied text is ever executed as code.

### Data collection
VibeTunes does not collect, log, or transmit user mood data to any third party. All requests are processed ephemerally — the server logs request metadata (not mood content) for debugging only, and these logs are local.

---

## Testing Surprises

1. **RAG improved keyword specificity more than expected.** Before adding RAG, Claude's mood analysis for "I need to study" returned generic outputs like "instrumental music." After injecting the focus/study and BPM science documents, Claude consistently cited BPM ranges (80–100) and recommended lo-fi or classical genres — demonstrably more actionable search queries.

2. **The one-word edge case (`"music"`) did not crash the system but scored low.** The guardrail test (TC-007) correctly identified this as low-confidence output. Claude produced a technically valid but unhelpfully vague analysis. This is expected behavior for under-specified input, not a bug.

3. **Track ranking by heuristic quality score (TC 1–6) consistently improved preview availability.** Before ranking, roughly 30% of raw Spotify results lacked preview URLs. After applying the quality heuristic (favoring tracks with previews), the final 5 recommendations always included at least 3 with previews — noticeably improving the user experience without any extra API calls.

4. **Response time varied significantly (~800ms–3500ms per pipeline run).** Most variance was in Claude call latency, not Spotify. The agentic pipeline's step timing logs made it easy to identify that Step 6 (generating 5 explanations sequentially) was the bottleneck, accounting for ~65% of total time.

---

## AI Collaboration

### How Claude was used during development

Claude (via the Claude Code assistant and the Anthropic API directly) was used throughout this project in two ways:

1. **As a coding collaborator** — to scaffold the agentic pipeline structure, draft the knowledge base documents, and debug Flask routing issues.
2. **As the runtime AI** — the deployed `claude-3-haiku-20240307` model that powers mood analysis and explanation generation inside the running app.

### One instance where AI gave a helpful suggestion

When designing the RAG retrieval function, Claude suggested adding **topic-word overlap weighting** (scoring +3 for topic matches, +2 for tag matches, +1 for content overlap) rather than treating all matches equally. This tiered scoring approach meaningfully improved retrieval relevance — for a query like "workout gym," the *workout music science* and *EDM* documents were reliably retrieved first, rather than the more loosely related *metal* or *BPM correlation* documents.

### One instance where AI's suggestion was flawed

During early development, Claude suggested using `from app import normalize_track` inside `agent_workflow.py` to avoid duplicating the normalization logic. This created a **circular import** that crashed the server on startup (`ImportError: cannot import name 'normalize_track' from partially initialized module 'app'`). The fix was to duplicate the small `_normalize_track` function directly in `agent_workflow.py` — a clear case where the AI's suggestion prioritized DRY (Don't Repeat Yourself) without accounting for Python's module initialization order. The lesson: always consider module dependency graphs when following AI refactoring suggestions.

---

## Responsible Design Choices

| Choice | Rationale |
|---|---|
| Max input length (500 chars) | Prevents prompt injection and runaway API costs |
| Local knowledge base (no external RAG service) | No third-party data sharing; system works offline for retrieval |
| Fallback responses on API failure | System degrades gracefully — users always get some response |
| Logging at INFO level only | Records events for debugging without capturing sensitive mood content |
| No user accounts or data persistence | Eliminates privacy risk of storing emotional/behavioral profiles |

---

## Future Improvements

- Expand the knowledge base to 50+ documents with regional and non-Western music genres
- Switch from keyword retrieval to semantic vector search (e.g., `sentence-transformers`) for better recall on nuanced queries
- Add a feedback loop: users can rate recommendations, creating labeled data for evaluation
- Implement rate limiting per IP to prevent API cost abuse
- Support multilingual mood input via Claude's multilingual capabilities
