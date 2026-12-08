import streamlit as st
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "matchiq.db"

st.set_page_config(page_title="MatchIQ", page_icon="📊", layout="wide")

def db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            sport TEXT NOT NULL,
            event TEXT NOT NULL,
            market TEXT NOT NULL,
            selection TEXT NOT NULL,
            odds REAL,
            probability REAL,
            status TEXT NOT NULL DEFAULT 'Pending',
            notes TEXT
        )
    """)
    con.commit()
    return con

def load_predictions():
    with db() as con:
        return pd.read_sql_query("SELECT * FROM predictions ORDER BY id DESC", con)

st.title("📊 MatchIQ")
st.caption("GLOBAL SPORTS INTELLIGENCE · Football + Basketball")
st.info(
    "Foundation version: this dashboard records fixtures and predictions. "
    "Live data feeds and trained prediction models are not connected yet. "
    "No sample prediction is presented as a real recommendation."
)

tabs = st.tabs(["Overview", "Import fixtures", "Prediction tracker", "Performance", "Build status"])

with tabs[0]:
    predictions = load_predictions()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Predictions logged", len(predictions))
    c2.metric("Pending", int((predictions["status"] == "Pending").sum()) if not predictions.empty else 0)
    c3.metric("Wins", int((predictions["status"] == "Win").sum()) if not predictions.empty else 0)
    c4.metric("Losses", int((predictions["status"] == "Loss").sum()) if not predictions.empty else 0)
    st.subheader("Today's workspace")
    st.write("Use **Import fixtures** to load a fixture CSV, then use **Prediction tracker** to record a market and its odds.")
    st.write("The next development stage will connect verified football and basketball data sources.")

with tabs[1]:
    st.subheader("Import fixtures")
    st.write("Upload a CSV with these columns: `date`, `sport`, `competition`, `home_team`, `away_team`.")
    uploaded = st.file_uploader("Choose fixture CSV", type=["csv"])
    if uploaded:
        try:
            df = pd.read_csv(uploaded)
            required = {"date", "sport", "competition", "home_team", "away_team"}
            missing = required - set(df.columns)
            if missing:
                st.error("Missing columns: " + ", ".join(sorted(missing)))
            else:
                st.success(f"Loaded {len(df)} fixtures. Preview:")
                st.dataframe(df, use_container_width=True)
                st.caption("This preview does not imply the fixtures have been independently verified.")
        except Exception as e:
            st.error(f"Could not read CSV: {e}")

with tabs[2]:
    st.subheader("Record a prediction")
    with st.form("prediction_form"):
        sport = st.selectbox("Sport", ["Football", "Basketball"])
        event = st.text_input("Fixture / matchup", placeholder="Home Team vs Away Team")
        market = st.selectbox("Market", [
            "Over/Under Goals", "BTTS", "1X2", "Double Chance", "Asian Handicap",
            "Match Winner", "Point Spread", "Over/Under Points", "Team Total"
        ])
        selection = st.text_input("Selection", placeholder="e.g. Over 1.5 goals")
        col1, col2 = st.columns(2)
        odds = col1.number_input("Decimal odds (optional)", min_value=0.0, value=0.0, step=0.01)
        probability = col2.number_input("Model probability % (optional)", min_value=0.0, max_value=100.0, value=0.0, step=1.0)
        notes = st.text_area("Evidence / notes")
        submitted = st.form_submit_button("Save prediction")
        if submitted:
            if not event.strip() or not selection.strip():
                st.error("Enter the fixture and selection first.")
            else:
                with db() as con:
                    con.execute(
                        """INSERT INTO predictions
                        (created_at, sport, event, market, selection, odds, probability, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (datetime.now(timezone.utc).isoformat(), sport, event.strip(), market,
                         selection.strip(), odds or None, probability or None, notes.strip())
                    )
                st.success("Prediction record saved.")

    st.subheader("Update outcomes")
    records = load_predictions()
    if records.empty:
        st.write("No predictions recorded yet.")
    else:
        st.dataframe(records, use_container_width=True)
        ids = records["id"].tolist()
        selected_id = st.selectbox("Choose prediction ID", ids)
        new_status = st.selectbox("Outcome", ["Pending", "Win", "Loss", "Void"])
        if st.button("Update outcome"):
            with db() as con:
                con.execute("UPDATE predictions SET status=? WHERE id=?", (new_status, int(selected_id)))
            st.success("Outcome updated. Refresh the page to see the change.")

