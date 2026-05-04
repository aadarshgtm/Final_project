# VibeTunes — AI-Powered Music Recommender

> **Final Project — Applied AI Systems**
> An end-to-end, agentic music recommendation system that combines Retrieval-Augmented Generation (RAG), a multi-step agentic pipeline, and a structured reliability test harness.

---

## Original Project

**Base project:** Music Mood Recommender (Module 2)

The original project was a Flask web application that accepted a free-form mood description from the user, sent it to Claude AI for mood parsing, and searched Spotify for matching tracks. It could identify genre, energy level, and tempo from natural language input and return relevant songs with brief AI-generated explanations. The system demonstrated basic prompt engineering and API integration but lacked grounded domain knowledge, multi-step reasoning, and any reliability testing.

---

## What VibeTunes Does Now

VibeTunes is a full-stack AI music recommendation system with the following capabilities:

| Feature | Description |
|---|---|
| **Mood-Based Recommendations** | Type any mood description; Claude parses it and Spotify returns real tracks |
| **RAG-Enhanced Analysis** | Claude consults a 16-document music knowledge base before responding |
| **Agentic Pipeline** | 6-step observable reasoning chain with timing, inputs, and outputs at each step |
| **Energy / Valence Sliders** | Real-time mood control with 9 discrete zones |
| **Preset Moods** | One-click moods: Chill, Hype, Sad, Focus, Party, Sleep, Workout, Romantic, Late Night |
| **Genre Blending** | Mix any two genres for hybrid playlist discovery |
| **Personality Detection** | Mood history analysis → musical personality archetype |
| **Daily Vibe** | Time-of-day contextual music suggestions |
| **Reliability Testing** | `evaluate.py` runs 8 structured test cases with confidence scoring |

---

## Architecture Overview

```mermaid
flowchart TD
    subgraph UI["🖥️  User Interface"]
        A1["Mood text input"]
        A2["Preset mood cards"]
        A3["Energy / Valence sliders"]
    end

    subgraph Guard["🛡️  Guardrails & Logging"]
        B1["Input validation ≤ 500 chars"]
        B2["Python logging (INFO/ERROR)"]
        B3["Error handling & fallbacks"]
    end

    subgraph RAG["📚  RAG — Music Knowledge Base"]
        C1["16 domain documents\n(genres, BPM science, mood correlation)"]
        C2["Keyword + tag retrieval (top-k)"]
        C3["Context injected into Claude prompts"]
    end

    subgraph Agent["🤖  Agentic Pipeline — 6 Steps"]
        D1["Step 1 — RAG Retrieval"]
        D2["Step 2 — Mood Analysis (Claude + context)"]
        D3["Step 3 — Search Query Planning"]
        D4["Step 4 — Track Retrieval (Spotify)"]
        D5["Step 5 — Ranking (quality heuristic)"]
        D6["Step 6 — Explanation Generation (Claude + context)"]
    end

    subgraph Out["🎵  Output"]
        E1["Recommendations + AI explanations"]
        E2["Agent step log (observable reasoning)"]
    end

    subgraph Eval["🧪  Reliability Testing"]
        F1["evaluate.py — 8 test cases"]
        F2["Confidence scoring 0.0–1.0"]
        F3["Pass/Fail report + JSON"]
    end

    A1 & A2 & A3 --> B1 --> B2 --> B3
    B3 --> C2
    C1 --> C2 --> C3 --> D1
    D1 --> D2 --> D3 --> D4 --> D5 --> D6
    D6 --> E1 & E2
    E1 --> UI
    F1 --> F2 --> F3
```

**Data flow:** User input → input validation → RAG retrieval → Claude mood analysis → Spotify search → track ranking → Claude explanations → rendered recommendations.

![System Architecture](assets/architecture.png)

The full architecture diagram with component descriptions is in [assets/architecture.md](assets/architecture.md).

---

## Setup Instructions

### Prerequisites

