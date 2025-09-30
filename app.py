# app.py
import os
import pickle
import textwrap
import requests
import streamlit as st
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ─────────────────────────────────────────────────────────────
# Brand
# ─────────────────────────────────────────────────────────────
BRAND_NAME = "OCEAN OF FIRE"  # page/app title

# ─────────────────────────────────────────────────────────────
# Page config (no sidebar used)
# ─────────────────────────────────────────────────────────────
st.set_page_config(page_title=BRAND_NAME, layout="wide")

# ─────────────────────────────────────────────────────────────
# Constants / Defaults
# ─────────────────────────────────────────────────────────────
RECS_N = 14          # how many similar titles to show
COLS_PER_ROW = 4     # cards per row
COUNTRY = "IN"       # OTT region for watch-link

TMDB_BASE = "https://api.themoviedb.org/3"
IMG_BASE  = "https://image.tmdb.org/t/p/w500"

# ─────────────────────────────────────────────────────────────
# Load TMDb API key
# ─────────────────────────────────────────────────────────────
load_dotenv()
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
if not TMDB_API_KEY:
    st.error(
        "TMDB_API_KEY not found.\n\n"
        "Create a file named **.env** next to app.py with:\n"
        "`TMDB_API_KEY=your_v3_key_here` (no spaces around `=`), then rerun."
    )
    st.stop()

