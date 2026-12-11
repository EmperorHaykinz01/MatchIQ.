import streamlit as st
import json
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

tabs = st.tabs([
    "Overview",
    "Import fixtures",
    "Prediction tracker",
    "Performance",
    "Build status",
    "Football Predictions"
])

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

with tabs[5]:
    import math
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError, URLError

    st.subheader("⚽ MatchIQ Football Prediction Engine")

    st.caption(
        "Experimental statistical model using SportStatsAPI "
        "fixtures and recent completed results."
    )

    st.info(
        "This first version calculates preliminary probabilities. "
        "It does not yet generate verified betting recommendations."
    )

    st.markdown(
        "Data provided by [SportStatsAPI](https://sportstatsapi.com/)"
    )

    if st.button(
        "Scan and analyse today's fixtures",
        key="matchiq_prediction_scan"
    ):
        api_key = st.secrets.get("SPORTSTATS_KEY", "")

        if not api_key:
            st.error("SPORTSTATS_KEY is missing from Streamlit Secrets.")

        else:
            try:
                nigeria_tz = ZoneInfo("Africa/Lagos")
                today = datetime.now(nigeria_tz).date()
                yesterday = today - timedelta(days=1)
                history_start = today - timedelta(days=30)

                base_url = "https://api.sportstatsapi.com/api/v1"

                def get_match_data(params):
                    query = urlencode(params)
                    request = Request(
                        f"{base_url}/soccer/matches?{query}",
                        headers={
                            "Authorization": f"Bearer {api_key}"
                        }
                    )

                    with urlopen(request, timeout=30) as response:
                        payload = json.loads(
                            response.read().decode("utf-8")
                        )

                    if not payload.get("success"):
                        raise ValueError(
                            "SportStatsAPI did not confirm a successful response."
                        )

                    return payload.get("data", [])

                with st.spinner("Scanning fixtures and recent results..."):

                    fixtures = get_match_data({
                        "date": today.isoformat(),
                        "limit": 100
                    })

                    history = get_match_data({
                        "date_from": history_start.isoformat(),
                        "date_to": today.isoformat(),
                        "status": "finished",
                        "limit": 100,
                        "order": "desc"
                    })

                st.success(
                    f"Retrieved {len(fixtures)} fixtures and "
                    f"{len(history)} recent match records."
                )

                team_history = {}

                with st.expander("Inspect historical API data"):
                    if history:
                        st.write("Fields returned by the API:")
                        st.write(list(history[0].keys()))

                        st.write("First historical match record:")
                        st.json(history[0])
                    else:
                        st.warning("No historical match records returned.")

                def add_team_result(name, scored, conceded):
                    if not name:
                        return

                    key = name.strip().lower()

                    if key not in team_history:
                        team_history[key] = []

                    if len(team_history[key]) < 8:
                        team_history[key].append(
                            (scored, conceded)
                        )

                excluded_statuses = [
                    "live", "in_play", "suspended",
                    "postponed", "cancelled", "abandoned",
                    "not_started", "scheduled"
                ]

                for match in history:
                    home = match.get("home_team") or {}
                    away = match.get("away_team") or {}

                    home_name = home.get("name", "")
                    away_name = away.get("name", "")

                    home_score = home.get("score")
                    away_score = away.get("score")

                    status = str(
                        match.get("status", "")
                    ).lower()

                    match_date = str(
                        match.get("start_date", "")
                    )[:10]

                    if any(s in status for s in excluded_statuses):
                        continue

                    if not match_date or match_date >= today.isoformat():
                        continue

                    if home_score is None or away_score is None:
                        continue

                    try:
                        hs = int(home_score)
                        aws = int(away_score)
                    except (TypeError, ValueError):
                        continue

                    add_team_result(home_name, hs, aws)
                    add_team_result(away_name, aws, hs)
               st.write("HISTORICAL DATA CHECK")
               st.write("Historical matches received:", len(history))
               st.write("Teams found:", len(team_history))

               st.write(
              "Teams with most historical records:",
              sorted(
              [(name, len(records)) for name, records in team_history.items()],
              key=lambda x: x[1],
              reverse=True
              )[:15]
               )
                def poisson_probability(lam, goals):
                    return (
                        math.exp(-lam)
                        * (lam ** goals)
                        / math.factorial(goals)
                    )

                def analyse_match(home_name, away_name):

                    home_data = team_history.get(
                        home_name.strip().lower(), []
                    )

                    away_data = team_history.get(
                        away_name.strip().lower(), []
                    )

                    home_count = len(home_data)
                    away_count = len(away_data)

                    if home_count < 4 or away_count < 4:
                        return {
                            "Home sample": home_count,
                            "Away sample": away_count,
                            "Over 1.5 %": "—",
                            "Over 2.5 %": "—",
                            "BTTS %": "—",
                            "Home win %": "—",
                            "Draw %": "—",
                            "Away win %": "—",
                            "Data quality": "Insufficient data",
                            "_rank": -1
                        }

                    home_scored = sum(
                        x[0] for x in home_data
                    ) / home_count

                    home_conceded = sum(
                        x[1] for x in home_data
                    ) / home_count

                    away_scored = sum(
                        x[0] for x in away_data
                    ) / away_count

                    away_conceded = sum(
                        x[1] for x in away_data
                    ) / away_count

                    expected_home = min(
                        4.5, max(
                            0.1,
                            (home_scored + away_conceded) / 2
                        )
                    )

                    expected_away = min(
                        4.5, max(
                            0.1,
                            (away_scored + home_conceded) / 2
                        )
                    )

                    home_probs = [
                        poisson_probability(expected_home, i)
                        for i in range(11)
                    ]

                    away_probs = [
                        poisson_probability(expected_away, i)
                        for i in range(11)
                    ]

                    over_15 = 1 - sum(
                        poisson_probability(
                            expected_home + expected_away, i
                        )
                        for i in range(2)
                    )

                    over_25 = 1 - sum(
                        poisson_probability(
                            expected_home + expected_away, i
                        )
                        for i in range(3)
                    )

                    btts = (
                        (1 - math.exp(-expected_home))
                        * (1 - math.exp(-expected_away))
                    )

                    home_win = sum(
                        home_probs[h] * away_probs[a]
                        for h in range(11)
                        for a in range(11)
                        if h > a
                    )

                    draw = sum(
                        home_probs[i] * away_probs[i]
                        for i in range(11)
                    )

                    away_win = max(
                        0, 1 - home_win - draw
                    )

                    def percent(value):
                        return f"{value * 100:.1f}%"

                    return {
                        "Home sample": home_count,
                        "Away sample": away_count,
                        "Over 1.5 %": percent(over_15),
                        "Over 2.5 %": percent(over_25),
                        "BTTS %": percent(btts),
                        "Home win %": percent(home_win),
                        "Draw %": percent(draw),
                        "Away win %": percent(away_win),
                        "Data quality": "Preliminary",
                        "_rank": over_15
                    }

                results = []

                for match in fixtures:
                    status = str(
                        match.get("status", "")
                    ).lower()

                    if any(s in status for s in [
                        "live", "in_play", "finished",
                        "suspended", "postponed",
                        "cancelled", "abandoned"
                    ]):
                        continue

                    home = match.get("home_team") or {}
                    away = match.get("away_team") or {}

                    home_name = home.get("name", "")
                    away_name = away.get("name", "")

                    if not home_name or not away_name:
                        continue

                    analysis = analyse_match(
                        home_name, away_name
                    )

                    results.append({
                        "Competition": match.get("league_name", ""),
                        "Fixture": f"{home_name} vs {away_name}",
                        **analysis
                    })

                if results:
                    result_df = pd.DataFrame(results)

                    result_df = result_df.sort_values(
                        "_rank",
                        ascending=False
                    ).drop(columns=["_rank"])

                    st.subheader("Today's analysis")

                    st.dataframe(
                        result_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    qualified = sum(
                        1 for r in results
                        if r["Data quality"] == "Preliminary"
                    )

                    st.metric(
                        "Fixtures with sufficient initial data",
                        qualified
                    )

                else:
                    st.warning(
                        "No upcoming fixtures were available for analysis."
                    )

                st.caption(
                    "The first model uses recent scoring averages "
                    "and independent Poisson estimates. It has not "
                    "yet been backtested or calibrated."
                )

            except HTTPError as error:
                st.error(
                    f"API HTTP error: {error.code}. "
                    "Check your plan and request allowance."
                )

            except URLError:
                st.error(
                    "Could not connect to SportStatsAPI. "
                    "Check your internet connection."
                )

            except Exception as error:
                st.error(
                    f"Prediction engine error: {error}"
                )


# MATCHIQ: REAL FOOTBALL FIXTURE CONNECTION
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime
from zoneinfo import ZoneInfo

NIGERIA_TZ = ZoneInfo("Africa/Lagos")

st.divider()
st.subheader("⚽ Live Football Fixtures")

st.markdown(
    "Data provided by [SportStatsAPI](https://sportstatsapi.com/)"
)

if st.button(
    "Fetch today's football fixtures",
    key="fetch_todays_football_fixtures"
):
    api_key = st.secrets.get("SPORTSTATS_KEY", "")

    if not api_key:
        st.error("SPORTSTATS_KEY is missing from Streamlit Secrets.")

    else:
        try:
            today = datetime.now(NIGERIA_TZ).date().isoformat()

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
                result = json.loads(
                    response.read().decode("utf-8")
                )

            if not result.get("success"):
                st.error(
                    "The provider did not confirm a successful response."
                )

            else:
                matches = result.get("data", [])

                if matches:
                    rows = []

                    for match in matches:
                        kickoff_utc = datetime.strptime(
                            f"{match.get('start_date', '')} {match.get('start_time', '')}",
                            "%Y-%m-%d %H:%M"
                        ).replace(tzinfo=timezone.utc)

                        kickoff_nigeria = kickoff_utc.astimezone(NIGERIA_TZ)

                        rows.append({
                            "Competition": match.get("league_name", ""),
                            "Home Team": match.get("home_team", {}).get("name", ""),
                            "Away Team": match.get("away_team", {}).get("name", ""),
                            "Nigeria Date": kickoff_nigeria.strftime("%Y-%m-%d"),
                            "Nigeria Time": kickoff_nigeria.strftime("%I:%M %p"),
                            "Status": match.get("status", ""),
                            "Status Code": match.get("status_code", "")
                        })
    
                        

                    st.success(
                        f"Retrieved {len(rows)} fixtures for {today} (Nigeria date)."
                    )

                    st.caption(
                        "Kickoff times are currently shown as supplied by "
                        "the API. We must verify the provider's timezone "
                        "before converting them."
                    )

                    st.dataframe(
                        pd.DataFrame(rows),
                        use_container_width=True
                    )

                else:
                    st.info(
                        f"No football fixtures returned for {today}."
                    )

        except HTTPError as error:
            st.error(
                f"API HTTP error: {error.code}. Check your key and plan."
            )

        except URLError:
            st.error(
                "Could not reach the sports data provider. Check your connection."
            )

        except Exception as error:
            st.error(f"Unexpected error: {error}")
