
import streamlit as st
import requests
import csv
import io
import math
import pandas as pd
from datetime import date, timedelta
from collections import defaultdict

# ==========================================
# FOOTBALL PREDICTOR PRO v2.1
# ==========================================

st.set_page_config(
    page_title="Football Predictor Pro",
    page_icon="⚽",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background-color: #0b1220;
    color: white;
}
section[data-testid="stSidebar"] {
    background-color: #111c2d;
}
div[data-testid="stMetric"] {
    background-color: #17243a;
    border-radius: 12px;
    padding: 12px;
    border: 1px solid #29415f;
}
</style>
""", unsafe_allow_html=True)

st.title("⚽ FOOTBALL PREDICTOR PRO")
st.caption("Profesyonel Futbol Analiz Platformu")
st.divider()

# ==========================================
# VERİ KAYNAĞI
# ==========================================

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "oladeeayo/open-matchday/master/data/"
)

SEASON_CODE = "2627"

LEAGUES = {
    "İngiltere Premier Lig": "ENG_1_premier-league",
    "İspanya La Liga": "ESP_1_la-liga",
    "Şampiyonlar Ligi": "UEFA_1_champions-league",
    "İtalya Serie A": "ITA_1_serie-a",
    "Almanya Bundesliga": "GER_1_bundesliga",
    "Türkiye Süper Lig": "TUR_1_super-lig",
    "Fransa Ligue 1": "FRA_1_ligue-1"
}

# ==========================================
# CSV İNDİRME
# ==========================================

@st.cache_data(ttl=3600)
def download_csv(url):

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        reader = csv.DictReader(
            io.StringIO(response.text)
        )

        if not reader.fieldnames:
            return [], None

        return list(reader), None

    except requests.RequestException as error:
        return None, str(error)


@st.cache_data(ttl=3600)
def get_league_data(folder):

    base = BASE_URL + folder + "/"

    results, error1 = download_csv(
        base + "results_" + SEASON_CODE + ".csv"
    )

    fixtures, error2 = download_csv(
        base + "fixtures_" + SEASON_CODE + ".csv"
    )

    if error1 and error2:
        return None, None, error1

    return results or [], fixtures or [], None


# ==========================================
# TARİH VE SKOR
# ==========================================

def parse_date(value):

    if not value:
        return None

    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def get_score(match):

    try:
        home = match.get("ft_home")
        away = match.get("ft_away")

        if home in ("", None) or away in ("", None):
            return None, None

        return int(float(home)), int(float(away))

    except (ValueError, TypeError):
        return None, None


# ==========================================
# FİKSTÜR SİSTEMİ
# ==========================================

def get_matches(results, fixtures, start, end):

    unique = {}

    for match in results + fixtures:

        match_date = parse_date(match.get("date"))

        if match_date is None:
            continue

        if not start <= match_date <= end:
            continue

        home = match.get("home")
        away = match.get("away")

        if not home or not away:
            continue

        hg, ag = get_score(match)

        key = (
            match_date.isoformat(),
            home,
            away
        )

        unique[key] = {
            "date": match_date.isoformat(),
            "time": match.get("time", ""),
            "home": home,
            "away": away,
            "played": hg is not None and ag is not None,
            "home_goals": hg,
            "away_goals": ag
        }

    return sorted(
        unique.values(),
        key=lambda x: (x["date"], x["time"])
    )


# ==========================================
# GEÇMİŞ MAÇLAR
# ==========================================

def get_history(results, before_date):

    output = []

    for match in results:

        match_date = parse_date(match.get("date"))

        if match_date is None or match_date >= before_date:
            continue

        home = match.get("home")
        away = match.get("away")

        hg, ag = get_score(match)

        if not home or not away or hg is None:
            continue

        output.append({
            "date": match_date,
            "home": home,
            "away": away,
            "hg": hg,
            "ag": ag
        })

    return sorted(
        output,
        key=lambda x: x["date"],
        reverse=True
    )

# ==========================================
# TAKIM İSTATİSTİKLERİ
# ==========================================

def get_team_stats(
    team,
    results,
    before_date,
    venue=None,
    limit=5
):

    history = get_history(results, before_date)

    selected = []

    for match in history:

        if match["home"] != team and match["away"] != team:
            continue

        if venue == "home" and match["home"] != team:
            continue

        if venue == "away" and match["away"] != team:
            continue

        if match["home"] == team:
            scored = match["hg"]
            conceded = match["ag"]
        else:
            scored = match["ag"]
            conceded = match["hg"]

        if scored > conceded:
            result = "G"
            points = 3
        elif scored == conceded:
            result = "B"
            points = 1
        else:
            result = "M"
            points = 0

        selected.append({
            "scored": scored,
            "conceded": conceded,
            "result": result,
            "points": points
        })

    selected = selected[:limit]

    if len(selected) < 3:
        return None

    count = len(selected)

    return {
        "matches": count,
        "scored": sum(x["scored"] for x in selected) / count,
        "conceded": sum(x["conceded"] for x in selected) / count,
        "points": sum(x["points"] for x in selected),
        "wins": sum(x["result"] == "G" for x in selected),
        "draws": sum(x["result"] == "B" for x in selected),
        "losses": sum(x["result"] == "M" for x in selected),
        "form": [x["result"] for x in selected]
    }


# ==========================================
# POISSON TAHMİN MODELİ
# ==========================================

def poisson(mean, goals):

    return (
        math.exp(-mean)
        * mean ** goals
        / math.factorial(goals)
    )


def predict(home_xg, away_xg):

    scores = {}

    for h in range(11):
        for a in range(11):

            scores[(h, a)] = (
                poisson(home_xg, h)
                * poisson(away_xg, a)
            )

    total = sum(scores.values())

    if total <= 0:
        return None

    scores = {
        key: value / total
        for key, value in scores.items()
    }

    home = sum(
        p for (h, a), p in scores.items() if h > a
    )

    draw = sum(
        p for (h, a), p in scores.items() if h == a
    )

    away = sum(
        p for (h, a), p in scores.items() if h < a
    )

    over15 = sum(
        p for (h, a), p in scores.items() if h + a >= 2
    )

    over25 = sum(
        p for (h, a), p in scores.items() if h + a >= 3
    )

    over35 = sum(
        p for (h, a), p in scores.items() if h + a >= 4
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

    return {
        "home": home,
        "draw": draw,
        "away": away,
        "over15": over15,
        "over25": over25,
        "over35": over35,
        "btts": btts,
        "top": top
    }


# ==========================================
# ELO TAKIM GÜCÜ
# ==========================================

def calculate_elo(results, before_date):

    history = get_history(results, before_date)

    ratings = defaultdict(lambda: 1500.0)

    for match in reversed(history):

        home = match["home"]
        away = match["away"]

        home_rating = ratings[home] + 60
        away_rating = ratings[away]

        expected = 1 / (
            1 + 10 ** ((away_rating - home_rating) / 400)
        )

        if match["hg"] > match["ag"]:
            actual = 1
        elif match["hg"] == match["ag"]:
            actual = 0.5
        else:
            actual = 0

        change = 20 * (actual - expected)

        ratings[home] += change
        ratings[away] -= change

    return ratings


# ==========================================
# İLK YARI TAHMİNİ
# ==========================================

def predict_first_half(home_xg, away_xg):

    return predict(
        home_xg * 0.45,
        away_xg * 0.45
    )

# ==========================================
# AYARLAR MENÜSÜ
# ==========================================

st.sidebar.title("⚙️ AYARLAR")

league_name = st.sidebar.selectbox(
    "Lig Seçimi",
    list(LEAGUES.keys())
)

today = date.today()

start_date = st.sidebar.date_input(
    "Başlangıç Tarihi",
    value=today
)

end_date = st.sidebar.date_input(
    "Bitiş Tarihi",
    value=today + timedelta(days=7)
)

if st.sidebar.button(
    "🔄 VERİLERİ YÜKLE",
    type="primary",
    use_container_width=True
):

    if end_date < start_date:

        st.sidebar.error("Tarih aralığı hatalı.")

    else:

        with st.spinner("Futbol verileri yükleniyor..."):

            results, fixtures, error = get_league_data(
                LEAGUES[league_name]
            )

        if error:

            st.sidebar.error(error)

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

            st.sidebar.success(
                str(len(matches)) + " maç yüklendi."
            )


# ==========================================
# VERİLER
# ==========================================

results = st.session_state.get("results", [])
matches = st.session_state.get("matches", [])

if st.session_state.get("selected_league") != league_name:
    results = []
    matches = []


# ==========================================
# SEKME MENÜSÜ
# ==========================================

tab1, tab2, tab3 = st.tabs([
    "📅 FİKSTÜRLER",
    "🎯 MAÇ ANALİZİ",
    "📊 TAKIM GÜÇLERİ"
])


# ==========================================
# FİKSTÜRLER
# ==========================================

with tab1:

    st.header("📅 MAÇ FİKSTÜRLERİ")

    if not matches:

        st.info("Önce sol menüden verileri yükleyin.")

    else:

        st.success(str(len(matches)) + " maç bulundu.")

        for match in matches:

            with st.expander(
                match["home"] + " - " + match["away"]
            ):

                st.write("Tarih:", match["date"])
                st.write("Saat:", match["time"] or "Belirtilmemiş")

                if match["played"]:

                    st.success(
                        "Sonuç: "
                        + str(match["home_goals"])
                        + " - "
                        + str(match["away_goals"])
                    )

                else:

                    st.info("Henüz oynanmadı.")


# ==========================================
# MAÇ ANALİZİ
# ==========================================

with tab2:

    st.header("🎯 GELİŞMİŞ MAÇ ANALİZİ")

    upcoming = [
        i for i, match in enumerate(matches)
        if not match["played"]
    ]

    if not upcoming:

        st.warning(
            "Önce yaklaşan maçların fikstürünü yükleyin."
        )

    else:

        selected = st.selectbox(
            "Analiz edilecek maçı seçin",
            upcoming,
            format_func=lambda i: (
                matches[i]["home"]
                + " - "
                + matches[i]["away"]
            )
        )

        match = matches[selected]

        if st.button(
            "⚽ MAÇI ANALİZ ET",
            type="primary",
            use_container_width=True
        ):

            home_team = match["home"]
            away_team = match["away"]

            match_date = date.fromisoformat(match["date"])

            with st.spinner("Takımlar analiz ediliyor..."):

                home_stats = get_team_stats(
                    home_team, results, match_date, "home", 5
                )

                away_stats = get_team_stats(
                    away_team, results, match_date, "away", 5
                )

                home_general = get_team_stats(
                    home_team, results, match_date, None, 10
                )

                away_general = get_team_stats(
                    away_team, results, match_date, None, 10
                )

            if any(x is None for x in [
                home_stats,
                away_stats,
                home_general,
                away_general
            ]):

                st.error(
                    "Yeterli geçmiş maç verisi bulunamadı."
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

                prediction = predict(home_xg, away_xg)

                first_half = predict_first_half(
                    home_xg, away_xg
                )

                elo = calculate_elo(results, match_date)

                st.success("Analiz tamamlandı!")

                st.subheader(
                    home_team + " - " + away_team
                )

                st.divider()
                st.subheader("⚽ BEKLENEN GOL (xG)")

                c1, c2 = st.columns(2)

                c1.metric(home_team, f"{home_xg:.2f}")
                c2.metric(away_team, f"{away_xg:.2f}")

                st.divider()
                st.subheader("🏆 MAÇ SONUCU")

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "MS 1",
                    f'%{prediction["home"]*100:.1f}'
                )

                c2.metric(
                    "MS X",
                    f'%{prediction["draw"]*100:.1f}'
                )

                c3.metric(
                    "MS 2",
                    f'%{prediction["away"]*100:.1f}'
                )

                st.divider()
                st.subheader("🥅 ALT / ÜST")

                for label, key in [
                    ("1.5", "over15"),
                    ("2.5", "over25"),
                    ("3.5", "over35")
                ]:

                    c1, c2 = st.columns(2)

                    c1.metric(
                        label + " ÜST",
                        f'%{prediction[key]*100:.1f}'
                    )

                    c2.metric(
                        label + " ALT",
                        f'%{(1-prediction[key])*100:.1f}'
                    )

                st.divider()
                st.subheader("🤝 KARŞILIKLI GOL")

                c1, c2 = st.columns(2)

                c1.metric(
                    "KG VAR",
                    f'%{prediction["btts"]*100:.1f}'
                )

                c2.metric(
                    "KG YOK",
                    f'%{(1-prediction["btts"])*100:.1f}'
                )

                st.divider()
                st.subheader("⏱️ İLK YARI")

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "İY 1",
                    f'%{first_half["home"]*100:.1f}'
                )

                c2.metric(
                    "İY X",
                    f'%{first_half["draw"]*100:.1f}'
                )

                c3.metric(
                    "İY 2",
                    f'%{first_half["away"]*100:.1f}'
                )

                st.caption(
                    "İlk yarı tahmini yaklaşık %45 gol dağılımı "
                    "varsayımı kullanır; gerçek ilk yarı verisi değildir."
                )

                st.divider()
                st.subheader("📈 SON MAÇ PERFORMANSI")

                c1, c2 = st.columns(2)

                with c1:

                    st.markdown("**" + home_team + "**")

                    st.metric(
                        "Son 5 maç puanı",
                        home_stats["points"]
                    )

                    st.metric(
                        "Son 10 maç puanı",
                        home_general["points"]
                    )

                    st.write(
                        "Form:",
                        " - ".join(home_stats["form"])
                    )

                with c2:

                    st.markdown("**" + away_team + "**")

                    st.metric(
                        "Son 5 maç puanı",
                        away_stats["points"]
                    )

                    st.metric(
                        "Son 10 maç puanı",
                        away_general["points"]
                    )

                    st.write(
                        "Form:",
                        " - ".join(away_stats["form"])
                    )

                st.divider()
                st.subheader("🏅 ELO TAKIM GÜCÜ")

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team,
                    f'{elo[home_team]:.0f}'
                )

                c2.metric(
                    away_team,
                    f'{elo[away_team]:.0f}'
                )

                st.divider()
                st.subheader("🎯 EN OLASI 5 SKOR")

                for (h, a), probability in prediction["top"]:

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
                        f"Olasılık: %{probability*100:.2f}"
                    )

                st.info(
                    "Tahminler istatistiksel olasılıklardır. "
                    "Kesin sonuç garantisi vermez."
                )


# ==========================================
# TAKIM GÜÇLERİ
# ==========================================

with tab3:

    st.header("📊 TAKIM GÜÇ SIRALAMASI")

    if not results:

        st.info("Önce lig verilerini yükleyin.")

    else:

        elo = calculate_elo(
            results,
            date.today() + timedelta(days=1)
        )

        ranking = sorted(
            elo.items(),
            key=lambda x: x[1],
            reverse=True
        )

        df = pd.DataFrame(
            ranking,
            columns=["Takım", "ELO Puanı"]
        )

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.bar_chart(
            df.set_index("Takım")
        )


# ==========================================
# ALT BİLGİ
# ==========================================

st.divider()

st.caption(
    "FOOTBALL PREDICTOR PRO v2.1 | TÜRKÇE SÜRÜM"
)