# ─────────────────────────────────────────────────────────────
# Resilient HTTP session
# ─────────────────────────────────────────────────────────────
def make_session():
    s = requests.Session()
    retry = Retry(
        total=3, connect=3, read=3,
        backoff_factor=0.6,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update({"User-Agent": f"{BRAND_NAME}/1.0 (+streamlit)"})
    return s

SESSION = make_session()

# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────
def short(s: str, n: int) -> str:
    s = (s or "").strip()
    return s if len(s) <= n else textwrap.shorten(s, width=n, placeholder="…")

@st.cache_data(show_spinner=False)
def tmdb_details(movie_id: int, country_code: str = COUNTRY) -> dict:
    """
    Live fetch from TMDb (title, poster, overview, rating, year, tmdb page, watch link).
    """
    out = {
        "title": "",
        "poster": None,
        "overview": "",
        "rating": None,
        "year": "",
        "tmdb_page": f"https://www.themoviedb.org/movie/{movie_id}",
        "watch_link": None,
    }

    try:
        r = SESSION.get(
            f"{TMDB_BASE}/movie/{movie_id}",
            params={"api_key": TMDB_API_KEY, "language": "en-US"},
            timeout=12,
        )
        if r.ok:
            data = r.json()
            out["title"] = data.get("title") or ""
            pp = data.get("poster_path")
            out["poster"] = f"{IMG_BASE}{pp}" if pp else None
            out["overview"] = data.get("overview") or ""
            out["rating"] = data.get("vote_average")
            if data.get("release_date"):
                out["year"] = data["release_date"][:4]
    except requests.RequestException:
        pass

    # providers landing page (OTT)
    try:
        r = SESSION.get(
            f"{TMDB_BASE}/movie/{movie_id}/watch/providers",
            params={"api_key": TMDB_API_KEY},
            timeout=12,
        )
        if r.ok:
            res = r.json().get("results", {})
            blob = res.get(country_code.upper())
            if blob and blob.get("link"):
                out["watch_link"] = blob["link"]
    except requests.RequestException:
        pass

    return out

def top_k_similar(idx: int, k: int):
    ranked = sorted(enumerate(similarity[idx]), key=lambda x: x[1], reverse=True)
    out = []
    for j, _ in ranked:
        if j == idx:
            continue
        out.append(j)
        if len(out) >= k:
            break
    return out

# ─────────────────────────────────────────────────────────────
# Load model pickles
# ─────────────────────────────────────────────────────────────
ROOT = os.path.dirname(os.path.abspath(__file__))
movie_path = os.path.join(ROOT, "model", "movies.pkl")
sim_path   = os.path.join(ROOT, "model", "similarity.pkl")

with open(movie_path, "rb") as f:
    movies = pickle.load(f)
with open(sim_path, "rb") as f:
    similarity = pickle.load(f)

if not {"movie_id", "title"}.issubset(movies.columns):
    st.error("❌ `movies.pkl` must contain 'movie_id' and 'title' columns.")
    st.stop()

# ─────────────────────────────────────────────────────────────
# Styles (brand bar + hero + buttons + cards)
# ─────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <style>
      .block-container {{ padding-top: 0.8rem; }}

      /* Brand sticky bar (kept) */
      .brand-bar {{
        position: sticky; top: 0; z-index: 50;
        background: linear-gradient(90deg, #0b1020, #0f172a);
        padding: 12px 16px; margin: 0 0 16px 0; border-radius: 12px;
        border: 1px solid rgba(255,255,255,0.06);
      }}
      .brand-title {{
        font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase;
        color: #e5e7eb; margin: 0; font-size: 18px;
      }}

      /* Optional gradient display title */
      .brand-h1 {{
        font-size: 42px; font-weight: 900; margin: 4px 0 12px 0;
        background: linear-gradient(90deg,#c084fc,#22d3ee,#60a5fa);
        -webkit-background-clip: text; background-clip: text; color: transparent;
        letter-spacing: .02em;
      }}

      /* Hero */
      .hero {{
        border-radius: 16px;
        padding: 24px;
        background: linear-gradient(135deg, #0f172a 0%, #1f2937 60%);
        color: #fff;
      }}
      .hero h1 {{ margin: 0 0 8px 0; font-size: 34px; line-height: 1.15; }}
      .hero p.meta {{ opacity: .85; margin: 0 0 14px 0; }}
      .hero .overview {{ line-height: 1.55; opacity: .95; }}

      .btn-row {{ margin-top: 14px; }}
      .btn-watch {{
        display:inline-flex; align-items:center; gap:.5rem;
        padding: 10px 16px; border-radius: 9999px;
        background: linear-gradient(135deg,#f97316 0%, #ef4444 100%);
        color:#fff; text-decoration:none; font-weight:700;
        box-shadow: 0 6px 16px rgba(239,68,68,.35);
        transition: transform .05s ease, filter .2s ease, box-shadow .2s ease;
      }}
      .btn-watch:hover {{ filter:brightness(1.07); box-shadow: 0 8px 20px rgba(239,68,68,.45); }}
      .btn-watch:active {{ transform: translateY(1px); }}
      .btn-play {{
        width: 0; height: 0; border-top: 7px solid transparent; border-bottom: 7px solid transparent;
        border-left: 12px solid white;
      }}

      /* Cards */
      .card-title {{ font-weight: 700; margin: .25rem 0 .1rem 0; }}
      .card-meta {{ color:#9ca3af; font-size:.9rem; margin-bottom:.35rem; }}
    </style>

    <div class="brand-bar"><div class="brand-title">{BRAND_NAME}</div></div>
    """,
    unsafe_allow_html=True,
)

# Also render a native Streamlit H1 so the title is ALWAYS visible/readable
st.title(BRAND_NAME)
st.caption("Search, preview, and watch. Powered by TMDb.")

# (Optional) show the gradient title as well
# st.markdown(f'<div class="brand-h1">{BRAND_NAME}</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# UI – ONE control (select with built-in search)
# ─────────────────────────────────────────────────────────────
selected_title = st.selectbox(
    "Search or pick a movie",
    movies["title"].tolist(),
    index=0,
    help="Start typing to filter, then pick a title",
)

# ─────────────────────────────────────────────────────────────
# Build hero section
# ─────────────────────────────────────────────────────────────
try:
    idx = movies[movies["title"] == selected_title].index[0]
except IndexError:
    st.warning("Selected movie not found.")
    st.stop()

movie_id = int(movies.iloc[idx].movie_id)
hero = tmdb_details(movie_id, country_code=COUNTRY)

c1, c2 = st.columns([1, 2], gap="large")

with c1:
    if hero["poster"]:
        st.image(hero["poster"], use_container_width=True)

with c2:
    title_line = hero["title"] or selected_title
    year = f" ({hero['year']})" if hero["year"] else ""
    rating_html = f"⭐ {hero['rating']:.1f}" if hero["rating"] is not None else ""
    tmdb_html = (
        f'<a href="{hero["tmdb_page"]}" target="_blank" style="color:#93c5fd;text-decoration:none;">TMDb</a>'
        if hero["tmdb_page"] else ""
    )
    meta_join = " • ".join([x for x in [rating_html, tmdb_html] if x])

    # Always show a button: prefer country watch page, otherwise TMDb movie page
    hero_link = hero["watch_link"] or hero["tmdb_page"]
    hero_label = "Watch now" if hero["watch_link"] else "More info / Watch"
    watch_btn_html = (
        f'<div class="btn-row"><a class="btn-watch" href="{hero_link}" target="_blank">'
        f'<span class="btn-play"></span>{hero_label}</a></div>'
    ) if hero_link else ""

    hero_html = f"""
    <div class="hero">
      <h1>{title_line}{year}</h1>
      <p class="meta">{meta_join}</p>
      <div class="overview">{short(hero.get("overview",""), 600)}</div>
      {watch_btn_html}
    </div>
    """
    st.markdown(hero_html, unsafe_allow_html=True)

st.markdown("#### Similar titles")

# ─────────────────────────────────────────────────────────────
# Recommendations grid (button always visible; falls back to TMDb)
# ─────────────────────────────────────────────────────────────
sim_indices = top_k_similar(idx, RECS_N)
cards = []
for j in sim_indices:
    row = movies.iloc[j]
    det = tmdb_details(int(row.movie_id), country_code=COUNTRY)
    cards.append(det)

rows = (len(cards) + COLS_PER_ROW - 1) // COLS_PER_ROW
for r in range(rows):
    cols = st.columns(COLS_PER_ROW)
    for c in range(COLS_PER_ROW):
        i = r * COLS_PER_ROW + c
        if i >= len(cards):
            break
        item = cards[i]
        with cols[c]:
            if item["poster"]:
                st.image(item["poster"], use_container_width=True)

            # Title + YEAR on each card
            title_with_year = f'{item["title"]}{" ("+item["year"]+")" if item.get("year") else ""}'
            st.markdown(f'<div class="card-title">{title_with_year}</div>', unsafe_allow_html=True)

            if item["rating"] is not None:
                st.markdown(f'<div class="card-meta">⭐ {item["rating"]:.1f}</div>', unsafe_allow_html=True)

            st.write(short(item.get("overview", ""), 280))

            link = item["watch_link"] or item["tmdb_page"]
            label = "Watch options" if item["watch_link"] else "More info / Watch"
            if link:
                st.markdown(
                    f'<a class="btn-watch" href="{link}" target="_blank">'
                    f'<span class="btn-play"></span>{label}</a>',
                    unsafe_allow_html=True,
                )
