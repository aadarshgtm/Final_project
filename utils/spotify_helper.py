import os
from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

# Load environment variables from .env file
load_dotenv()

# Get Spotify API credentials
CLIENT_ID = os.getenv('SPOTIFY_CLIENT_ID')
CLIENT_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET')

# Authenticate with Spotify API
try:
    auth_manager = SpotifyClientCredentials(client_id=CLIENT_ID, client_secret=CLIENT_SECRET)
    sp = spotipy.Spotify(auth_manager=auth_manager)
except Exception as e:
    print(f"Warning: Spotify client failed to initialize: {e}")
    sp = None

def search_tracks(query, limit=10):
    """
    Search for tracks on Spotify based on a query (e.g., genre, mood keywords).
    Returns a list of track dictionaries.
    """
    if sp is None:
        return []
    try:
        results = sp.search(q=query, type='track', limit=limit)
        tracks = results['tracks']['items']
        return tracks
    except Exception as e:
        print(f"Error searching tracks: {e}")
        return []

def get_track_details(track_id):
    """
    Get detailed information about a specific track by its Spotify ID.
    Returns a dictionary with track details.
    """
    try:
        track = sp.track(track_id)
        return {
            'id': track['id'],
            'name': track['name'],
            'artist': track['artists'][0]['name'],
            'album': track['album']['name'],
            'image_url': track['album']['images'][0]['url'] if track['album']['images'] else None,
            'preview_url': track['preview_url'],
            'external_url': track['external_urls']['spotify'],
            'uri': track['uri']
        }
    except Exception as e:
        print(f"Error getting track details: {e}")
        return None