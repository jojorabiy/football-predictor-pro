
import streamlit as st
import requests
import math
import pandas as pd
from datetime import date, timedelta

st.set_page_config(
    page_title="Football Predictor Pro",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL PREDICTOR PRO")
st.caption("Akıllı Futbol Analiz ve Tahmin Platformu")

# API KEY
try:
    API_KEY = st.secrets["API_FOOTBALL_KEY"]
except Exception:
    API_KEY = ""

BASE_URL = "https://v3.football.api-sports.io"

LEAGUES = {
    "Premier League": 39,
    "La Liga": 140,
    "Champions League": 2,
    "Serie A": 135,
    "Bundesliga": 78,
    "Türkiye Süper Lig": 203,
    "Ligue 1": 61
}

def get_fixtures(league_id, start_date, end_date):
    if not API_KEY:
        return None, "API anahtarı bulunamadı."

    headers = {
        "x-apisports-key": API_KEY
    }

    params = {
        "league": league_id,
        "season": 2024,
        "from": str(start_date),
        "to": str(end_date),
        "timezone": "Europe/Istanbul"
    }

    try:
        response = requests.get(
            BASE_URL + "/fixtures",
            headers=headers,
            params=params,
            timeout=25
        )

        if response.status_code != 200:
            return None, f"API hatası: {response.status_code}"

        data = response.json()

        if data.get("errors"):
            return None, str(data["errors"])

        return data.get("response", []), None

    except requests.RequestException as e:
        return None, str(e)


def get_last5_stats(team_id, before_date):
    if not API_KEY:
        return None

    headers = {
        "x-apisports-key": API_KEY
    }

    params = {
        "team": team_id,
        "last": 5,
        "season": 2024,
        "to": before_date
    }

    try:
        response = requests.get(
            BASE_URL + "/fixtures",
            headers=headers,
            params=params,
            timeout=25
        )

        response.raise_for_status()
        matches = response.json().get("response", [])

        scored = 0
        conceded = 0
        count = 0

        for match in matches:
            home_id = match["teams"]["home"]["id"]
            goals_home = match["goals"]["home"]
            goals_away = match["goals"]["away"]

            if goals_home is None or goals_away is None:
                continue

            if home_id == team_id:
                scored += goals_home
                conceded += goals_away
            else:
                scored += goals_away
                conceded += goals_home

            count += 1

        if count == 0:
            return None

        return {
            "matches": count,
            "scored": scored / count,
            "conceded": conceded / count
        }

    except Exception:
        return None

def poisson(mean, goals):
    return (
        math.exp(-mean) *
        mean ** goals /
        math.factorial(goals)
    )


def predict(home_xg, away_xg):
    scores = {}

    for h in range(9):
        for a in range(9):
            scores[(h, a)] = (
                poisson(home_xg, h) *
                poisson(away_xg, a)
            )

    total = sum(scores.values())

    scores = {
        k: v / total for k, v in scores.items()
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


# SIDEBAR
st.sidebar.title("⚙️ Lig ve Tarih")

league_name = st.sidebar.selectbox(
    "Lig seç",
    list(LEAGUES.keys())
)

today = date.today()

start_date = st.sidebar.date_input(
    "Başlangıç tarihi",
    today
)

end_date = st.sidebar.date_input(
    "Bitiş tarihi",
    today + timedelta(days=7)
)

# TABS
tab1, tab2, tab3 = st.tabs([
    "📅 Otomatik Fikstür",
    "🎯 Maç Tahmini",
    "📊 Sistem"
])

# FIXTURES
with tab1:

    st.header("📅 Otomatik Maç Fikstürleri")

    st.write("Seçilen lig:", league_name)

    if end_date < start_date:
        st.error("Bitiş tarihi başlangıç tarihinden önce olamaz.")

    elif st.button(
        "🔄 FİKSTÜRLERİ GETİR",
        type="primary"
    ):

        with st.spinner("Gerçek maç verileri alınıyor..."):

            fixtures, error = get_fixtures(
                LEAGUES[league_name],
                start_date,
                end_date
            )

        if error:
            st.error(error)

        elif not fixtures:
            st.warning("Bu tarih aralığında maç bulunamadı.")

                else:
            st.success(
                f"{len(fixtures)} maç bulundu."
            )

            st.session_state["fixtures"] = fixtures

            for match in fixtures:

                home = match["teams"]["home"]["name"]
                away = match["teams"]["away"]["name"]

                kickoff = match["fixture"]["date"]
                status = match["fixture"]["status"]["long"]

                goals = match["goals"]

                with st.expander(
                    f"⚽ {home} - {away}"
                ):

                    st.write("📅 Tarih:", kickoff)
                    st.write("🏆 Lig:", league_name)
                    st.write("📌 Durum:", status)

                    if goals["home"] is not None:
                        st.write(
                            "Skor:",
                            f'{goals["home"]} - {goals["away"]}'
                        )

                    else:
                        st.write("Maç henüz başlamadı.")



# PREDICTIONS
with tab2:
    st.header("🎯 Otomatik Maç Analizi")

    fixtures = st.session_state.get("fixtures", [])

    if not fixtures:
        st.warning(
            "Önce Otomatik Fikstür sekmesinden maçları getir."
        )
    else:
        options = {
            i: f'{m["teams"]["home"]["name"]} - '
               f'{m["teams"]["away"]["name"]}'
            for i, m in enumerate(fixtures)
        }

        selected = st.selectbox(
            "Analiz edilecek maçı seç",
            list(options.keys()),
            format_func=lambda x: options[x]
        )

        match = fixtures[selected]

        if st.button("⚽ OTOMATİK ANALİZ ET",
                     type="primary",
                     use_container_width=True):

            home_id = match["teams"]["home"]["id"]
            away_id = match["teams"]["away"]["id"]

            match_date = date.fromisoformat(
                match["fixture"]["date"][:10]
            )
            before_date = match_date - timedelta(days=1)

            with st.spinner("Son 5 maç analiz ediliyor..."):

                home_stats = get_last5_stats(
                    home_id, str(before_date)
                )

                away_stats = get_last5_stats(
                    away_id, str(before_date)
                )

            if not home_stats or not away_stats:
                st.error(
                    "Takım istatistikleri alınamadı. "
                    "API sezon erişimini ve istek limitini kontrol et."
                )

            else:
                home_xg = max(
                    0.05,
                    (home_stats["scored"] +
                     away_stats["conceded"]) / 2
                )

                away_xg = max(
                    0.05,
                    (away_stats["scored"] +
                     home_stats["conceded"]) / 2
                )

                home, draw, away, over, btts, top = predict(
                    home_xg, away_xg
                )

                st.success("Takım analizleri tamamlandı.")

                c1, c2 = st.columns(2)

                c1.metric(
                    "Ev sahibi gol ortalaması",
                    f'{home_stats["scored"]:.2f}'
                )

                c2.metric(
                    "Deplasman gol ortalaması",
                    f'{away_stats["scored"]:.2f}'
                )

                st.subheader("📊 1X2 Tahminleri")

                c1, c2, c3 = st.columns(3)

                c1.metric("1", f"%{home*100:.1f}")
                c2.metric("X", f"%{draw*100:.1f}")
                c3.metric("2", f"%{away*100:.1f}")

                st.subheader("⚽ Alt / Üst 2.5")

                c1, c2 = st.columns(2)

                c1.metric("Üst 2.5", f"%{over*100:.1f}")
                c2.metric("Alt 2.5", f"%{(1-over)*100:.1f}")

                st.subheader("🥅 Karşılıklı Gol")

                c1, c2 = st.columns(2)

                c1.metric("KG Var", f"%{btts*100:.1f}")
                c2.metric("KG Yok", f"%{(1-btts)*100:.1f}")

                st.subheader("🎯 En olası skorlar")

                for (h, a), probability in top:
                    st.write(
                        f'{match["teams"]["home"]["name"]} '
                        f'{h} - {a} '
                        f'{match["teams"]["away"]["name"]}: '
                        f'%{probability*100:.2f}'
                    )

                st.caption(
                    "Tahminler son maçlardaki gol ortalamalarına "
                    "dayalı matematiksel olasılıklardır. "
                    "Kesin sonuç garantisi yoktur."
                )


# SYSTEM
with tab3:

    st.header("📊 Football Predictor Pro")

    st.write("Desteklenen ligler:")

    for league in LEAGUES:
        st.write("⚽", league)

    st.write("""
    Mevcut özellikler:

    - Otomatik fikstür sorgulama
    - 1X2 tahmini
    - Doğru skor olasılıkları
    - Alt / Üst 2.5
    - KG Var / Yok

    Geliştirme aşamasındaki özellikler:

    - Otomatik takım istatistikleri
    - Canlı maç istatistikleri
    - Tahmin geçmişi
    - Gerçek başarı oranı
    """)

    st.caption(
        "Football Predictor Pro | Ücretsiz proje"
    )
