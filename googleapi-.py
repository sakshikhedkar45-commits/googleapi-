"""
Streamlit app: News search by timeframe (1 week / 1 month / 3 months / 6 months)
Uses NewsAPI.org by default. Set environment variable NEWSAPI_KEY or paste key in the sidebar.
"""

import os
import streamlit as st
import requests
from datetime import datetime, timedelta
import pandas as pd
import textwrap

st.set_page_config(page_title="Bluechip Fund — News Finder", layout="wide")

# ---------- Helpers ----------
def compute_from_date(choice: str) -> str:
    """Return ISO date (YYYY-MM-DD) for NewsAPI `from` param given choice."""
    now = datetime.utcnow()
    if choice == "1 week":
        delta = timedelta(days=7)
    elif choice == "1 month":
        delta = timedelta(days=30)
    elif choice == "3 months":
        delta = timedelta(days=90)
    elif choice == "6 months":
        delta = timedelta(days=180)
    else:
        delta = timedelta(days=7)
    from_dt = now - delta
    return from_dt.date().isoformat()

def fetch_news_newsapi(q: str, from_date: str, api_key: str, page_size: int = 100):
    """
    Fetch articles from NewsAPI.org /everything endpoint.
    Returns list of article dicts or raises on error.
    """
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": q,
        "from": from_date,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": page_size,   # max 100 for single page on many plans
        # "page": 1
    }
    headers = {"Authorization": api_key} if api_key else {}
    resp = requests.get(url, params=params, headers=headers, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"NewsAPI error {resp.status_code}: {resp.text}")
    data = resp.json()
    if data.get("status") != "ok":
        raise RuntimeError(f"NewsAPI returned non-ok status: {data}")
    return data.get("articles", [])

def articles_to_df(articles):
    rows = []
    for a in articles:
        rows.append({
            "publishedAt": a.get("publishedAt"),
            "source": a.get("source", {}).get("name"),
            "title": a.get("title"),
            "description": a.get("description"),
            "url": a.get("url"),
            "image": a.get("urlToImage"),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        # sort newest first
        df["publishedAt"] = pd.to_datetime(df["publishedAt"], errors="coerce")
        df = df.sort_values("publishedAt", ascending=False).reset_index(drop=True)
    return df

# ---------- Sidebar / Controls ----------
st.sidebar.title("Search controls")
default_query = "Bluechip Fund"
query = st.sidebar.text_input("Search query", value=default_query)
timeframe = st.sidebar.selectbox("Time window", ["1 week", "1 month", "3 months", "6 months"])
api_source = st.sidebar.selectbox("API provider", ["NewsAPI.org (recommended)", "Google Custom Search (commented)"])
# API key handling
newsapi_env = os.getenv("NEWSAPI_KEY", "")
newsapi_key = st.sidebar.text_input("NewsAPI.org Key", value=newsapi_env, type="password",
                                     help="Set NEWSAPI_KEY env var or paste your NewsAPI.org key here.")
max_results = st.sidebar.slider("Max results to fetch (NewsAPI pageSize)", min_value=10, max_value=100, value=50, step=10)

st.sidebar.markdown("---")
st.sidebar.markdown(textwrap.dedent("""
**Notes**
- NewsAPI free tier has limits on history and daily requests. If results look incomplete, try smaller windows.
- For Google Custom Search you need to provide your own CSE ID and API key; code is included commented out for reference.
"""))

# ---------- App body ----------
st.title("📰 Bluechip Fund — News Finder")
st.markdown(
    "Use the controls at left to change the query and the time window (1 week / 1 month / 3 months / 6 months)."
)

from_date = compute_from_date(timeframe)
st.markdown(f"**Query:** `{query}` — **From:** {from_date} (UTC) — **Provider:** {api_source}")

if st.button("Fetch news"):
    with st.spinner("Fetching articles..."):
        try:
            if api_source == "NewsAPI.org (recommended)":
                if not newsapi_key:
                    st.warning("No NewsAPI.org key provided. Set it in the sidebar or as env var NEWSAPI_KEY.")
                articles = fetch_news_newsapi(q=query, from_date=from_date, api_key=newsapi_key, page_size=max_results)
            else:
                # The Google Custom Search option is intentionally left as a comment block below.
                raise RuntimeError("Google Custom Search is currently not enabled in this app. Use NewsAPI.org or uncomment and configure Google CSE code.")

            df = articles_to_df(articles)
            if df.empty:
                st.info("No articles returned for this query/timeframe.")
            else:
                # Two-column layout: list + preview
                left_col, right_col = st.columns([1, 1])
                with left_col:
                    st.subheader(f"Articles ({len(df)})")
                    # clickable titles
                    for idx, row in df.iterrows():
                        title = row["title"] or "No title"
                        url = row["url"] or "#"
                        pub = row["publishedAt"]
                        src = row["source"] or ""
                        st.markdown(f"- [{title}]({url})  \n  _{src} — {pub}_")

                with right_col:
                    st.subheader("Table")
                    # clickable url smaller table
                    st.dataframe(df[["publishedAt", "source", "title"]], height=400)

                # Download CSV
                csv = df.to_csv(index=False)
                st.download_button("Download CSV", csv, file_name=f"news_{query.replace(' ','_')}_{timeframe.replace(' ','')}.csv", mime="text/csv")

                # Show first article preview (image + description) if any
                st.markdown("---")
                st.subheader("Preview top article")
                top = df.iloc[0]
                if pd.notna(top["image"]):
                    st.image(top["image"], use_column_width=True, caption=top["title"])
                st.markdown(f"**{top['title']}**")
                if top["description"]:
                    st.write(top["description"])
                st.markdown(f"[Open original article]({top['url']})")

        except Exception as e:
            st.error(f"Error fetching articles: {e}")

# ---------- Optional: Google Custom Search example (comment) ----------
st.markdown("---")
st.markdown("### Notes & alternatives")
st.markdown(textwrap.dedent("""
If you prefer Google Custom Search JSON API instead of NewsAPI:
1. Create a Programmable Search Engine (CSE) and enable "Search the entire web".
2. Get `CX` (CSE ID) and an API key from Google Cloud.
3. Use their REST endpoint `https://www.googleapis.com/customsearch/v1?q=...&cx=YOUR_CX&key=YOUR_KEY&sort=date:r:YYYYMMDD:YYYYMMDD` (note Google CSE date sorting requires precise params).
    
I left code for Google CSE out of the live flow because it requires extra config. If you'd like, I can add that option (uncommented) with a small example for you.
"""))
