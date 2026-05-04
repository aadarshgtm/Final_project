import logging
import os
import datetime
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
import anthropic

from utils.claude_helper import parse_mood, explain_recommendation
from utils.spotify_helper import search_tracks
from utils.agent_workflow import run_recommendation_agent

load_dotenv()

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key")

# ── Anthropic client (shared for agent workflow) ──────────────────────────────
try:
    _anthropic_client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    logger.info("Anthropic client ready")
except Exception as _e:
    logger.warning("Anthropic client unavailable: %s", _e)
    _anthropic_client = None

# ── Constants ─────────────────────────────────────────────────────────────────
MAX_INPUT_LENGTH = 500

MOOD_MAP = {
    "chill":      {"emoji": "😌", "color": "#7eb5a6", "query": "chill lo-fi relax ambient",        "label": "Chill",      "energy": 25, "valence": 60},
    "hype":       {"emoji": "🔥", "color": "#ff6b35", "query": "trap EDM hype energy banger",      "label": "Hype",       "energy": 92, "valence": 78},
    "sad":        {"emoji": "💔", "color": "#6b8cba", "query": "sad acoustic indie emotional slow", "label": "Sad",        "energy": 22, "valence": 18},
    "focus":      {"emoji": "📚", "color": "#a78bfa", "query": "focus study instrumental",         "label": "Focus",      "energy": 38, "valence": 50},
    "party":      {"emoji": "🎉", "color": "#f59e0b", "query": "party dance hits upbeat",          "label": "Party",      "energy": 88, "valence": 90},
    "sleep":      {"emoji": "🌙", "color": "#60a5fa", "query": "sleep ambient calm gentle",        "label": "Sleep",      "energy": 8,  "valence": 45},
    "workout":    {"emoji": "💪", "color": "#ef4444", "query": "workout gym power energy",         "label": "Workout",    "energy": 95, "valence": 72},
    "romantic":   {"emoji": "💕", "color": "#f472b6", "query": "romantic R&B love soul slow jam",  "label": "Romantic",   "energy": 45, "valence": 75},
    "late_night": {"emoji": "🌃", "color": "#3b82f6", "query": "late night drive synthwave chill", "label": "Late Night", "energy": 40, "valence": 48},
}

