from pathlib import Path

PROJECT_PATH = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_PATH / 'data' / 'raw'
DATA_PROCESSED = PROJECT_PATH / 'data' / 'processed'

# Files
FILES = [
    'Streaming_History_Audio_2022.json',
    'Streaming_History_Audio_2023.json',
    'Streaming_History_Audio_2024.json',
    'Streaming_History_Audio_2025.json',
    'Streaming_History_Audio_2026.json',
]

# schema Decisions

# 1. drop columns

DROP_COLS = ['platform', 'conn_country', 'ip_addr', 'episode_name', 'episode_show_name', 'spotify_episode_uri', 'audiobook_title', 'audiobook_uri', 'audiobook_chapter_uri', 'audiobook_chapter_title', 'incognito_mode']

# 2. Rename columns

RENAME_COLS = {
    'master_metadata_track_name': 'track_name',
    'master_metadata_album_artist_name': 'artist_name',
    'master_metadata_album_album_name': 'album_name',
    'spotify_track_uri': 'track_uri',
}

# 3. Rearrange the columns

REARRANGE_COLS = ['ts', 'time', 'hour', 'date', 'month', 'day_of_week', 'day', 'month_name', 'year',
                  'ms_played', 'duration_minutes', 'track_name', 'artist_name', 'album_name', 'track_uri',
                  'reason_start', 'reason_end', 'shuffle', 'skipped', 'offline', 'offline_timestamp', 
                  ]