
import streamlit as st
import requests
import csv
import io
import math
from datetime import date, timedelta

# =====================================
# FOOTBALL PREDICTOR PRO
# FREE EDITION
# =====================================

st.set_page_config(
    page_title="Football Predictor Pro",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL PREDICTOR PRO")
st.caption("Football Analysis & Prediction Dashboard")

# =====================================
# DATA SOURCE
# =====================================

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "oladeeayo/open-matchday/master/data/"
)

SEASON_CODE = "2627"

LEAGUES = {
    "Premier League": "ENG_1_premier-league",
    "La Liga": "ESP_1_la-liga",
    "Champions League": "UEFA_1_champions-league",
    "Serie A": "ITA_1_serie-a",
    "Bundesliga": "GER_1_bundesliga",
    "Turkish Super Lig": "TUR_1_super-lig",
    "Ligue 1": "FRA_1_ligue-1"
}

# =====================================
# CSV DOWNLOAD
# =====================================

@st.cache_data(ttl=3600)
def download_csv(url):

    try:
        response = requests.get(
            url,
            timeout=30
        )

        response.raise_for_status()

        reader = csv.DictReader(
            io.StringIO(response.text)
        )

        if not reader.fieldnames:
            return None, "CSV dosyası boş."

        return list(reader), None

    except requests.RequestException as error:
        return None, str(error)


def get_league_data(league_folder):

    folder = BASE_URL + league_folder + "/"

    results_url = (
        folder + "results_" + SEASON_CODE + ".csv"
    )

    fixtures_url = (
        folder + "fixtures_" + SEASON_CODE + ".csv"
    )

    results, error1 = download_csv(results_url)
    fixtures, error2 = download_csv(fixtures_url)

    if error1 and error2:
        return None, None, (
            "Veri dosyaları alınamadı. "
            "Kaynakta dosya bulunmuyor olabilir. "
            + error1
        )

    return results or [], fixtures or [], None


# =====================================
# CSV HELPERS
# =====================================

def parse_date(value):

    if not value:
        return None

    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def get_score(match):

    home = match.get("ft_home")
    away = match.get("ft_away")

    if home in (None, "") or away in (None, ""):
        return None, None

    try:
        return int(float(home)), int(float(away))
    except (ValueError, TypeError):
        return None, None


# =====================================
# FIXTURES
# =====================================

def get_matches(results, fixtures, start_date, end_date):

    matches = []

    for match in results + fixtures:

        match_date = parse_date(match.get("date"))

        if match_date is None:
            continue

        if not start_date <= match_date <= end_date:
            continue

        home = match.get("home")
        away = match.get("away")

        if not home or not away:
            continue

        hg, ag = get_score(match)

        matches.append({
            "date": match_date.isoformat(),
            "time": match.get("time", ""),
            "home": home,
            "away": away,
            "played": hg is not None and ag is not None,
            "home_goals": hg,
            "away_goals": ag
        })

    unique = {}

    for match in matches:

        key = (
            match["date"],
            match["home"],
            match["away"]
        )

        unique[key] = match

    output = list(unique.values())

    output.sort(
        key=lambda x: (x["date"], x["time"])
    )

    return output


# =====================================
# TEAM STATISTICS
# =====================================

def get_team_stats(team, results, before_date):

    team_matches = []

    for match in results:

        match_date = parse_date(match.get("date"))

        if match_date is None or match_date >= before_date:
            continue

        if (
            match.get("home") != team
            and match.get("away") != team
        ):
            continue

        hg, ag = get_score(match)

        if hg is None:
            continue

        team_matches.append({
            "date": match_date,
            "home": match["home"],
            "away": match["away"],
            "hg": hg,
            "ag": ag
        })

    team_matches.sort(
        key=lambda x: x["date"],
        reverse=True
    )

    last_matches = team_matches[:5]

    if len(last_matches) < 3:
        return None

    scored = 0
    conceded = 0

    for match in last_matches:

        if match["home"] == team:
            scored += match["hg"]
            conceded += match["ag"]
        else:
            scored += match["ag"]
            conceded += match["hg"]

    count = len(last_matches)

    return {
        "matches": count,
        "scored": scored / count,
        "conceded": conceded / count
    }


