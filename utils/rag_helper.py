"""
RAG (Retrieval-Augmented Generation) helper for VibeTunes.

Maintains a local music knowledge base that Claude retrieves before
generating recommendations. This grounds responses in domain knowledge
(BPM ranges, genre characteristics, mood-music science) rather than
relying solely on the raw mood text.

Retrieval is keyword + tag matching — no vector embeddings required,
keeping the system dependency-free and fast.
"""

import re

KNOWLEDGE_BASE = [
    {
        "id": "genre_lofi",
        "topic": "lo-fi hip hop",
        "content": (
            "Lo-fi hip hop is characterized by mellow beats, vinyl crackle, "
            "jazz-influenced chords, and tempos of 60–90 BPM. Ideal for studying, "
            "relaxing, or late-night introspection. Artists include Nujabes, J Dilla, "
            "and channels like Chillhop Music."
        ),
        "tags": ["chill", "focus", "study", "relax", "calm", "late night", "lofi", "lo-fi"],
    },
    {
        "id": "genre_edm",
        "topic": "EDM and electronic dance music",
        "content": (
            "EDM spans sub-genres like house (120–130 BPM), techno (130–150 BPM), "
            "dubstep (140 BPM half-time), and trance (128–145 BPM). Heavy bass drops, "
            "synthesized melodies, and high energy define the genre. Perfect for workouts, "
            "parties, and high-energy moments."
        ),
        "tags": ["hype", "party", "workout", "energy", "dance", "electronic", "edm", "rave"],
    },
    {
        "id": "genre_indie",
        "topic": "indie rock and indie pop",
        "content": (
            "Indie music emphasizes artistic independence, raw emotion, and eclectic "
            "instrumentation. Tempos vary (80–160 BPM). Known for introspective lyrics, "
            "jangly guitars, and unconventional structures. Artists: Arctic Monkeys, "
            "Vampire Weekend, Tame Impala, Glass Animals."
        ),
        "tags": ["indie", "alternative", "introspective", "creative", "artistic", "underground"],
    },
    {
        "id": "genre_rnb",
        "topic": "R&B, soul, and neo-soul",
        "content": (
            "R&B blends rhythm, blues, soul, and contemporary pop. Slow jams sit at "
            "60–90 BPM; uptempo tracks reach 100–120 BPM. Characterized by vocal runs, "
            "smooth grooves, and themes of love and emotion. Artists: Frank Ocean, SZA, "
            "The Weeknd, H.E.R., Ella Mai."
        ),
        "tags": ["romantic", "soul", "emotional", "love", "smooth", "late night", "rnb", "r&b"],
    },
    {
        "id": "genre_ambient",
        "topic": "ambient and atmospheric music",
        "content": (
            "Ambient music creates atmosphere without traditional song structure. Very "
            "slow tempos (40–80 BPM) or no discernible tempo. Used for sleep, meditation, "
            "and deep focus. Key artists: Brian Eno, Tycho, Moby, Jon Hopkins, Ólafur Arnalds."
        ),
        "tags": ["sleep", "calm", "meditate", "focus", "relax", "peaceful", "ambient", "atmospheric"],
    },
    {
        "id": "genre_hiphop",
        "topic": "hip hop and rap",
        "content": (
            "Hip hop ranges from boom-bap (85–95 BPM) to trap (130–160 BPM half-time feel). "
            "Characterized by rhythmic lyrics, samples, and beats. Sub-genres include "
            "conscious rap, trap, mumble rap, and drill. Artists: Kendrick Lamar, Drake, "
            "J. Cole, Travis Scott, Future."
        ),
        "tags": ["hype", "energy", "lyrics", "beats", "urban", "swagger", "hip hop", "rap", "trap"],
    },
    {
        "id": "genre_jazz",
        "topic": "jazz and neo-soul",
        "content": (
            "Jazz features improvisation, complex harmonies, and swing rhythms. Tempos "
            "range 80–220 BPM. Neo-soul blends jazz with R&B. Creates sophisticated, "
            "introspective, or uplifting moods. Artists: Miles Davis, Coltrane, Erykah Badu, "
            "Robert Glasper, Thundercat."
        ),
        "tags": ["sophisticated", "chill", "introspective", "late night", "intellectual", "jazz"],
    },
    {
        "id": "genre_pop",
        "topic": "pop music",
        "content": (
            "Pop is accessible, hook-driven music typically 100–130 BPM. Focuses on catchy "
            "melodies, polished production, and universal themes. Can span happy, sad, "
            "romantic, or empowering tones. Artists: Taylor Swift, Harry Styles, Billie "
            "Eilish, Dua Lipa, Olivia Rodrigo."
        ),
        "tags": ["happy", "upbeat", "catchy", "party", "mainstream", "feel-good", "pop"],
    },
    {
        "id": "genre_classical",
        "topic": "classical and cinematic music",
        "content": (
            "Classical music spans baroque to contemporary orchestral. Instrumental music "
            "with no lyrics enhances focus and reduces cognitive load. Cinematic scores add "
            "emotional depth. Tempos vary widely. Useful for focus, study, relaxation, and "
            "emotional processing."
        ),
        "tags": ["focus", "study", "calm", "sophisticated", "emotional", "peaceful", "classical"],
    },
    {
        "id": "genre_metal",
        "topic": "metal and hard rock",
        "content": (
            "Metal features heavy distorted guitars, fast tempos (120–200+ BPM), and "
            "aggressive drumming. Sub-genres: thrash, death, black, nu-metal. Known for "
            "intense energy and emotional catharsis. Artists: Metallica, Slipknot, "
            "Linkin Park, System of a Down."
        ),
        "tags": ["anger", "intense", "energy", "workout", "release", "powerful", "metal", "rock"],
    },
    {
        "id": "genre_afrobeats",
        "topic": "Afrobeats and Afropop",
        "content": (
            "Afrobeats blends West African rhythms with hip hop, R&B, and electronic music. "
            "Typically 90–110 BPM with infectious polyrhythmic grooves. Known for uplifting "
            "energy, danceable rhythms, and vibrant production. Artists: Wizkid, Burna Boy, "
            "Davido, Tems, Fireboy DML."
        ),
        "tags": ["dance", "upbeat", "happy", "party", "groovy", "vibrant", "afrobeats", "african"],
    },
    {
        "id": "mood_bpm_map",
        "topic": "BPM and mood correlation",
        "content": (
            "BPM directly affects perceived energy: Under 60 BPM feels very slow or sleepy. "
            "60–80 BPM is relaxed or melancholic. 80–100 BPM is moderate or conversational. "
            "100–120 BPM is energized or happy. 120–140 BPM is danceable or exciting. "
            "140+ BPM is intense or high-energy."
        ),
        "tags": ["energy", "tempo", "bpm", "mood", "speed"],
    },
    {
        "id": "valence_info",
        "topic": "musical valence and emotional tone",
        "content": (
            "Valence describes how positive or negative a song sounds. High valence "
            "(happy, euphoric) songs use major keys, bright timbres, and upbeat melodies. "
            "Low valence (sad, melancholic) songs use minor keys, slower tempos, darker "
            "sounds. Mid-valence creates bittersweet or neutral emotional tones."
        ),
        "tags": ["emotion", "happy", "sad", "tone", "mood", "feeling", "valence", "positive", "negative"],
    },
    {
        "id": "focus_music_science",
        "topic": "music for focus and productivity",
        "content": (
            "Research shows 45–75 dB background music improves creativity. Instrumental "
            "music (no lyrics) is best for tasks requiring language processing. Lo-fi, "
            "classical, and ambient genres reduce cognitive load. Binaural beats at 40 Hz "
            "(gamma waves) may enhance concentration."
        ),
        "tags": ["focus", "study", "productivity", "work", "concentration", "instrumental"],
    },
    {
        "id": "workout_music_science",
        "topic": "music for exercise and motivation",
        "content": (
            "Music at 120–140 BPM synchronizes with optimal workout heart rates. Fast, "
            "motivational music with strong beats boosts endurance by up to 15%. Best "
            "genres: EDM, hip hop, rock. High-energy tracks for the main set; "
            "60–80 BPM ambient for cool-down."
        ),
        "tags": ["workout", "gym", "exercise", "motivation", "energy", "fitness", "run", "running"],
    },
    {
        "id": "sleep_music_info",
        "topic": "music for sleep and relaxation",
        "content": (
            "Sleep-inducing music is typically 60 BPM or below — matching resting heart rate. "
            "Avoid lyrics, sudden tempo changes, or high-frequency sounds. Best genres: "
            "ambient, classical, nature sounds. Consistent low volume and gentle progressions "
            "are key for inducing sleep."
        ),
        "tags": ["sleep", "relax", "calm", "rest", "bedtime", "peaceful", "night", "insomnia"],
    },
]