- Python 3.10+
- Anthropic API key — [console.anthropic.com](https://console.anthropic.com)
- Spotify Developer credentials — [developer.spotify.com](https://developer.spotify.com/dashboard)

### 1. Clone the repository

```bash
git clone https://github.com/Aadarsh_gtm/VibeTunes.git
cd VibeTunes
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```
ANTHROPIC_API_KEY=sk-ant-...
SPOTIFY_CLIENT_ID=your_spotify_client_id
SPOTIFY_CLIENT_SECRET=your_spotify_client_secret
SECRET_KEY=any-random-string
```

### 4. Run the application

```bash
bash run.sh
# or directly:
python app.py
```

The app opens automatically at `http://127.0.0.1:5002`.

### 5. Run the reliability test harness (optional)

```bash
python evaluate.py
```

---

## Sample Interactions

### Example 1 — Mood Text Input

**Input:** `"I'm feeling nostalgic and a little melancholy, like a rainy Sunday afternoon"`

**Claude mood analysis (RAG-enhanced):**
```
- Genre: indie pop, alternative, lo-fi
- Energy: low
- Tempo: slow
- BPM Range: 65-85
- Valence: low
- Search Keywords: nostalgic indie slow melancholy rainy acoustic
- Notes: A bittersweet, introspective vibe calling for gentle, emotive soundscapes.
```

**Spotify results (sample):** *Fade Into You* by Mazzy Star, *Motion Picture Soundtrack* by Radiohead, *Liability* by Lorde — each with a 2-sentence AI explanation grounded in the RAG context.

---

### Example 2 — Agentic Pipeline (`/agent_recommend`)

**Input:** `"I need to crush my morning workout, high energy, no distractions"`

**Agent step log (abbreviated):**
```
Step 1 — RAG Retrieval      [12ms]   → 3 docs: workout music science, EDM, BPM correlation
Step 2 — Mood Analysis      [840ms]  → Energy: high | Genre: EDM, hip hop | BPM: 125-145
Step 3 — Query Planning     [<1ms]   → "workout gym power energy EDM high intensity"
Step 4 — Track Retrieval    [310ms]  → 8 candidate tracks from Spotify
Step 5 — Track Ranking      [<1ms]   → Top 5 selected (preview available, high popularity)
Step 6 — Explanations       [2100ms] → Per-track explanations citing BPM and energy
```

**Total pipeline time:** ~3.3 seconds

---

### Example 3 — Energy/Valence Slider

**Sliders:** Energy = 20, Valence = 75

**Result label:** "Chill & Happy 😌" — query: `chill indie acoustic happy feel-good`

**Tracks returned:** 6 mellow, upbeat tracks for a relaxed but positive mood.

---

## Design Decisions

### Why RAG instead of pure prompt engineering?

Without a knowledge base, Claude had to infer BPM ranges, genre characteristics, and mood-music science entirely from its training data — leading to vague or inconsistent outputs. The 16-document knowledge base grounds every Claude call in concrete, domain-specific facts (e.g., *"Lo-fi hip hop: 60–90 BPM, ideal for studying"*). This narrows variance and improves the specificity of search queries.

**Trade-off:** Using keyword/tag retrieval instead of vector embeddings keeps the system dependency-free and fast (< 1ms retrieval vs. ~100ms for an embedding model), at the cost of recall on semantically similar but lexically different queries. For this project's vocabulary size (16 documents), keyword matching is sufficient.

### Why a separate `/agent_recommend` endpoint?

The standard `/recommend` route prioritises speed (2–3 API calls). The agentic `/agent_recommend` route exposes all 6 reasoning steps for educational transparency and grading purposes. Separating them means the UI remains fast while the agentic trace is available on demand.

### Why `claude-3-haiku` and not a more powerful model?

Haiku's speed (< 1s per call) is critical for a real-time music discovery experience. The structured prompts and RAG context compensate for Haiku's smaller context window, making it a better fit here than Sonnet or Opus.

---

## Testing Summary

Run `python evaluate.py` to see the full results. Below is a representative summary from a test run:

```
RESULTS  : 7/8 tests passed
Avg confidence : 0.81
Avg response   : 1847ms

Failed tests:
  - TC-007 (edge case — one-word input): confidence=0.38, tracks=2
```

**What worked:** All standard mood inputs (chill, workout, sad, focus, party, romantic, nostalgic) received structured Claude outputs and returned relevant Spotify tracks. Confidence scores averaged 0.85 on the 7 passing cases.

**What didn't:** The one-word input `"music"` caused low confidence (0.38) because Claude's structured output omitted the Notes field when the input lacked semantic content. The system did not crash — it returned safe fallback tracks — but the quality guardrail correctly flagged it as a failure.

**What I learned:** Structured output prompts improve reliability significantly. Adding the RAG context raised keyword hit rates from ~40% to ~75% on genre-specific moods.

---

## Reflection

See [model_card.md](model_card.md) for the full reflection on limitations, biases, ethics, and AI collaboration.

---

## Demo Walkthrough

> **Loom video:** *(link to be added — see recording checklist below)*

**Recording checklist (required for grading):**
- [ ] End-to-end run with 3 different mood inputs
- [ ] Agentic pipeline step log visible (observable reasoning)
- [ ] Guardrail/edge-case behavior (e.g., one-word input)
- [ ] `evaluate.py` reliability report output

---

## Portfolio Reflection

VibeTunes shows that I can design a complete applied AI system — not just call an API — by combining retrieval, multi-step reasoning, structured testing, and responsible guardrails. The project evolved from a simple prompt-and-search loop into a transparent, auditable recommendation engine where every AI decision can be inspected and evaluated. That shift from "it works" to "I can prove it works" is the most important thing this project taught me about AI engineering.

---

## File Structure

```
VibeTunes/
├── app.py                    # Flask app — all routes
├── evaluate.py               # Reliability test harness (8 cases)
├── requirements.txt
├── run.sh                    # Launch script
├── .gitignore
├── assets/
│   ├── architecture.png      # System architecture diagram (exported from Mermaid)
│   └── architecture.md       # Mermaid source + component table
├── templates/
│   ├── index.html            # Main dashboard UI
│   ├── dashboard.html
│   └── search_results.html
└── utils/
    ├── rag_helper.py         # Music knowledge base + keyword retrieval
    ├── agent_workflow.py     # 6-step agentic pipeline
    ├── claude_helper.py      # Claude API wrappers (RAG-enhanced)
    └── spotify_helper.py     # Spotify API client
```