# =====================================
# POISSON MODEL
# =====================================

def poisson(mean, goals):

    return (
        math.exp(-mean)
        * mean ** goals
        / math.factorial(goals)
    )


def predict(home_xg, away_xg):

    scores = {}

    for h in range(9):
        for a in range(9):

            probability = (
                poisson(home_xg, h)
                * poisson(away_xg, a)
            )

            scores[(h, a)] = probability

    total = sum(scores.values())

    scores = {
        key: value / total
        for key, value in scores.items()
    }

    home = sum(
        p for (h, a), p in scores.items()
        if h > a
    )

    draw = sum(
        p for (h, a), p in scores.items()
        if h == a
    )

    away = sum(
        p for (h, a), p in scores.items()
        if h < a
    )

    over = sum(
        p for (h, a), p in scores.items()
        if h + a >= 3
    )

    btts = sum(
        p for (h, a), p in scores.items()
        if h > 0 and a > 0
    )

    top = sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]

    return home, draw, away, over, btts, top


# =====================================
# SIDEBAR
# =====================================

st.sidebar.title("⚙️ SETTINGS")

league_name = st.sidebar.selectbox(
    "Select League",
    list(LEAGUES.keys())
)

today = date.today()

start_date = st.sidebar.date_input(
    "Start Date",
    value=today
)

end_date = st.sidebar.date_input(
    "End Date",
    value=today + timedelta(days=7)
)

st.sidebar.info(
    "Data season: 2026/2027"
)

st.sidebar.caption(
    "Free CSV data source"
)


# =====================================
# TABS
# =====================================

tab1, tab2, tab3 = st.tabs([
    "📅 Fixtures",
    "🎯 Predictions",
    "📊 System"
])


# =====================================
# FIXTURE TAB
# =====================================

with tab1:

    st.header("📅 Automatic Fixtures")

    if end_date < start_date:

        st.error("Invalid date range.")

    elif st.button(
        "🔄 GET FIXTURES",
        type="primary"
    ):

        with st.spinner("Downloading football data..."):

            results, fixtures, error = get_league_data(
                LEAGUES[league_name]
            )

        if error:

            st.error(error)

            st.session_state.pop("results", None)
            st.session_state.pop("matches", None)

        else:

            matches = get_matches(
                results,
                fixtures,
                start_date,
                end_date
            )

            st.session_state["results"] = results
            st.session_state["matches"] = matches
            st.session_state["selected_league"] = league_name

            st.success(
                str(len(matches)) + " matches found."
            )

            if not matches:
                st.info(
                    "No matches found in this date range."
                )

    matches = st.session_state.get("matches", [])

    if (
        matches
        and st.session_state.get("selected_league") == league_name
    ):

        for match in matches:

            with st.expander(
                match["home"] + " - " + match["away"]
            ):

                st.write("Date:", match["date"])
                st.write("Time:", match["time"])

                if match["played"]:

                    st.success(
                        "Finished: "
                        + str(match["home_goals"])
                        + " - "
                        + str(match["away_goals"])
                    )

                else:

                    st.info("Not started")


# =====================================
# PREDICTION TAB
# =====================================