def retrieve_context(query: str, top_k: int = 3) -> list:
    """
    Keyword + tag-based retrieval from the knowledge base.
    Returns the top_k most relevant documents for the query.
    """
    query_lower = query.lower()
    query_words = set(re.findall(r"\w+", query_lower))

    scored = []
    for doc in KNOWLEDGE_BASE:
        score = 0
        # Tag match (weighted 2×)
        for tag in doc["tags"]:
            tag_words = set(re.findall(r"\w+", tag))
            if tag in query_lower or query_words & tag_words:
                score += 2
        # Content keyword overlap
        content_words = set(re.findall(r"\w+", doc["content"].lower()))
        score += len(query_words & content_words)
        # Topic match (weighted 3×)
        topic_words = set(re.findall(r"\w+", doc["topic"].lower()))
        if query_words & topic_words:
            score += 3
        scored.append((score, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [doc for score, doc in scored[:top_k] if score > 0]


def format_context(docs: list) -> str:
    """Format retrieved documents into a context block for Claude prompts."""
    if not docs:
        return ""
    lines = ["=== Music Knowledge Context (RAG) ==="]
    for doc in docs:
        lines.append(f"[{doc['topic'].upper()}]: {doc['content']}")
    lines.append("=== End Context ===")
    return "\n".join(lines)
