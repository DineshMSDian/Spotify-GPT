import html
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv('API_URL', 'http://127.0.0.1:8000').rstrip('/')
YEARS = '2022–2026'
VIEW_STORY = 'Your Wrapped'
VIEW_ASK = 'Ask Wrapped'

st.set_page_config(
    page_title='Spotify Wrapped | Your listening story',
    page_icon='S',
    layout='centered',
    initial_sidebar_state='collapsed',
)

THEME = {
    'grape': dict(bg='#5B2BE0', page='#2A0F7A', fg='#F6F1FF', ac='#D4FF3F', big='#D4FF3F', shade='rgba(0,0,0,.16)'),
    'coral': dict(bg='#FF5A3C', page='#8C1F0A', fg='#1D0A05', ac='#FFE45E', big='#1D0A05', shade='rgba(255,255,255,.22)'),
    'mint': dict(bg='#0F6B52', page='#05291F', fg='#EEFFF6', ac='#B8FF6A', big='#B8FF6A', shade='rgba(0,0,0,.18)'),
    'pink': dict(bg='#FF8FC7', page='#7A1A55', fg='#2A0A22', ac='#FFF36B', big='#2A0A22', shade='rgba(255,255,255,.3)'),
    'blue': dict(bg='#2748FF', page='#0A1450', fg='#F2F5FF', ac='#FFB86B', big='#FFB86B', shade='rgba(0,0,0,.18)'),
    'ink': dict(bg='#17141F', page='#0B0912', fg='#F5F3FA', ac='#D4FF3F', big='#D4FF3F', shade='rgba(255,255,255,.07)'),
}

SLIDES = [
    {'kind': 'hours', 'theme': 'coral'},
    {'kind': 'plays', 'theme': 'blue'},
    {'kind': 'artist', 'theme': 'pink'},
    {'kind': 'ask', 'theme': 'mint', 'title': 'Your top five, ranked.',
     'question': 'Who were my top 5 artists of all time by listening hours?'},
    {'kind': 'ask', 'theme': 'grape', 'title': 'When you skip the most.',
     'question': 'Which time of day do I skip songs the most?'},
    {'kind': 'ask', 'theme': 'coral', 'title': 'Your longest repeat.',
     'question': 'What is my longest repeat streak on a single song?'},
    {'kind': 'ask', 'theme': 'blue', 'title': 'Weekdays vs weekends.',
     'question': 'Compare my weekday vs weekend listening habits'},
    {'kind': 'ask', 'theme': 'pink', 'title': 'Shuffle or search?',
     'question': 'How much did I listen in shuffle vs user_search mode?'},
    {'kind': 'recap', 'theme': 'ink'},
]

@st.cache_data(ttl=120, show_spinner=False)
def fetch_overview():
    response = requests.get(f'{API_URL}/overview', timeout=15)
    response.raise_for_status()
    return response.json()


def get_overview():
    try:
        return fetch_overview()
    except Exception:
        return None


def send_chat_message(question: str, history: list[dict]) -> dict:
    payload = {
        'question': question,
        'history': [{'role': item['role'], 'content': item['content']} for item in history],
    }
    response = requests.post(f'{API_URL}/chat', json=payload, timeout=120)
    response.raise_for_status()
    return response.json()


def load_slide(question: str) -> dict:
    """Plain function (no Streamlit calls) so it is safe to run in worker threads."""
    try:
        data = send_chat_message(question, [])
        return {
            'ok': True,
            'answer': data.get('answer', ''),
            'status': data.get('status', 'ok'),
            'route': data.get('route_used'),
            'tool': data.get('tool_used'),
            'sql': data.get('sql_query'),
        }
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}


def prefetch_story(questions, on_progress):
    results = {}
    if not questions:
        on_progress(1.0)
        return results
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(load_slide, q): q for q in questions}
        for done, future in enumerate(as_completed(futures), 1):
            results[futures[future]] = future.result()
            on_progress(done / len(questions))
    return results

ss = st.session_state
ss.setdefault('view', VIEW_STORY)
ss.setdefault('phase', 'cover')  # cover -> loading -> story
ss.setdefault('slide', 0)
ss.setdefault('story_data', {})
ss.setdefault('chat_history', [])
ss.setdefault('queued_prompt', None)


def start_story():
    ss.phase = 'loading'