PERSONALITY_MAP = {
    "chill":      ("Chill Explorer 🎧",   "You vibe slow and smooth — deep in the lo-fi cosmos",           "Low–Medium"),
    "hype":       ("Energy Seeker ⚡",     "You live for the drop — maximum volume, always",                "Very High"),
    "sad":        ("Deep Feeler 💜",       "Music is your emotional language — every note hits",            "Low"),
    "focus":      ("Focus Master 📚",      "You use music as a tool — disciplined and intentional",         "Medium"),
    "party":      ("Vibe Curator 🎉",      "You set the mood for every room — always the DJ",               "High"),
    "workout":    ("Performance Beast 💪", "Every playlist fuels a goal — relentless energy",               "Maximum"),
    "sleep":      ("Ambient Dreamer 🌙",   "You find peace in soundscapes — always winding down",           "Minimal"),
    "romantic":   ("Soul Connector 💕",    "Music is your love language — you feel every melody",           "Medium"),
    "late_night": ("Night Wanderer 🌃",    "You belong to the after-hours — the city is yours at midnight", "Medium"),
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def normalize_track(track: dict) -> dict:
    images = track.get("album", {}).get("images", [])
    fallback = "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80"
    return {
        "id": track.get("id", ""),
        "title": track.get("name", "Unknown"),
        "artist": track["artists"][0]["name"] if track.get("artists") else "Unknown",
        "image": images[0]["url"] if images else fallback,
        "preview": track.get("preview_url") or "",
        "spotify_url": track.get("external_urls", {}).get("spotify", ""),
    }


def _validate_text_input(text: str, field: str = "input") -> tuple:
    """Return (cleaned_text, error_response) — error_response is None on success."""
    if not text or not text.strip():
        return None, (jsonify({"error": f"{field} is required"}), 400)
    cleaned = text.strip()[:MAX_INPUT_LENGTH]
    return cleaned, None


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    logger.info("GET /")
    categories = [
        {
            "name": "Top 100 Global",
            "description": "Trending global tracks right now.",
            "query": "top hits",
            "images": [
                "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1511376777868-611b54f68947?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?auto=format&fit=crop&w=1200&q=80",
            ],
            "songs": [
                {"title": "Blinding Lights",   "artist": "The Weeknd",         "image": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Stay",              "artist": "The Kid LAROI",       "image": "https://images.unsplash.com/photo-1494389945388-359b2f8b176e?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Anti-Hero",         "artist": "Taylor Swift",        "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "As It Was",         "artist": "Harry Styles",        "image": "https://images.unsplash.com/photo-1532634896-26909d0d7a1f?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Easy On Me",        "artist": "Adele",               "image": "https://images.unsplash.com/photo-1518806118471-f28b20a1d79d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "About Damn Time",   "artist": "Lizzo",               "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Heat Waves",        "artist": "Glass Animals",       "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Levitating",        "artist": "Dua Lipa",            "image": "https://images.unsplash.com/photo-1523206489230-c012a6a7a88d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
            ],
        },
        {
            "name": "Hip-Hop Essentials",
            "description": "Trending hip-hop hits with tight beats and bold energy.",
            "query": "hip hop essentials",
            "images": [
                "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1485561201617-15578b420f28?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1509395176047-4a66953fd231?auto=format&fit=crop&w=1200&q=80",
            ],
            "songs": [
                {"title": "SICKO MODE",            "artist": "Travis Scott",            "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "God’s Plan",       "artist": "Drake",                   "image": "https://images.unsplash.com/photo-1515150144380-bca1bb3c7f30?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "HUMBLE.",               "artist": "Kendrick Lamar",          "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Money Trees",           "artist": "Kendrick Lamar",          "image": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Life Is Good",          "artist": "Future",                  "image": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Bad Guy",               "artist": "Billie Eilish",           "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Lose Yourself",         "artist": "Eminem",                  "image": "https://images.unsplash.com/photo-1486155908402-4366a7f81f57?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Dreams and Nightmares", "artist": "Meek Mill",               "image": "https://images.unsplash.com/photo-1515150144380-bca1bb3c7f30?auto=format&fit=crop&w=200&q=80", "preview": "#"},
            ],
        },
        {
            "name": "Afrobeats Vibes",
            "description": "Uplifting Afrobeats that bring warmth and movement.",
            "query": "afrobeats",
            "images": [
                "https://images.unsplash.com/photo-1498598458707-d4c7eaa4ab9e?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1523475496153-3eb59ef7078f?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1459257831348-f0cdd359235f?auto=format&fit=crop&w=1200&q=80",
            ],
            "songs": [
                {"title": "Essence",    "artist": "Wizkid ft. Tems",   "image": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Away",       "artist": "Oxlade",             "image": "https://images.unsplash.com/photo-1520975910684-0e10ebcfc2cb?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Jerusalema", "artist": "Master KG",          "image": "https://images.unsplash.com/photo-1515150144380-bca1bb3c7f30?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Fall",       "artist": "Davido",             "image": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Peru",       "artist": "Fireboy DML",        "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Finesse",    "artist": "Pheelz",             "image": "https://images.unsplash.com/photo-1509395176047-4a66953fd231?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Drogba",     "artist": "Afro B",             "image": "https://images.unsplash.com/photo-1518806118471-f28b20a1d79d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Ginger",     "artist": "Wizkid ft. Burna Boy","image": "https://images.unsplash.com/photo-1498598458707-d4c7eaa4ab9e?auto=format&fit=crop&w=200&q=80", "preview": "#"},
            ],
        },
        {
            "name": "Chill Study Mix",
            "description": "Ambient, mellow tracks for focus and calm.",
            "query": "study chill",
            "images": [
                "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1511376777868-611b54f68947?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1520975910684-0e10ebcfc2cb?auto=format&fit=crop&w=1200&q=80",
            ],
            "songs": [
                {"title": "Sunset Lover", "artist": "Petit Biscuit",   "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Breezeblocks", "artist": "alt-J",           "image": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Lose It",      "artist": "Oh Wonder",       "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Weightless",   "artist": "Marconi Union",   "image": "https://images.unsplash.com/photo-1509395176047-4a66953fd231?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Night Owl",    "artist": "Galimatias",      "image": "https://images.unsplash.com/photo-1459257831348-f0cdd359235f?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Ocean Eyes",   "artist": "Billie Eilish",   "image": "https://images.unsplash.com/photo-1518806118471-f28b20a1d79d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Horizon",      "artist": "Tycho",           "image": "https://images.unsplash.com/photo-1515150144380-bca1bb3c7f30?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Shelter",      "artist": "Porter Robinson", "image": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?auto=format&fit=crop&w=200&q=80", "preview": "#"},
            ],
        },
        {
            "name": "Workout Energy",
            "description": "High-energy playlists to power every set.",
            "query": "workout",
            "images": [
                "https://images.unsplash.com/photo-1517649763962-0c623066013b?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1518640467707-6811f4a6ab73?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1514516870927-9f02e898a860?auto=format&fit=crop&w=1200&q=80",
            ],
            "songs": [
                {"title": "Stronger",          "artist": "Kanye West",              "image": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Can't Hold Us",     "artist": "Macklemore & Ryan Lewis", "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Pump It",           "artist": "Black Eyed Peas",         "image": "https://images.unsplash.com/photo-1523206489230-c012a6a7a88d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Titanium",          "artist": "David Guetta",            "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Eye of the Tiger",  "artist": "Survivor",                "image": "https://images.unsplash.com/photo-1518806118471-f28b20a1d79d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Remember the Name", "artist": "Fort Minor",              "image": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Run the World",     "artist": "Beyoncé",                 "image": "https://images.unsplash.com/photo-1515150144380-bca1bb3c7f30?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Believer",          "artist": "Imagine Dragons",         "image": "https://images.unsplash.com/photo-1498598458707-d4c7eaa4ab9e?auto=format&fit=crop&w=200&q=80", "preview": "#"},
            ],
        },
        {
            "name": "Underground Discoveries",
            "description": "Hidden gems and fresh artists waiting to be found.",
            "query": "indie underground",
            "images": [
                "https://images.unsplash.com/photo-1500534623283-312aade485b7?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1527066597340-badfa7bbce9d?auto=format&fit=crop&w=1200&q=80",
                "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?auto=format&fit=crop&w=1200&q=80",
            ],
            "songs": [
                {"title": "Electric Feel",      "artist": "MGMT",                 "image": "https://images.unsplash.com/photo-1497032205916-ac775f0649ae?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Take Me Out",        "artist": "Franz Ferdinand",      "image": "https://images.unsplash.com/photo-1518674660708-4d5df8fafc1f?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "What You Know",      "artist": "Two Door Cinema Club", "image": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Do I Wanna Know?",   "artist": "Arctic Monkeys",       "image": "https://images.unsplash.com/photo-1518806118471-f28b20a1d79d?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "R U Mine?",          "artist": "Arctic Monkeys",       "image": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Mystery",            "artist": "The Midnight",         "image": "https://images.unsplash.com/photo-1520975910684-0e10ebcfc2cb?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Youth",              "artist": "Glass Animals",        "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=200&q=80", "preview": "#"},
                {"title": "Take a Slice",       "artist": "Glass Animals",        "image": "https://images.unsplash.com/photo-1515150144380-bca1bb3c7f30?auto=format&fit=crop&w=200&q=80", "preview": "#"},
            ],
        },
    ]
    return render_template("index.html", categories=categories)


@app.route("/health")
def health():
    """Lightweight health-check endpoint for monitoring and CI."""
    return jsonify({"status": "ok", "service": "VibeTunes"})


@app.route("/recommend", methods=["POST"])
def recommend():
    """Standard recommendation endpoint using Claude + Spotify (with RAG context)."""
    data = request.get_json(silent=True) or {}
    mood, err = _validate_text_input(data.get("mood", ""), "Mood")
    if err:
        return err

    logger.info("POST /recommend mood='%s...'", mood[:40])
    try:
        mood_analysis = parse_mood(mood)
        raw_tracks = search_tracks(mood, limit=5)
        recommendations = []
        for track in raw_tracks:
            normalized = normalize_track(track)
            normalized["explanation"] = explain_recommendation(
                normalized["title"], normalized["artist"], mood_analysis
            )
            recommendations.append(normalized)
        return jsonify({"mood_analysis": mood_analysis, "recommendations": recommendations})
    except Exception as exc:
        logger.error("recommend error: %s", exc)
        return jsonify({"error": "Recommendation failed. Please try again."}), 500


@app.route("/agent_recommend", methods=["POST"])
def agent_recommend():
    """
    Agentic recommendation endpoint.

    Runs the full 6-step pipeline (RAG → mood analysis → query planning →
    track retrieval → ranking → explanation) and returns both the
    recommendations and the observable agent step log.
    """
    data = request.get_json(silent=True) or {}
    mood, err = _validate_text_input(data.get("mood", ""), "Mood")
    if err:
        return err

    if _anthropic_client is None:
        logger.error("agent_recommend: Anthropic client unavailable")
        return jsonify({"error": "AI service unavailable — check your API key."}), 503

    logger.info("POST /agent_recommend mood='%s...'", mood[:40])
    try:
        result = run_recommendation_agent(mood, _anthropic_client, limit=5)
        return jsonify(result)
    except Exception as exc:
        logger.error("agent_recommend error: %s", exc)
        return jsonify({"error": "Agent pipeline failed. Please try again."}), 500


@app.route("/search", methods=["GET", "POST"])
def search():
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        query = body.get("query", "").strip()
    else:
        query = request.args.get("query", "").strip()

    query, err = _validate_text_input(query, "Query")
    if err:
        return err

    logger.info("search query='%s'", query[:40])
    raw_tracks = search_tracks(query, limit=10)
    results = [normalize_track(t) for t in raw_tracks]
    return jsonify({"results": results, "query": query})


@app.route("/generate_playlist", methods=["POST"])
def generate_playlist():
    body = request.get_json(silent=True) or {}
    prompt_text = (request.form.get("prompt") or body.get("prompt", "")).strip()
    prompt_text, err = _validate_text_input(prompt_text, "Prompt")
    if err:
        return err

    logger.info("generate_playlist prompt='%s...'", prompt_text[:40])
    mood_analysis = parse_mood(prompt_text)
    raw_tracks = search_tracks(prompt_text, limit=8)
    tracks = [normalize_track(t) for t in raw_tracks]
    return jsonify({"playlist": mood_analysis, "tracks": tracks})


@app.route("/daily_vibe")
def daily_vibe():
    hour = datetime.datetime.now().hour
    if hour < 6:
        vibe = "Late-night sessions — the city's asleep, the music isn't"
    elif hour < 10:
        vibe = "Morning momentum building — start your day in rhythm"
    elif hour < 13:
        vibe = "Mid-morning focus mode — deep work energy detected"
    elif hour < 16:
        vibe = "Afternoon groove — keep the momentum going"
    elif hour < 19:
        vibe = "Golden hour vibes — the best part of the day"
    elif hour < 22:
        vibe = "Evening wind-down — smooth, mellow, perfect"
    else:
        vibe = "Night owl energy — the real music fans come out now"
    return jsonify({"vibe": vibe})


@app.route("/mood_slide", methods=["POST"])
def mood_slide():
    body = request.get_json(silent=True) or {}
    try:
        energy = max(0, min(100, int(body.get("energy", 50))))
        valence = max(0, min(100, int(body.get("valence", 50))))
    except (TypeError, ValueError):
        return jsonify({"error": "Energy and valence must be integers 0–100"}), 400

    if energy >= 65 and valence >= 65:
        query, label, emoji = "upbeat dance pop energetic happy", "Hype & Happy", "🔥"
    elif energy >= 65 and valence < 35:
        query, label, emoji = "intense drill aggressive dark trap", "Intense & Raw", "⚡"
    elif energy >= 65:
        query, label, emoji = "energetic mid-tempo pop alternative", "Charged Up", "💥"
    elif energy < 35 and valence >= 65:
        query, label, emoji = "chill indie acoustic happy feel-good", "Chill & Happy", "😌"
    elif energy < 35 and valence < 35:
        query, label, emoji = "sad ambient slow emotional indie", "Low & Melancholic", "🌧️"
    elif energy < 35:
        query, label, emoji = "lo-fi ambient study calm", "Soft Mode", "🍃"
    elif valence >= 65:
        query, label, emoji = "mid-tempo pop upbeat feel-good", "Feel Good", "✨"
    elif valence < 35:
        query, label, emoji = "alternative indie melancholic introspective", "Introspective", "🔮"
    else:
        query, label, emoji = "pop balanced mid-tempo", "Balanced", "🎵"

    logger.debug("mood_slide energy=%d valence=%d → label='%s'", energy, valence, label)
    raw_tracks = search_tracks(query, limit=6)
    tracks = [normalize_track(t) for t in raw_tracks]
    return jsonify({"label": label, "emoji": emoji, "tracks": tracks})


@app.route("/genre_blend", methods=["POST"])
def genre_blend():
    body = request.get_json(silent=True) or {}
    genre1 = body.get("genre1", "").strip()
    genre2 = body.get("genre2", "").strip()
    if not genre1 or not genre2:
        return jsonify({"error": "Two genres required"}), 400

    query = f"{genre1} {genre2}"
    logger.info("genre_blend: '%s'", query)
    raw_tracks = search_tracks(query, limit=6)
    tracks = [normalize_track(t) for t in raw_tracks]
    return jsonify({"tracks": tracks, "blend": f"{genre1} + {genre2}"})


@app.route("/personality", methods=["POST"])
def personality():
    body = request.get_json(silent=True) or {}
    mood_history = body.get("history", [])

    if not mood_history:
        return jsonify({
            "type": "Fresh Listener 🎧",
            "description": "Your musical identity is still forming — keep exploring",
            "top_mood": "Exploring",
            "energy_label": "TBD",
            "mood_counts": {},
            "sessions": 0,
        })

    counts = {}
    for m in mood_history:
        m_lower = str(m).lower()
        matched = False
        for key in MOOD_MAP:
            if key in m_lower or m_lower in key or MOOD_MAP[key]["label"].lower() in m_lower:
                counts[key] = counts.get(key, 0) + 1
                matched = True
                break
        if not matched:
            counts["other"] = counts.get("other", 0) + 1

    top = max(
        (k for k in counts if k != "other"),
        key=lambda k: counts[k],
        default=None,
    )
    if not top:
        top = "chill"

    p_type, p_desc, energy_label = PERSONALITY_MAP.get(
        top, ("Vibe Shifter 🌈", "Your taste defies categories — always exploring", "Variable")
    )

    return jsonify({
        "type": p_type,
        "description": p_desc,
        "top_mood": MOOD_MAP.get(top, {}).get("label", "Mixed"),
        "energy_label": energy_label,
        "mood_counts": {k: v for k, v in counts.items() if k != "other"},
        "sessions": len(mood_history),
    })


if __name__ == "__main__":
    import threading
    import webbrowser

    port = int(os.getenv("PORT", 5002))
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(debug=True, host="0.0.0.0", port=port)
