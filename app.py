
import streamlit as st
import requests
import math
from datetime import date

# ---------------------------------
# SAYFA AYARLARI
# ---------------------------------

st.set_page_config(
    page_title="Football Predictor Pro",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL PREDICTOR PRO")
st.caption("Football Analysis & Prediction System")

# ---------------------------------
# API AYARLARI
# ---------------------------------

BASE_URL = "https://v3.football.api-sports.io"
SEASON = 2024

LEAGUES = {
    "Premier League": 39,
    "La Liga": 140,
    "Champions League": 2,
    "Serie A": 135,
    "Bundesliga": 78,
    "Turkish Super Lig": 203,
    "Ligue 1": 61
}

try:
    API_KEY = st.secrets["API_FOOTBALL_KEY"]
except Exception:
    API_KEY = ""

def api_request(endpoint, params):
    if not API_KEY:
        return None, "API anahtarı bulunamadı. Streamlit Secrets ayarını kontrol et."

    headers = {
        "x-apisports-key": API_KEY
    }

    try:
        response = requests.get(
            BASE_URL + endpoint,
            headers=headers,
            params=params,
            timeout=25
        )

        response.raise_for_status()
        data = response.json()

        if data.get("errors"):
            return None, str(data["errors"])

        return data.get("response", []), None

    except requests.RequestException as e:
        return None, f"Bağlantı hatası: {e}"

    except ValueError:
        return None, "API geçerli bir JSON yanıtı vermedi."

# ---------------------------------
# FİKSTÜRLER
# ---------------------------------

def get_fixtures(league_id, start_date, end_date):

    params = {
        "league": league_id,
        "season": SEASON,
        "from": str(start_date),
        "to": str(end_date),
        "timezone": "Europe/Istanbul"
    }

    return api_request("/fixtures", params)

# ---------------------------------
# SON 5 MAÇ İSTATİSTİKLERİ
# ---------------------------------

def get_last5_stats(team_id, before_date):

    params = {
        "team": team_id,
        "season": SEASON,
        "last": 5,
        "to": str(before_date)
    }

    matches, error = api_request(
        "/fixtures",
        params
    )

    if error:
        return None, error

    if not matches:
        return None, "Takımın geçmiş maçları bulunamadı."

    scored = 0
    conceded = 0
    count = 0

    for match in matches:

        home_goals = match["goals"]["home"]
        away_goals = match["goals"]["away"]

        if home_goals is None or away_goals is None:
            continue

        home_id = match["teams"]["home"]["id"]

        if home_id == team_id:
            scored += home_goals
            conceded += away_goals
        else:
            scored += away_goals
            conceded += home_goals

        count += 1

    if count == 0:
        return None, "Tamamlanmış maç bulunamadı."

    return {
        "matches": count,
        "scored": scored / count,
        "conceded": conceded / count
    }, None

# ---------------------------------
# POISSON TAHMİN MOTORU
# ---------------------------------

def poisson(mean, goals):

    return (
        math.exp(-mean) *
        mean ** goals /
        math.factorial(goals)
    )


def predict(home_xg, away_xg):

    scores = {}

    for home_goals in range(9):
        for away_goals in range(9):

            probability = (
                poisson(home_xg, home_goals) *
                poisson(away_xg, away_goals)
            )

            scores[(home_goals, away_goals)] = probability

    total = sum(scores.values())

    scores = {
        score: probability / total
        for score, probability in scores.items()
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

    top_scores = sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]

    return home, draw, away, over, btts, top_scores

# ---------------------------------
# KENAR MENÜ
# ---------------------------------

st.sidebar.title("⚙️ Ayarlar")

league_name = st.sidebar.selectbox(
    "Lig seç",
    list(LEAGUES.keys())
)

start_date = st.sidebar.date_input(
    "Başlangıç tarihi",
    value=date(2024, 8, 1)
)

end_date = st.sidebar.date_input(
    "Bitiş tarihi",
    value=date(2024, 8, 10)
)

st.sidebar.info(
    "Veri sezonu: 2024. "
    "Güncel sezon erişimi henüz eklenmedi."
)

# ---------------------------------
# SEKMELER
# ---------------------------------

tab1, tab2, tab3 = st.tabs([
    "📅 Otomatik Fikstür",
    "🎯 Maç Tahmini",
    "📊 Sistem"
])

# ---------------------------------
# FİKSTÜR EKRANI
# ---------------------------------

with tab1:

    st.header("📅 Otomatik Maç Fikstürleri")

    st.write("Seçilen lig:", league_name)

    if end_date < start_date:

        st.error("Bitiş tarihi başlangıç tarihinden önce olamaz.")

    elif st.button(
        "🔄 FİKSTÜRLERİ GETİR",
        type="primary"
    ):

        with st.spinner("Maçlar getiriliyor..."):

            fixtures, error = get_fixtures(
                LEAGUES[league_name],
                start_date,
                end_date
            )

        if error:

            st.error(error)

        elif not fixtures:

            st.warning("Bu tarih aralığında maç bulunamadı.")

            st.session_state["fixtures"] = []

        else:

            st.session_state["fixtures"] = fixtures
            st.session_state["fixture_league"] = league_name

            st.success(
                f"{len(fixtures)} maç bulundu."
            )

    fixtures = st.session_state.get("fixtures", [])

    if fixtures:

        st.subheader("Bulunan maçlar")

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

# ---------------------------------
# MAÇ TAHMİN EKRANI
# ---------------------------------

with tab2:

    st.header("🎯 Otomatik Maç Analizi")

    fixtures = st.session_state.get("fixtures", [])

    if not fixtures:

        st.warning(
            "Önce Otomatik Fikstür sekmesinden maçları getir."
        )

    else:

        options = {
            i: (
                f'{m["teams"]["home"]["name"]} - '
                f'{m["teams"]["away"]["name"]}'
            )
            for i, m in enumerate(fixtures)
        }

        selected = st.selectbox(
            "Analiz edilecek maçı seç",
            list(options.keys()),
            format_func=lambda x: options[x]
        )

        match = fixtures[selected]

        home_team = match["teams"]["home"]["name"]
        away_team = match["teams"]["away"]["name"]

        if st.button(
            "⚽ OTOMATİK ANALİZ ET",
            type="primary",
            use_container_width=True
        ):

            match_date = date.fromisoformat(
                match["fixture"]["date"][:10]
            )

            before_date = match_date

            home_id = match["teams"]["home"]["id"]
            away_id = match["teams"]["away"]["id"]

            with st.spinner(
                "Takımların son 5 maçı inceleniyor..."
            ):

                home_stats, home_error = get_last5_stats(
                    home_id,
                    before_date
                )

                away_stats, away_error = get_last5_stats(
                    away_id,
                    before_date
                )

            if home_error or away_error:

                if home_error:
                    st.error(
                        f"{home_team}: {home_error}"
                    )

                if away_error:
                    st.error(
                        f"{away_team}: {away_error}"
                    )

            else:

                home_xg = max(
                    0.05,
                    (
                        home_stats["scored"] +
                        away_stats["conceded"]
                    ) / 2
                )

                away_xg = max(
                    0.05,
                    (
                        away_stats["scored"] +
                        home_stats["conceded"]
                    ) / 2
                )

                home, draw, away, over, btts, top = predict(
                    home_xg,
                    away_xg
                )

                st.success("Analiz tamamlandı.")

                st.subheader(
                    f"{home_team} - {away_team}"
                )

                st.subheader("📊 Takım istatistikleri")

                c1, c2 = st.columns(2)

                c1.metric(
                    f"{home_team} son maç gol ortalaması",
                    f'{home_stats["scored"]:.2f}'
                )

                c2.metric(
                    f"{away_team} son maç gol ortalaması",
                    f'{away_stats["scored"]:.2f}'
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    f"{home_team} yediği gol ortalaması",
                    f'{home_stats["conceded"]:.2f}'
                )

                c2.metric(
                    f"{away_team} yediği gol ortalaması",
                    f'{away_stats["conceded"]:.2f}'
                )

                st.subheader("⚽ Beklenen gol")

                st.write(
                    f"{home_team}: {home_xg:.2f}"
                )

                st.write(
                    f"{away_team}: {away_xg:.2f}"
                )

                st.subheader("🏆 1X2 Tahmini")

                c1, c2, c3 = st.columns(3)

                c1.metric("1", f"%{home*100:.1f}")
                c2.metric("X", f"%{draw*100:.1f}")
                c3.metric("2", f"%{away*100:.1f}")

                st.subheader("🥅 Alt / Üst 2.5")

                c1, c2 = st.columns(2)

                c1.metric(
                    "Üst 2.5",
                    f"%{over*100:.1f}"
                )

                c2.metric(
                    "Alt 2.5",
                    f"%{(1-over)*100:.1f}"
                )

                st.subheader("🤝 Karşılıklı Gol")

                c1, c2 = st.columns(2)

                c1.metric(
                    "KG Var",
                    f"%{btts*100:.1f}"
                )

                c2.metric(
                    "KG Yok",
                    f"%{(1-btts)*100:.1f}"
                )

                st.subheader("🎯 En olası doğru skorlar")

                for (h, a), probability in top:

                    st.write(
                        f"{home_team} {h} - {a} "
                        f"{away_team}: "
                        f"%{probability*100:.2f}"
                    )

                st.caption(
                    "Tahminler geçmiş maçların gol ortalamalarına "
                    "dayalı Poisson olasılıklarıdır. "
                    "Kesin sonuç garantisi vermez."
                )

# ---------------------------------
# SİSTEM BİLGİSİ
# ---------------------------------

with tab3:

    st.header("📊 Football Predictor Pro")

    st.subheader("Desteklenen ligler")

    for league in LEAGUES:

        st.write("⚽", league)

    st.divider()

    st.subheader("Mevcut özellikler")

    st.write("""
    - Otomatik fikstür sorgulama
    - Son 5 maç gol istatistikleri
    - 1X2 tahminleri
    - Doğru skor olasılıkları
    - Alt / Üst 2.5
    - KG Var / Yok
    - Poisson tahmin modeli
    """)

    st.subheader("Geliştirilecek özellikler")

    st.write("""
    - Güncel sezon fikstürleri
    - Canlı maç istatistikleri
    - İç saha ve deplasman formu
    - Sakatlık ve kadro bilgileri
    - Tahmin geçmişi
    - Model başarı ölçümü
    """)

    st.caption(
        "Football Predictor Pro | Ücretsiz geliştirme sürümü"
    )
