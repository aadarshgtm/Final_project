# VibeTunes — System Architecture Diagram

Copy the Mermaid source below into the [Mermaid Live Editor](https://mermaid.live)
to export as a PNG and embed in the README.

```mermaid
flowchart TD
    subgraph UI["🖥️  User Interface (VibeTunes)"]
        A1["Mood text input"]
        A2["Preset mood cards"]
        A3["Energy / Valence sliders"]
        A4["Genre blend selector"]
    end

    subgraph Guard["🛡️  Guardrails & Logging"]
        B1["Input validation\n≤ 500 chars, non-empty"]
        B2["Python logging\n(INFO / ERROR)"]
        B3["Error handling\n& safe fallbacks"]
    end

    subgraph RAG["📚  RAG — Music Knowledge Base"]
        C1["16 domain documents\n(genres, BPM science,\nmood correlation)"]
        C2["Keyword + tag retrieval\ntop-k matching"]
        C3["Context string\ninjected into prompts"]
    end

    subgraph Agent["🤖  Agentic Pipeline (6 Steps)"]
        D1["Step 1 — RAG Retrieval"]
        D2["Step 2 — Mood Analysis\nClaude + context"]
        D3["Step 3 — Query Planning\nextract search keywords"]
        D4["Step 4 — Track Retrieval\nSpotify Web API"]
        D5["Step 5 — Ranking\nheuristic quality score"]
        D6["Step 6 — Explanations\nClaude + context"]
    end

    subgraph Out["🎵  Output"]
        E1["Recommendations\n+ AI explanations"]
        E2["Agent step log\n(observable reasoning)"]
        E3["RAG topics used"]
    end

    subgraph Eval["🧪  Reliability Testing"]
        F1["evaluate.py\n8 test cases"]
        F2["Confidence scoring\n0.0 – 1.0"]
        F3["Pass / Fail report\n+ evaluation_results.json"]
    end

    A1 & A2 & A3 & A4 --> B1
    B1 --> B2 --> B3
    B3 --> C2
    C1 --> C2 --> C3
    C3 --> D1 --> D2 --> D3 --> D4 --> D5 --> D6
    D6 --> E1 & E2 & E3
    E1 --> UI

    F1 --> F2 --> F3
    E1 -.->|"sample outputs"| F1
```

## Component Descriptions

| Component | Role |
|---|---|
| **User Interface** | Flask/HTML dashboard where users express mood via text, sliders, or presets |
| **Guardrails** | Input length validation, logging at every request, graceful error fallbacks |
| **RAG Knowledge Base** | 16 curated music documents; retrieved by keyword/tag match before each Claude call |
| **Agentic Pipeline** | 6-step chain (RAG → mood analysis → query planning → Spotify fetch → ranking → explanations) with full step logging |
| **Spotify API** | External track search via `spotipy`; returns real tracks with metadata |
| **Claude AI** | `claude-3-haiku-20240307`; used in Step 2 (mood analysis) and Step 6 (per-track explanations) |
| **Reliability Testing** | `evaluate.py` runs 8 predefined scenarios and computes pass/fail + confidence scores |
