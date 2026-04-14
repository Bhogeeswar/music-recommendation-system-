import os
os.environ.pop('REQUESTS_CA_BUNDLE', None)
os.environ.pop('CURL_CA_BUNDLE', None)
import streamlit as st
import requests
import spotipy
import datetime
from spotipy.oauth2 import SpotifyClientCredentials
from urllib.parse import quote, quote_plus

class MusicRecommender:
    def __init__(self):
        self._init_spotify_client()
        self.api_url = os.getenv("API_URL", "http://127.0.0.1:8000/recommend/")
        self._configure_ui()

    def _init_spotify_client(self):
        """Initialize Spotify client with secrets from secrets.toml"""
        try:
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            session = requests.Session()
            session.verify = False
            
            client_id = st.secrets["SPOTIPY_CLIENT_ID"]
            client_secret = st.secrets["SPOTIPY_CLIENT_SECRET"]
            auth_manager = SpotifyClientCredentials(
                client_id=client_id,
                client_secret=client_secret,
                requests_session=session
            )
            self.sp = spotipy.Spotify(auth_manager=auth_manager, requests_session=session)
        except KeyError as e:
            st.error(f"Missing secret: {str(e)}")
            st.stop()
        except Exception as e:
            st.error(f"Failed to initialize Spotify client: {str(e)}")
            st.stop()

    def get_spotify_embed(track_id):
        """Returns the HTML for embedding a Spotify player."""
        embed_html = f"""
        <iframe src="https://open.spotify.com/embed/track/{track_id}" width="300" height="80" frameborder="0" allowtransparency="true" allow="encrypted-media"></iframe>
        """
        return embed_html
    def get_song_info(self, song_name, artist_name):
        """Web search for preview using open iTunes Search API without auth keys"""
        try:
            import requests
            import urllib.parse
            import re
            import urllib3
            
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            
            def fetch_itunes(s_name):
                q = urllib.parse.quote(f"{artist_name} {s_name}")
                url = f"https://itunes.apple.com/search?term={q}&entity=song&limit=1"
                headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
                response = requests.get(url, timeout=5, verify=False, headers=headers)
                if response.status_code != 200:
                    return None
                data = response.json()
                return data['results'][0] if data.get('resultCount', 0) > 0 else None

            track = fetch_itunes(song_name)
            if not track:
                # Retry with simplified name to remove things like " - US Pop Mix"
                simple_song = re.split(r'[-(\[]', song_name)[0].strip()
                if simple_song and simple_song != song_name:
                    track = fetch_itunes(simple_song)
            
            if not track:
                return None
            
            # iTunes returns 100x100 by default, replace string to get 400x400
            artwork = track.get('artworkUrl100', '')
            if artwork:
                artwork = artwork.replace('100x100bb', '400x400bb')
            
            return {
                'preview_url': track.get('previewUrl'),
                'explicit': track.get('trackExplicitness') == 'explicit',
                'spotify_id': None,
                'album_cover': artwork if artwork else None,
                'release_date': track.get('releaseDate', ''),
                'spotify_url': track.get('trackViewUrl'),
                'track_name': track.get('trackName', song_name)
            }
        except Exception as e:
            # Silently fallback to placeholder when API unavailable
            return None

    def display_recommendation(self, song_name, artist_name):
        """Enhanced display with Exact YouTube Video embed bypass"""
        import re
        import urllib.parse
        
        simple_song = re.split(r'[-(\[]', song_name)[0].strip()
        search_query = f"{artist_name} {simple_song}"
        
        # Scrape precise Video ID from YouTube safely
        def get_youtube_id(query):
            import requests, urllib3
            urllib3.disable_warnings()
            q = urllib.parse.quote(query)
            try:
                html = requests.get(f"https://www.youtube.com/results?search_query={q}", 
                                    verify=False, timeout=5, 
                                    headers={'User-Agent': 'Mozilla/5.0'}).text
                match = re.search(r'"videoId":"([^"]{11})"', html)
                if match:
                    return match.group(1)
            except Exception:
                pass
            return None
            
        vid_id = get_youtube_id(search_query)
        
        if vid_id:
            youtube_embed = f"""
            <div style="display: flex; justify-content: center; align-items: center; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.6); margin-bottom: 20px; background: #000;">
                <iframe width="100%" height="315" 
                    src="https://www.youtube.com/embed/{vid_id}" 
                    title="YouTube music player" 
                    frameborder="0" 
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" 
                    allowfullscreen>
                </iframe>
            </div>
            """
        else:
            youtube_embed = """
            <div style="width:100%; height:315px; background:rgba(0,0,0,0.4); border-radius:10px; display:flex; align-items:center; justify-content:center; color:#ccc;">
                <p>No video available for this track.</p>
            </div>
            """

        col1, col2 = st.columns([1, 2])

        with col1:
            st.markdown(youtube_embed, unsafe_allow_html=True)

        with col2:
            st.markdown(f"""
                <div style='padding: 20px; border-radius: 10px; background: rgba(0, 0, 0, 0.4);'>
                    <h3 style='color: #FEBCAE; margin-bottom: 15px; 
                    font-size: 32px; font-weight: bold; 
                    text-shadow: 1px 1px 10px rgba(255, 200, 200, 0.8);'>
                    {song_name}</h3>
                    <p style='font-size: 1.1rem;'>by {artist_name}</p>
                </div>
                """, unsafe_allow_html=True)

    def _show_alternatives(self, song_name, artist_name, spotify_id=None):
        """Service-specific URL formatting with proper encoding"""
        base_query = f"{song_name} {artist_name}"

        # Create platform-specific URLs
        urls = {
            'Spotify Direct': f"https://open.spotify.com/track/{spotify_id}" if spotify_id else
            f"https://open.spotify.com/search/{quote(base_query)}",
            'YouTube Music': f"https://music.youtube.com/search?q={quote_plus(base_query)}",
            'SoundCloud': f"https://soundcloud.com/search?q={quote_plus(base_query)}",
            'Deezer': f"https://www.deezer.com/search/{quote(base_query)}"
        }

        with st.expander("🔊 Alternative Listening Options", expanded=True):
            st.markdown("""
                   <style>
                   .service-link {
                       padding: 0.5rem;
                       border-radius: 4px;
                       margin: 0.3rem 0;
                       background: rgba(255,255,255,0.1);
                       transition: all 0.3s;
                   }
                   .service-link:hover {
                       background: rgba(255,255,255,0.2);
                   }
                   </style>
               """, unsafe_allow_html=True)

            for service, url in urls.items():
                st.markdown(f"""
                       <a href="{url}" target="_blank" class="service-link">
                           🎧 {service} → 
                           <span style="float: right; color: #888; font-size: 0.9rem;">
                               {service.split()[0]}
                           </span>
                       </a>
                   """, unsafe_allow_html=True)

    def _configure_ui(self):
        """Configure all UI elements and styles"""
        self._set_background()
        self._set_title()
        self._set_input_style()
        self._set_main_layout()

    def _set_background(self):
        """Set background image with overlay"""
        bg_image = "https://images.pexels.com/photos/1763075/pexels-photo-1763075.jpeg"
        st.markdown(f"""
            <style>
            .stApp {{
                background: url({bg_image}) no-repeat center center fixed;
                background-size: cover;
            }}
            .stApp::before {{
                content: "";
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0, 0, 0, 0.6);
                z-index: -1;
            }}
            </style>
            """, unsafe_allow_html=True)

    def _set_title(self):
        """Set custom styled title with enforced color"""
        st.markdown("""
           <link href="https://fonts.googleapis.com/css2?family=Metamorphous&display=swap" rel="stylesheet">
            <style>
            .title-container {
                width: 100%;
                display: flex !important;
                justify-content: center !important;
            }
            .main-title {
                font-size: 4rem !important;
                font-family: 'Metamorphous', serif !important;
                color: #2A0101 !important;  <!-- Forced color -->
                text-align: center !important;
                margin: 3rem 0 !important;
                font-weight: 900 !important;
                text-shadow: 
                    0 2px 4px rgba(0, 0, 0, 0.3) !important;
                background: linear-gradient(
                    to bottom right,
                    rgba(255, 255, 255, 0.15),
                    rgba(255, 255, 255, 0.05)
                ) !important;
                padding: 12px 24px !important;
                border-radius: 6px !important;
                border: 1px solid rgba(42, 1, 1, 0.2) !important;
            }
            </style>
            <div class="title-container">
                <h1 class="main-title">Harmony Guide</h1>
            </div>
            """, unsafe_allow_html=True)

    def _set_input_style(self):
        """Style input elements"""
        st.markdown("""
            <style>
            .stTextInput > div > div > input {
                font-size: 18px;
                padding: 12px;
                border-radius: 6px;
                border: 2px solid #FF6666;
                background: rgba(50, 50, 50, 0.7);
                color: #FFFFFF;
            }
            .stTextInput > div > div > input::placeholder {
                color: rgba(255, 200, 200, 0.6);
                font-style: italic;
            }
            .stTextInput input {
                background: rgba(255, 204, 204, 0.15) !important;
                border: 2px solid #CD3232 !important;
                color: white !important;
                border-radius: 6px;
                padding: 12px;
            }
            div.stButton > button {
                display: block;
                margin: 0 auto;
            }
            .stButton>button {
                background: #CD3232 !important;
                color: white !important;
                border: none;
                border-radius: 8px;
                padding: 12px 24px;
                font-weight: bold;
                transition: all 0.3s;
            }
            .stButton>button:hover {
                transform: scale(1.05);
                box-shadow: 0 0 15px #CD3232;
            }
            </style>
            """, unsafe_allow_html=True)

    def _set_main_layout(self):
        """Set main content layout"""
        st.markdown("""
            <style>
            .main {
                max-width: 800px;
                margin: 0 auto;
            }
            </style>
            """, unsafe_allow_html=True)

    def run(self):
        """Main application flow"""
        st.markdown(
            "<h3 style='text-align: center; color: #ffffff; margin-bottom: 2rem; "
            "text-shadow: 2px 2px 20px rgba(50, 50, 50, 0.8)'>"
            "Discover your next favorite track</h3>",
            unsafe_allow_html=True)

        artist_name = st.text_input("Enter artist name:", key="artist_input")

        if st.button("Get Recommendation", type="primary"):
            if not artist_name.strip():
                st.warning("Please enter an artist name")
                return

            try:
                response = requests.get(f"{self.api_url}?artist_name={artist_name}")
                response.raise_for_status()
                result = response.json()
                raw_recommended = result['recommended_song']
                if "No exact match" in raw_recommended:
                    st.warning(raw_recommended)
                    return
                recommended_song = raw_recommended.split(": ")[-1]
                try:
                    best_match_artist = raw_recommended.split(" by ")[1].split(":")[0]
                except Exception:
                    best_match_artist = artist_name
                self.display_recommendation(recommended_song, best_match_artist)

            except requests.exceptions.RequestException as e:
                st.error(f"Recommendation service unavailable: {str(e)}")
            except KeyError:
                st.error("Unexpected response format from API")


if __name__ == "__main__":
    recommender = MusicRecommender()
    recommender.run()

#streamlit run streamlit_app.py