with tabs[3]:
    st.subheader("Performance review")
    records = load_predictions()
    settled = records[records["status"].isin(["Win", "Loss"])] if not records.empty else pd.DataFrame()
    if settled.empty:
        st.write("Performance metrics will appear after you record settled predictions.")
    else:
        wins = int((settled["status"] == "Win").sum())
        total = len(settled)
        st.metric("Settled prediction hit rate", f"{wins / total:.1%}", help="Descriptive historical hit rate, not a forecast.")
        st.caption("ROI and probability calibration will be added when we implement stake tracking and reliable model probabilities.")
        st.dataframe(settled, use_container_width=True)

with tabs[4]:
    st.subheader("Development status")
    stages = [
        ("Dashboard foundation", "Built"),
        ("Prediction and outcome log", "Built"),
        ("CSV fixture import", "Built"),
        ("Verified football data connection", "Next"),
        ("Basketball data connection", "Planned"),
        ("Statistical models and backtesting", "Planned"),
        ("Automatic market value ranking", "Planned"),
        ("Scheduled daily scanning", "Planned"),
    ]
    st.table(pd.DataFrame(stages, columns=["Component", "Status"]))
    st.warning("Do not use this starter version to place bets. It does not generate or validate betting predictions.")

# MATCHIQ: REAL FOOTBALL FIXTURE CONNECTION
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import date as current_date

st.divider()
st.subheader("⚽ Live Football Fixtures")

st.markdown(
    "Data provided by [SportStatsAPI](https://sportstatsapi.com/)"
)

if st.button("Fetch today's football fixtures"):
    api_key = st.secrets.get("SPORTSTATS_KEY", "")

    if not api_key:
        st.error("SPORTSTATS_KEY is missing from Streamlit Secrets.")
    else:
        try:
            today = current_date.today().isoformat()
            url = (
                "https://api.sportstatsapi.com/api/v1/"
                f"soccer/matches?date={today}&limit=100"
            )

            request = Request(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}"
                }
            )

            with urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))

            if not result.get("success"):
                st.error("The provider did not confirm a successful response.")
            else:
                matches = result.get("data", [])

                if matches:
                    rows = []

                    for match in matches:
                        rows.append({
                            "Competition": match.get("league_name", ""),
                            "Home Team": match.get("home_team", {}).get("name", ""),
                            "Away Team": match.get("away_team", {}).get("name", ""),
                            "Date": match.get("start_date", ""),
                            "Time": match.get("start_time", ""),
                            "Status": match.get("status", "")
                        })

                    st.success(f"Retrieved {len(rows)} real football fixtures.")
                    st.dataframe(pd.DataFrame(rows), use_container_width=True)
                else:
                    st.info("No football fixtures were returned for today.")

        except HTTPError as error:
            st.error(f"API HTTP error: {error.code}. Check your key and plan.")
        except URLError:
            st.error("Could not reach the sports data provider. Check your connection.")
        except Exception as error:
            st.error(f"Unexpected error: {error}")
# MATCHIQ: REAL FOOTBALL FIXTURE CONNECTION
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import date as current_date

st.divider()
st.subheader("⚽ Live Football Fixtures")

st.markdown(
    "Data provided by [SportStatsAPI](https://sportstatsapi.com/)"
)

if st.button("Fetch today's football fixtures", key="fetch_todays_football_fixtures"):
    api_key = st.secrets.get("SPORTSTATS_KEY", "")

    if not api_key:
        st.error("SPORTSTATS_KEY is missing from Streamlit Secrets.")
    else:
        try:
            today = current_date.today().isoformat()
            url = (
                "https://api.sportstatsapi.com/api/v1/"
                f"soccer/matches?date={today}&limit=100"
            )

            request = Request(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}"
                }
            )

            with urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))

            if not result.get("success"):
                st.error("The provider did not confirm a successful response.")
            else:
                matches = result.get("data", [])

                if matches:
                    rows = []

                    for match in matches:
                        rows.append({
                            "Competition": match.get("league_name", ""),
                            "Home Team": match.get("home_team", {}).get("name", ""),
                            "Away Team": match.get("away_team", {}).get("name", ""),
                            "Date": match.get("start_date", ""),
                            "Time": match.get("start_time", ""),
                            "Status": match.get("status", "")
                        })

                    st.success(f"Retrieved {len(rows)} real football fixtures.")
                    st.dataframe(pd.DataFrame(rows), use_container_width=True)
                else:
                    st.info("No football fixtures were returned for today.")

        except HTTPError as error:
            st.error(f"API HTTP error: {error.code}. Check your key and plan.")
        except URLError:
            st.error("Could not reach the sports data provider. Check your connection.")
        except Exception as error:
            st.error(f"Unexpected error: {error}")
