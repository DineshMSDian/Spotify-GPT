import os
from dotenv import load_dotenv
import requests
import streamlit as st

load_dotenv()

API_URL = os.getenv('API_URL', 'http://127.0.0.1:8000').rstrip('/')

st.set_page_config(
    page_title='Spotify-GPT | Personal Wrapped Assistant',
    page_icon='🎧',
    layout='wide',
    initial_sidebar_state='expanded',
)

st.markdown("""
<style>
    .stApp {
        background: linear-gradient(180deg, #121212 0%, #161b18 55%, #0d0d0d 100%);
        color: #f5f5f5;
    }
    .wrapped-hero {
        padding: 1.4rem 1.8rem;
        border-radius: 16px;
        background: linear-gradient(135deg, #1db954 0%, #169c46 55%, #0f5f2c 100%);
        color: #0b0b0b;
        margin-bottom: 1.2rem;
    }
    .wrapped-hero h1 {
        margin: 0;
        font-size: 2rem;
        font-weight: 800;
    }
    .wrapped-hero p {
        margin: 0.35rem 0 0 0;
        font-size: 1rem;
        font-weight: 600;
    }
    .metric-card {
        background-color: #1e1e1e;
        border: 1px solid #2b2b2b;
        border-radius: 12px;
        padding: 0.75rem 1rem;
        margin-bottom: 0.6rem;
    }
    .metric-label {
        color: #b3b3b3;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .metric-value {
        color: #1db954;
        font-size: 1.35rem;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="wrapped-hero">
    <h1>🎧 Spotify-GPT Wrapped</h1>
    <p>Ask anything about 4 years of your listening history — powered by LangGraph, 20 Wrapped SQL tools &amp; safe dynamic SQL.</p>
</div>
""", unsafe_allow_html=True)


SAMPLE_QUESTIONS = [
    'Give me my overall Spotify Wrapped summary',
    'Who were my top 5 artists in 2024 by listening hours?',
    'Which time of day do I skip songs the most?',
    'What is my longest repeat streak on a single song?',
    'Compare my weekday vs weekend listening habits',
    'How much did I listen in shuffle vs user_search mode?',
]


@st.cache_data(ttl=120, show_spinner=False)
def fetch_overview():
    response = requests.get(f'{API_URL}/overview', timeout=15)
    response.raise_for_status()
    return response.json()


with st.sidebar:
    st.subheader('📊 Your Listening Snapshot')
    try:
        overview = fetch_overview()
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Total Listening Time</div>
                <div class="metric-value">{overview['total_hours']:,.1f} hrs</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Qualified Plays</div>
                <div class="metric-value">{overview['qualified_plays']:,}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Unique Tracks / Artists</div>
                <div class="metric-value">{overview['unique_tracks']:,} / {overview['unique_artists']:,}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">All-Time #1 Artist</div>
                <div class="metric-value">{overview.get('top_artist') or 'N/A'}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    except Exception:
        st.warning('Start FastAPI backend to load live Wrapped overview.')

    st.divider()
    st.subheader('⚡ Try a Wrapped Prompt')
    for idx, prompt in enumerate(SAMPLE_QUESTIONS):
        if st.button(prompt, key=f'sample_{idx}', use_container_width=True):
            st.session_state['queued_prompt'] = prompt

    st.divider()
    if st.button('🗑️ Clear Conversation', use_container_width=True):
        st.session_state['chat_history'] = []
        st.session_state['queued_prompt'] = None
        st.rerun()