with tab2:

    st.header("🎯 Automatic Match Analysis")

    matches = st.session_state.get("matches", [])

    results = st.session_state.get("results", [])

    if (
        st.session_state.get("selected_league") != league_name
    ):
        matches = []
        results = []

    upcoming = [
        i for i, match in enumerate(matches)
        if not match["played"]
    ]

    if not upcoming:

        st.warning(
            "First load fixtures containing upcoming matches."
        )

    else:

        selected = st.selectbox(
            "Select match",
            upcoming,
            format_func=lambda i: (
                matches[i]["home"]
                + " - "
                + matches[i]["away"]
            )
        )

        match = matches[selected]

        if st.button(
            "⚽ ANALYZE MATCH",
            type="primary",
            use_container_width=True
        ):

            home_team = match["home"]
            away_team = match["away"]

            match_date = date.fromisoformat(
                match["date"]
            )

            with st.spinner("Analyzing recent matches..."):

                home_stats = get_team_stats(
                    home_team,
                    results,
                    match_date
                )

                away_stats = get_team_stats(
                    away_team,
                    results,
                    match_date
                )

            if home_stats is None or away_stats is None:

                st.error(
                    "Not enough historical match data. "
                    "At least three previous matches are required."
                )

            else:

                home_xg = max(
                    0.05,
                    (
                        home_stats["scored"]
                        + away_stats["conceded"]
                    ) / 2
                )

                away_xg = max(
                    0.05,
                    (
                        away_stats["scored"]
                        + home_stats["conceded"]
                    ) / 2
                )

                home, draw, away, over, btts, top = predict(
                    home_xg,
                    away_xg
                )

                st.success("Analysis complete!")

                st.subheader(
                    home_team + " - " + away_team
                )

                st.subheader("📊 Team Statistics")

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " matches",
                    home_stats["matches"]
                )

                c2.metric(
                    away_team + " matches",
                    away_stats["matches"]
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " scored",
                    f'{home_stats["scored"]:.2f}'
                )

                c2.metric(
                    away_team + " scored",
                    f'{away_stats["scored"]:.2f}'
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " conceded",
                    f'{home_stats["conceded"]:.2f}'
                )

                c2.metric(
                    away_team + " conceded",
                    f'{away_stats["conceded"]:.2f}'
                )

                st.subheader("⚽ Expected Goals")

                c1, c2 = st.columns(2)

                c1.metric(home_team, f"{home_xg:.2f}")
                c2.metric(away_team, f"{away_xg:.2f}")

                st.subheader("🏆 1X2")

                c1, c2, c3 = st.columns(3)

                c1.metric("Home Win", f"%{home*100:.1f}")
                c2.metric("Draw", f"%{draw*100:.1f}")
                c3.metric("Away Win", f"%{away*100:.1f}")

                st.subheader("🥅 Over / Under 2.5")

                c1, c2 = st.columns(2)

                c1.metric("Over 2.5", f"%{over*100:.1f}")
                c2.metric("Under 2.5", f"%{(1-over)*100:.1f}")

                st.subheader("🤝 Both Teams To Score")

                c1, c2 = st.columns(2)

                c1.metric("BTTS Yes", f"%{btts*100:.1f}")
                c2.metric("BTTS No", f"%{(1-btts)*100:.1f}")

                st.subheader("🎯 Top 5 Correct Scores")

                for (h, a), probability in top:

                    st.write(
                        home_team
                        + " "
                        + str(h)
                        + " - "
                        + str(a)
                        + " "
                        + away_team
                    )

                    st.caption(
                        f"Probability: %{probability*100:.2f}"
                    )

                st.info(
                    "Predictions are statistical estimates, "
                    "not guaranteed results."
                )


# =====================================
# SYSTEM TAB
# =====================================

with tab3:

    st.header("📊 Football Predictor Pro")

    st.subheader("Supported Leagues")

    for league in LEAGUES:
        st.write("⚽", league)

    st.divider()

    st.subheader("Features")

    st.write("""
    - Automatic fixtures
    - Historical match statistics
    - Last 5 matches
    - 1X2 predictions
    - Correct score probabilities
    - Over / Under 2.5
    - BTTS
    - Poisson prediction model
    """)

    st.divider()

    st.caption(
        "Football Predictor Pro | Free Edition"
    )
