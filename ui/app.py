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
