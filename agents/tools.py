import json
from langchain_core.tools import tool

from database.configs import DB_SCHEMA, TABLE_NAME
from utils.database import DatabaseUtil

FULL_TABLE = f'{DB_SCHEMA}.{TABLE_NAME}'


def _run_tool_query(query: str, params: tuple | list | None = None) -> str:
    db = DatabaseUtil()
    try:
        result = db.execute_readonly(query, params)
    finally:
        db.close()
    return json.dumps(result)


def _clamp_limit(limit: int) -> int:
    return max(1, min(int(limit), 50))


@tool
def get_overall_listening_summary(year: int | None = None) -> str:
    """Get overall Spotify listening summary: total events, qualified plays, skips, unique tracks, unique artists, total hours, and active days, optionally filtered by year."""
    where_clause = 'WHERE year = %s' if year is not None else ''
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        COUNT(*) AS total_events,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
        COUNT(*) FILTER (WHERE is_skipped = true) AS skipped_plays,
        COUNT(DISTINCT spotify_track_uri) FILTER (WHERE qualified_play = true) AS unique_tracks,
        COUNT(DISTINCT artist_name) FILTER (WHERE qualified_play = true AND artist_name IS NOT NULL) AS unique_artists,
        ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours,
        COUNT(DISTINCT local_date) FILTER (WHERE qualified_play = true) AS active_days
    FROM {FULL_TABLE}
    {where_clause}
    """
    return _run_tool_query(query, params)


@tool
def get_top_artists(year: int | None = None, month: int | None = None, metric: str = 'plays', limit: int = 10) -> str:
    """Get top Spotify artists ranked by qualified play count ('plays') or listening hours ('hours'), optionally filtered by year and month."""
    filters = ['qualified_play = true', 'artist_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    if month is not None:
        filters.append('month = %s')
        params.append(month)
    order_col = 'total_hours DESC' if metric.lower() == 'hours' else 'play_count DESC'
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        artist_name,
        COUNT(*) AS play_count,
        COUNT(DISTINCT spotify_track_uri) AS unique_tracks,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY artist_name
    ORDER BY {order_col}
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_top_tracks(year: int | None = None, month: int | None = None, metric: str = 'plays', limit: int = 10) -> str:
    """Get top Spotify tracks ranked by qualified play count ('plays') or listening minutes ('minutes'/'hours'), optionally filtered by year and month."""
    filters = ['qualified_play = true', 'track_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    if month is not None:
        filters.append('month = %s')
        params.append(month)
    order_col = 'total_minutes DESC' if metric.lower() in ('minutes', 'hours', 'duration') else 'play_count DESC'
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        track_name,
        MAX(artist_name) AS artist_name,
        spotify_track_uri,
        COUNT(*) AS play_count,
        ROUND(SUM(seconds_played) / 60.0, 2) AS total_minutes
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY spotify_track_uri, track_name
    ORDER BY {order_col}
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_top_albums(year: int | None = None, metric: str = 'plays', limit: int = 10) -> str:
    """Get top Spotify albums ranked by qualified play count ('plays') or listening hours ('hours'), optionally filtered by year."""
    filters = ['qualified_play = true', 'album_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    order_col = 'total_hours DESC' if metric.lower() == 'hours' else 'play_count DESC'
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        album_name,
        MAX(artist_name) AS artist_name,
        COUNT(*) AS play_count,
        COUNT(DISTINCT spotify_track_uri) AS unique_tracks,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY album_name
    ORDER BY {order_col}
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_yearly_wrapped_summary() -> str:
    """Get a year-by-year Spotify Wrapped summary with qualified plays, hours listened, unique tracks, unique artists, and skip rate for each year."""
    query = f"""
    SELECT
        year,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
        COUNT(DISTINCT spotify_track_uri) FILTER (WHERE qualified_play = true) AS unique_tracks,
        COUNT(DISTINCT artist_name) FILTER (WHERE qualified_play = true AND artist_name IS NOT NULL) AS unique_artists,
        ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_skipped = true) / NULLIF(COUNT(*), 0), 2) AS skip_rate_pct
    FROM {FULL_TABLE}
    GROUP BY year
    ORDER BY year ASC
    """
    return _run_tool_query(query)


@tool
def get_monthly_listening_trend(year: int | None = None) -> str:
    """Get monthly listening trend (qualified plays, unique tracks, and hours listened) optionally filtered by year."""
    where_clause = 'WHERE qualified_play = true AND year = %s' if year is not None else 'WHERE qualified_play = true'
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        year,
        month,
        COUNT(*) AS qualified_plays,
        COUNT(DISTINCT spotify_track_uri) AS unique_tracks,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY year, month
    ORDER BY year ASC, month ASC
    """
    return _run_tool_query(query, params)