def go(delta: int):
    ss.slide = max(0, min(len(SLIDES) - 1, ss.slide + delta))


def replay():
    ss.slide = 0
    ss.phase = 'story'


def open_ask():
    ss.view = VIEW_ASK


def set_view(name: str):
    ss.view = name


def retry_slide(question: str):
    ss.story_data.pop(question, None)


def clear_chat():
    ss.chat_history = []


def retry_overview():
    fetch_overview.clear()

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Figtree:wght@400;500;600;700&display=swap');

html, body, .stApp, button, input, textarea { font-family: 'Figtree', sans-serif; }
.stApp { color: #F5F3FA; transition: background-color .6s ease; }
#MainMenu, footer, [data-testid="stDeployButton"] { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding: 1.2rem 1rem 6rem; }

.brand { display:flex; align-items:center; justify-content:center; gap:.55rem; margin:.2rem 0 .9rem;
         font-family:'Bricolage Grotesque',sans-serif; font-weight:700; letter-spacing:-.03em; color:#F5F3FA; }
.brand-mark { display:grid; place-items:center; width:1.9rem; height:1.9rem; border-radius:50%;
              background:#D4FF3F; color:#150A24; font-size:1.05rem; }
/* ---------- view switch ---------- */
.st-key-switch { align-items:center; margin-bottom:1.1rem; }
.st-key-switch [data-testid="stHorizontalBlock"] {
    width:auto; display:inline-flex; flex-wrap:nowrap !important; gap:.25rem; padding:.3rem;
    background:rgba(11,9,18,.72); border:1px solid rgba(255,255,255,.14); border-radius:999px; backdrop-filter:blur(8px); }
.st-key-switch [data-testid="stColumn"], .st-key-switch [data-testid="column"] {
    width:auto !important; flex:0 0 auto !important; min-width:0 !important; }
.st-key-switch .stButton { width:auto; }
.st-key-switch .stButton > button { min-height:2.5rem; padding:0 1.2rem; border-radius:999px; border:none;
    background:transparent; color:#b9b5c6; font-weight:700; }
.st-key-switch .stButton > button:hover { color:#fff; background:rgba(255,255,255,.08); }
.st-key-switch .stButton > button[data-testid="stBaseButton-primary"] { background:#D4FF3F; color:#150A24; }
.st-key-switch .stButton > button p { color:inherit !important; }

/* ---------- story card ---------- */
[class*="st-key-card_"] {
    position:relative; isolation:isolate; overflow:hidden;
    max-width:480px; margin:0 auto; min-height:min(700px, 84vh);
    padding:1.15rem 1.5rem 1.5rem; gap:.7rem;
    border-radius:32px; background:var(--bg); color:var(--fg);
    box-shadow:0 30px 80px rgba(0,0,0,.38);
}
[class*="st-key-card_"]::before {
    content:''; position:absolute; z-index:-1; width:420px; height:420px; border-radius:50%;
    right:-210px; top:34%; background:var(--shade);
}
[class*="st-key-card_"]::after {
    content:''; position:absolute; z-index:-1; width:300px; height:300px; border-radius:50%;
    left:-150px; bottom:-120px; border:46px solid var(--shade);
}
.st-key-body { min-height:300px; }

.prog { display:flex; gap:4px; margin:.1rem 0 1.4rem; }
.prog i { flex:1; height:4px; border-radius:2px; background:var(--fg); opacity:.28; }
.prog i.on { opacity:1; }

.h { font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:2.2rem; line-height:1.02;
     letter-spacing:-.035em; margin:.2rem 0 .5rem; color:var(--fg); max-width:14ch; }
.h.cover { font-size:3.2rem; font-weight:800; max-width:10ch; }
.big { font-family:'Bricolage Grotesque',sans-serif; font-weight:800; letter-spacing:-.05em; line-height:.9;
       color:var(--big); margin:.5rem 0 .3rem; overflow-wrap:anywhere; }
.big.s1 { font-size:7.6rem; } .big.s2 { font-size:5.4rem; }
.big.s3 { font-size:4.6rem; } .big.s4 { font-size:3.3rem; } .big.s5 { font-size:2.5rem; }
.unit { font-family:'Bricolage Grotesque',sans-serif; font-size:1.7rem; font-weight:700; letter-spacing:-.03em; color:var(--fg); }
.sub { font-size:1.08rem; line-height:1.45; max-width:32ch; margin:.9rem 0 0; color:var(--fg); }

.r0 { animation: pop0 .7s cubic-bezier(.2,.8,.2,1) both; }
.r1 { animation: pop1 .7s cubic-bezier(.2,.8,.2,1) both; }
@keyframes pop0 { from { opacity:0; transform:translateY(18px) scale(.97); } to { opacity:1; transform:none; } }
@keyframes pop1 { from { opacity:0; transform:translateY(18px) scale(.97); } to { opacity:1; transform:none; } }

/* answers rendered by st.markdown inside a card */
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] p,
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] li,
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] td,
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] th { color:var(--fg) !important; }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] p { font-size:1.08rem; line-height:1.5; }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] li { font-size:1.12rem; margin:.4rem 0; }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] strong {
    background:var(--ac); color:#150A24 !important; padding:0 .3em; border-radius:6px; font-weight:700; }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] table { width:100%; border-collapse:collapse; }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] th { background:rgba(0,0,0,.2); }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] th,
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] td { border-color:rgba(127,127,127,.35) !important; }
[class*="st-key-card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] a { color:var(--fg) !important; }

/* buttons inside cards */
[class*="st-key-card_"] .stButton > button {
    width:100%; min-height:3.1rem; border-radius:999px; font-weight:700; font-size:1rem;
    background:transparent; color:var(--fg); border:2px solid var(--fg);
}
[class*="st-key-card_"] .stButton > button:hover { background:var(--shade); color:var(--fg); border-color:var(--fg); }
[class*="st-key-card_"] .stButton > button:disabled { opacity:.35; }
[class*="st-key-card_"] .stButton > button[data-testid="stBaseButton-primary"] { background:var(--fg); color:var(--bg); }
[class*="st-key-card_"] .stButton > button[data-testid="stBaseButton-primary"]:hover { opacity:.9; color:var(--bg); background:var(--fg); }
[class*="st-key-card_"] .stButton > button p { color:inherit !important; }
.st-key-nav { margin-top:1.2rem; }

[class*="st-key-card_"] [data-testid="stExpander"] { background:rgba(0,0,0,.22); border:none; border-radius:14px; }
[class*="st-key-card_"] [data-testid="stExpander"] summary,
[class*="st-key-card_"] [data-testid="stExpander"] summary * { color:var(--fg) !important; fill:var(--fg) !important; }
[class*="st-key-card_"] .note { font-size:.9rem; opacity:.85; margin:.4rem 0 0; }

/* vinyl + loader */
.vinyl { position:relative; width:190px; height:190px; border-radius:50%; margin:1rem 0 1.2rem;
         background:repeating-radial-gradient(circle at 50% 50%, #0c0a12 0 2px, #1c1828 2px 4px);
         box-shadow:0 14px 40px rgba(0,0,0,.4); animation:spin 9s linear infinite; }
.vinyl::before { content:''; position:absolute; inset:0; border-radius:50%;
    background:conic-gradient(from 20deg, transparent 0 40deg, rgba(255,255,255,.2) 62deg, transparent 90deg 220deg, rgba(255,255,255,.14) 245deg, transparent 270deg); }
.vinyl span { position:absolute; inset:33%; border-radius:50%; background:var(--ac); }
.vinyl span::after { content:''; position:absolute; inset:41%; border-radius:50%; background:#0c0a12; }
@keyframes spin { to { transform:rotate(360deg); } }
.load { height:10px; border-radius:5px; background:rgba(255,255,255,.22); overflow:hidden; margin-top:1.4rem; }
.load b { display:block; height:100%; border-radius:5px; background:var(--ac); transition:width .3s ease; }

/* recap */
.tiles { display:grid; grid-template-columns:1fr 1fr; gap:.7rem; margin-top:1rem; }
.tile { padding:.9rem 1rem; border-radius:18px; background:rgba(255,255,255,.08); }
.tile.wide { grid-column:1 / -1; background:var(--ac); color:#150A24; }
.tile b { display:block; font-family:'Bricolage Grotesque',sans-serif; font-size:1.9rem; font-weight:800; letter-spacing:-.04em; line-height:1.05; overflow-wrap:anywhere; }
.tile span { font-size:.9rem; opacity:.85; }

/* ---------- ask view ---------- */
[class*="_wide"] { max-width:none; min-height:0; }
[class*="st-key-card_"] .stButton { width:100% !important; }
[class*="st-key-card_"] [data-testid="stSpinner"] * { color:var(--fg) !important; }
.ask-hero { display:flex; align-items:center; justify-content:space-between; gap:1rem; padding-top:.4rem; }
.ask-hero .vinyl { width:150px; height:150px; margin:0; flex:0 0 auto; }
.ask-title { font-family:'Bricolage Grotesque',sans-serif; font-weight:800; font-size:clamp(2.4rem,7vw,3.6rem);
             letter-spacing:-.045em; line-height:1; margin:.4rem 0 .6rem; color:var(--fg); }
.ask-sub { color:var(--fg); margin:0; max-width:36ch; font-size:1.05rem; line-height:1.45; }
.h.wd { max-width:none; font-size:1.9rem; }
.you { display:inline-block; max-width:100%; padding:.6rem 1.05rem; margin:.1rem 0 .9rem; border-radius:20px 20px 20px 4px;
       background:var(--ac); color:#150A24; font-weight:700; font-size:1.02rem; line-height:1.35; }
.tiles4 { display:grid; grid-template-columns:repeat(4,1fr); gap:.8rem; }
.tile4 { padding:1.05rem 1.1rem; border-radius:24px; min-height:112px; }
.tile4 b { display:block; font-family:'Bricolage Grotesque',sans-serif; font-weight:800; font-size:clamp(1.4rem,3vw,2rem);
           letter-spacing:-.045em; line-height:1.05; overflow-wrap:anywhere; }
.tile4 span { display:block; margin-top:.4rem; font-size:.88rem; font-weight:600; }
.tile4.c1 { background:#FF5A3C; color:#1D0A05; } .tile4.c2 { background:#2748FF; color:#F2F5FF; }
.tile4.c3 { background:#FF8FC7; color:#2A0A22; } .tile4.c4 { background:#0F6B52; color:#EEFFF6; }
.st-key-clear button { background:#17141F; color:#F5F3FA; border:1px solid #38343f; border-radius:999px; font-weight:700; }
.st-key-clear button:hover { border-color:#D4FF3F; color:#fff; }
.st-key-clear button p { color:inherit !important; }
.stApp [data-testid="stMarkdownContainer"] p { color:#F5F3FA; }

/* dark chat bar */
[data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {
    background:transparent !important; }
[data-testid="stBottom"] { background:linear-gradient(to top, #0B0912 58%, rgba(11,9,18,0)) !important; }
[data-testid="stBottomBlockContainer"] { max-width:820px; padding-bottom:1.4rem; }
[data-testid="stChatInput"] { background:#17141F !important; border:1px solid #3b3748 !important; border-radius:999px !important;
    box-shadow:0 10px 40px rgba(0,0,0,.4) !important; }
[data-testid="stChatInput"]:focus-within { border-color:#D4FF3F !important; box-shadow:0 0 0 3px rgba(212,255,63,.16) !important; }
[data-testid="stChatInput"] div, [data-testid="stChatInput"] textarea { background-color:transparent !important; border:none !important; box-shadow:none !important; }
[data-testid="stChatInput"] textarea { color:#F5F3FA !important; caret-color:#D4FF3F; }
[data-testid="stChatInput"] textarea::placeholder { color:#9a96a8 !important; opacity:1; }
[data-testid="stChatInput"] button { background:#D4FF3F !important; color:#150A24 !important; border-radius:50% !important; }
[data-testid="stChatInput"] button:disabled { background:#3b3748 !important; color:#8a8698 !important; }
[data-testid="stChatInput"] button svg { fill:currentColor; }

@media (max-width:700px) {
    [class*="st-key-card_"] { padding:1rem 1.15rem 1.3rem; border-radius:26px; }
    .big.s1 { font-size:6.2rem; } .big.s2 { font-size:4.6rem; }
    .tiles4 { grid-template-columns:1fr 1fr; }
}
@media (prefers-reduced-motion: reduce) { * { animation:none !important; transition:none !important; } }
"""


def theme_css() -> str:
    rules = []
    for name, t in THEME.items():
        rules.append(
            f"[class*='st-key-card_{name}']{{--bg:{t['bg']};--fg:{t['fg']};--ac:{t['ac']};--big:{t['big']};--shade:{t['shade']};}}"
        )
    return '\n'.join(rules)


def page_css(theme: str | None, view: str) -> str:
    if view == VIEW_STORY and theme:
        bg = f"background-color:{THEME[theme]['page']} !important; background-image:none !important;"
        width = '560px'
    else:
        bg = ("background-color:#0B0912 !important;"
              "background-image:radial-gradient(ellipse at 85% 0%, rgba(91,43,224,.35), transparent 34rem),"
              "radial-gradient(ellipse at 0% 40%, rgba(15,107,82,.25), transparent 30rem) !important;")
        width = '820px'
    return f".stApp, [data-testid='stAppViewContainer']{{{bg}}} .block-container{{max-width:{width};}}"


def current_theme(view: str):
    if view != VIEW_STORY:
        return None
    if ss.phase in ('cover', 'loading'):
        return 'grape'
    return SLIDES[ss.slide]['theme']

    segs = ''.join(f'<i class="{"on" if n <= idx else ""}"></i>' for n in range(len(SLIDES)))
    return f'<div class="prog">{segs}</div>'


def big_class(text: str, name: bool = False) -> str:
    n = len(text)
    if name:
        return 's3' if n <= 8 else 's4' if n <= 14 else 's5'
    return 's1' if n <= 6 else 's2' if n <= 8 else 's3'


def overview_numbers(ov):
    ov = ov or {}
    return (
        float(ov.get('total_hours') or 0),
        int(ov.get('qualified_plays') or 0),
        int(ov.get('unique_tracks') or 0),
        ov.get('top_artist') or '',
    )

def render_cover(ov):
    with st.container(key='card_grape'):
        st.markdown(
            f'<div class="vinyl"><span></span></div>'
            f'<div class="h cover r0">Your Wrapped {YEARS}</div>'
            f'<p class="sub">Every play, skip and replay from {YEARS}. Watch your story, then ask it anything.</p>',
            unsafe_allow_html=True,
        )
        if ov is None:
            st.markdown(
                '<p class="note">Your stats are not loading. Start the FastAPI backend, then try again.</p>',
                unsafe_allow_html=True,
            )
            st.button('Try again', key='retry_ov', on_click=retry_overview)
        else:
            with st.container(key='nav'):
                st.button('Play my Wrapped', key='play', type='primary', on_click=start_story)


def render_loading():
    missing = [s['question'] for s in SLIDES if s['kind'] == 'ask' and s['question'] not in ss.story_data]
    with st.container(key='card_grape'):
        st.markdown(
            '<div class="vinyl"><span></span></div>'
            '<div class="h">Wrapping your listening.</div>'
            '<p class="sub">Your AI is running the numbers on every play.</p>',
            unsafe_allow_html=True,
        )
        holder = st.empty()

        def bar(p: float):
            holder.markdown(f'<div class="load"><b style="width:{int(p * 100)}%"></b></div>', unsafe_allow_html=True)

        bar(0.05)
        ss.story_data.update(prefetch_story(missing, bar))
    ss.phase = 'story'
    ss.slide = 0
    st.rerun()


def render_nav(idx: int):
    last = idx == len(SLIDES) - 1
    with st.container(key='nav'):
        c1, c2 = st.columns([1, 2])
        if last:
            c1.button('Replay', key='replay', on_click=replay)
            c2.button('Ask your own question', key='to_ask', type='primary', on_click=open_ask)
        else:
            c1.button('Back', key='back', on_click=go, args=(-1,), disabled=idx == 0)
            c2.button('Next', key='next', type='primary', on_click=go, args=(1,))


def render_ask_slide(slide: dict, idx: int, anim: str):
    st.markdown(
        progress_html(idx) + f'<div class="h {anim}">{html.escape(slide["title"])}</div>',
        unsafe_allow_html=True,
    )
    question = slide['question']
    with st.container(key='body'):
        if question not in ss.story_data:
            with st.spinner('Finding this part of your story...'):
                ss.story_data[question] = load_slide(question)
        res = ss.story_data[question]
        if not res['ok']:
            st.markdown('<p class="sub">This part of your story did not load. Check that the backend is running.</p>',
                        unsafe_allow_html=True)
            st.button('Try again', key=f'retry_{idx}', on_click=retry_slide, args=(question,))
            return
        st.markdown(res['answer'])
        if res['status'] == 'clarification':
            st.markdown('<p class="note">This one needs more detail. Try rewording it in Ask Wrapped.</p>',
                        unsafe_allow_html=True)
        elif res['status'] == 'rejected':
            st.markdown('<p class="note">The backend could not answer this one from your listening history.</p>',
                        unsafe_allow_html=True)
        if res.get('sql') or res.get('tool'):
            with st.expander('How this was answered'):
                if res.get('route'):
                    st.write(f"**Route:** {res['route']}")
                if res.get('tool'):
                    st.write(f"**Tool(s):** `{res['tool']}`")
                if res.get('sql'):
                    st.code(res['sql'], language='sql')


def render_recap(ov, idx: int, anim: str):
    hours, plays, tracks, artist = overview_numbers(ov)
    top = html.escape(artist) if artist else 'Still discovering'
    st.markdown(
        progress_html(idx)
        + f'<div class="h {anim}">That is your Wrapped.</div>'
        + '<div class="tiles">'
        + f'<div class="tile wide"><b>{top}</b><span>Your top artist</span></div>'
        + f'<div class="tile"><b>{hours:,.0f}</b><span>hours listened</span></div>'
        + f'<div class="tile"><b>{plays:,}</b><span>qualified plays</span></div>'
        + f'<div class="tile wide" style="background:rgba(255,255,255,.08);color:inherit"><b>{tracks:,}</b><span>tracks discovered</span></div>'
        + '</div>',
        unsafe_allow_html=True,
    )


def render_story(ov):
    if ss.phase == 'cover':
        render_cover(ov)
        return
    if ss.phase == 'loading':
        render_loading()
        return

    idx = ss.slide
    slide = SLIDES[idx]
    anim = f'r{idx % 2}'
    hours, plays, tracks, artist = overview_numbers(ov)

    with st.container(key=f"card_{slide['theme']}"):
        kind = slide['kind']
        if kind == 'hours':
            text = f'{hours:,.0f}'
            st.markdown(
                progress_html(idx)
                + f'<div class="h {anim}">You listened for</div>'
                + f'<div class="big {big_class(text)} {anim}">{text}</div>'
                + '<div class="unit">hours</div>'
                + f'<p class="sub">That is {hours / 24:,.1f} days of non-stop music.</p>',
                unsafe_allow_html=True,
            )
        elif kind == 'plays':
            text = f'{plays:,}'
            ratio = f'Across {tracks:,} different tracks, the average one came back {plays / tracks:.1f} times.' if tracks else ''
            st.markdown(
                progress_html(idx)
                + f'<div class="h {anim}">You logged</div>'
                + f'<div class="big {big_class(text)} {anim}">{text}</div>'
                + '<div class="unit">qualified plays</div>'
                + f'<p class="sub">{ratio}</p>',
                unsafe_allow_html=True,
            )
        elif kind == 'artist':
            name = html.escape(artist) if artist else 'Still discovering'
            st.markdown(
                progress_html(idx)
                + f'<div class="h {anim}">Your top artist is</div>'
                + f'<div class="big {big_class(artist or "Still discovering", name=True)} {anim}">{name}</div>'
                + '<p class="sub">Next up: the full top five.</p>',
                unsafe_allow_html=True,
            )
        elif kind == 'ask':
            render_ask_slide(slide, idx, anim)
        else:
            render_recap(ov, idx, anim)
        render_nav(idx)

ANSWER_THEMES = ['coral', 'blue', 'mint', 'pink', 'grape']


def show_answer(answer: str, trace: dict):
    status = trace.get('status')
    if status == 'clarification':
        st.markdown('<p class="note">A little more detail will help me find the right story.</p>', unsafe_allow_html=True)
    elif status == 'rejected':
        st.markdown('<p class="note">I can answer questions about your Spotify listening history.</p>', unsafe_allow_html=True)
    st.markdown(answer)
    if trace.get('route_used') or trace.get('tool_used') or trace.get('sql_query'):
        with st.expander('Inspect this answer'):
            st.write(f"**Status:** {status}")
            if trace.get('route_used'):
                st.write(f"**Route:** {trace['route_used']}")
            if trace.get('tool_used'):
                st.write(f"**Tool(s):** `{trace['tool_used']}`")
            if trace.get('sql_query'):
                st.code(trace['sql_query'], language='sql')


def you_html(question: str) -> str:
    return f'<div class="you">{html.escape(question)}</div>'


def render_ask(ov):
    hours, plays, tracks, artist = overview_numbers(ov)

    with st.container(key='card_grape_wide_hero'):
        st.markdown(
            '<div class="ask-hero"><div>'
            '<div class="ask-title">Ask your Wrapped.</div>'
            '<p class="ask-sub">Every answer is built from your own listening history, with the SQL to prove it.</p>'
            '</div><div class="vinyl"><span></span></div></div>',
            unsafe_allow_html=True,
        )

    tiles = [
        ('c1', f'{hours:,.1f}' if ov else '--', 'hours listened'),
        ('c2', f'{plays:,}' if ov else '--', 'qualified plays'),
        ('c3', f'{tracks:,}' if ov else '--', 'tracks discovered'),
        ('c4', html.escape(artist) if artist else '--', 'top artist'),
    ]
    st.markdown('<div class="tiles4">' + ''.join(
        f'<div class="tile4 {c}"><b>{v}</b><span>{l}</span></div>' for c, v, l in tiles) + '</div>',
        unsafe_allow_html=True)
    if not ov:
        st.markdown('<p class="empty-hint">Start the FastAPI backend to load your live stats.</p>', unsafe_allow_html=True)

    history = ss.chat_history
    if not history:
        with st.container(key='card_ink_wide_empty'):
            st.markdown(
                '<div class="h wd">Nothing asked yet.</div>'
                '<p class="sub">Type below. Ask about artists, songs, skips, streaks or listening sessions, '
                'in your own words.</p>',
                unsafe_allow_html=True,
            )
    for n in range(0, len(history) - 1, 2):
        i = n // 2
        theme = ANSWER_THEMES[i % len(ANSWER_THEMES)]
        with st.container(key=f'card_{theme}_wide_{i}'):
            st.markdown(you_html(history[n]['content']), unsafe_allow_html=True)
            show_answer(history[n + 1]['content'], history[n + 1].get('trace') or {})
    if history:
        st.button('Clear conversation', key='clear', on_click=clear_chat)

    question = st.chat_input('Ask about your artists, songs, skips, sessions or listening streaks...')
    if not question:
        return

    i = len(history) // 2
    theme = ANSWER_THEMES[i % len(ANSWER_THEMES)]
    with st.container(key=f'card_{theme}_wide_{i}'):
        st.markdown(you_html(question), unsafe_allow_html=True)
        with st.spinner('Digging through your listening history...'):
            try:
                data = send_chat_message(question, history)
            except Exception as exc:
                data = None
                error = str(exc)
        if data is None:
            st.error(f'Could not reach the Spotify-GPT backend: {error}')
            return
        answer = data['answer']
        trace = {
            'status': data.get('status', 'ok'),
            'route_used': data.get('route_used'),
            'tool_used': data.get('tool_used'),
            'sql_query': data.get('sql_query'),
        }
        show_answer(answer, trace)
    history.append({'role': 'user', 'content': question})
    history.append({'role': 'assistant', 'content': answer, 'trace': trace})

view = ss.get('view') or VIEW_STORY
st.markdown(f'<style>{BASE_CSS}\n{theme_css()}\n{page_css(current_theme(view), view)}</style>', unsafe_allow_html=True)

st.markdown('<div class="brand"><span class="brand-mark">S</span><span>spotify wrapped</span></div>',
            unsafe_allow_html=True)
with st.container(key='switch'):
    c1, c2 = st.columns(2)
    c1.button('Your Wrapped', key='sw_story', icon=':material/auto_awesome:', on_click=set_view, args=(VIEW_STORY,),
              type='primary' if view == VIEW_STORY else 'secondary')
    c2.button('Ask Wrapped', key='sw_ask', icon=':material/chat_bubble:', on_click=set_view, args=(VIEW_ASK,),
              type='primary' if view == VIEW_ASK else 'secondary')

overview = get_overview()
if view == VIEW_STORY:
    render_story(overview)
else:
    render_ask(overview)