@tool
def get_time_of_day_breakdown(year: int | None = None) -> str:
    """Get listening breakdown across morning, afternoon, evening, and night in IST, optionally filtered by year."""
    where_clause = 'WHERE qualified_play = true AND year = %s' if year is not None else 'WHERE qualified_play = true'
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        time_of_day,
        COUNT(*) AS qualified_plays,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours,
        COUNT(DISTINCT spotify_track_uri) AS unique_tracks
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY time_of_day
    ORDER BY total_hours DESC
    """
    return _run_tool_query(query, params)


@tool
def get_weekday_vs_weekend_stats(year: int | None = None) -> str:
    """Compare weekday vs weekend listening volume, hours, and skip rate, optionally filtered by year."""
    where_clause = 'WHERE year = %s' if year is not None else ''
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        day_type,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
        ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_skipped = true) / NULLIF(COUNT(*), 0), 2) AS skip_rate_pct
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY day_type
    ORDER BY total_hours DESC
    """
    return _run_tool_query(query, params)


@tool
def get_listening_mode_breakdown(year: int | None = None) -> str:
    """Get listening breakdown across listening modes (user_search, shuffle, sequential), optionally filtered by year."""
    where_clause = 'WHERE year = %s' if year is not None else ''
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        listening_mode,
        COUNT(*) AS total_events,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
        ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_skipped = true) / NULLIF(COUNT(*), 0), 2) AS skip_rate_pct
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY listening_mode
    ORDER BY qualified_plays DESC
    """
    return _run_tool_query(query, params)


@tool
def get_weekly_pattern_by_month_week(year: int | None = None) -> str:
    """Get listening activity grouped by week_of_month (1 through 5), optionally filtered by year."""
    where_clause = 'WHERE qualified_play = true AND year = %s' if year is not None else 'WHERE qualified_play = true'
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        week_of_month,
        COUNT(*) AS qualified_plays,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY week_of_month
    ORDER BY week_of_month ASC
    """
    return _run_tool_query(query, params)


@tool
def get_most_skipped_tracks(year: int | None = None, limit: int = 10) -> str:
    """Get tracks with the most skips (is_skipped = true), optionally filtered by year."""
    filters = ['is_skipped = true', 'track_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        track_name,
        MAX(artist_name) AS artist_name,
        COUNT(*) AS skip_count
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY spotify_track_uri, track_name
    ORDER BY skip_count DESC
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_most_skipped_artists(year: int | None = None, limit: int = 10) -> str:
    """Get artists with the most skipped events, optionally filtered by year."""
    filters = ['is_skipped = true', 'artist_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        artist_name,
        COUNT(*) AS skip_count
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY artist_name
    ORDER BY skip_count DESC
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_skip_rate_by_time_of_day(year: int | None = None) -> str:
    """Get skip count and skip percentage by time_of_day (morning, afternoon, evening, night), optionally filtered by year."""
    where_clause = 'WHERE year = %s' if year is not None else ''
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        time_of_day,
        COUNT(*) AS total_events,
        COUNT(*) FILTER (WHERE is_skipped = true) AS skip_count,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_skipped = true) / NULLIF(COUNT(*), 0), 2) AS skip_rate_pct
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY time_of_day
    ORDER BY skip_count DESC
    """
    return _run_tool_query(query, params)


@tool
def get_longest_repeat_streaks(year: int | None = None, limit: int = 10) -> str:
    """Get the longest consecutive repeat streaks of the same song in a session (current_song_streak), optionally filtered by year."""
    filters = ['track_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        track_name,
        artist_name,
        current_song_streak AS max_repeat_streak,
        ROUND(current_song_streak_played_ms / 60000.0, 2) AS streak_minutes,
        current_song_streak_started_at,
        local_date
    FROM {FULL_TABLE}
    WHERE {where_sql}
    ORDER BY current_song_streak DESC, current_song_streak_played_ms DESC
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_longest_shuffle_streaks(year: int | None = None, limit: int = 10) -> str:
    """Get the longest consecutive shuffle streaks inside listening sessions, optionally filtered by year."""
    where_clause = 'WHERE year = %s' if year is not None else ''
    params: list = [year] if year is not None else []
    params.append(_clamp_limit(limit))
    query = f"""
    SELECT
        session_id,
        MAX(shuffle_streak) AS max_shuffle_streak,
        MIN(local_date) AS session_date,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays
    FROM {FULL_TABLE}
    {where_clause}
    GROUP BY session_id
    ORDER BY max_shuffle_streak DESC
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))
