
import streamlit as st
import requests
import math
from datetime import date, timedelta

# ==========================================
# 1. SAYFA AYARLARI
# ==========================================

st.set_page_config(
    page_title="Football Predictor Pro",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL PREDICTOR PRO")
st.caption("Professional Football Match Analysis")

# ==========================================
# 2. API AYARLARI
# ==========================================

BASE_URL = "https://v3.football.api-sports.io"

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

# ==========================================
# 3. API BAĞLANTISI
# ==========================================

def api_request(endpoint, params):

    if not API_KEY:
        return None, "API anahtarı bulunamadı."

    headers = {
        "x-apisports-key": API_KEY
    }

    try:

        response = requests.get(
            BASE_URL + endpoint,
            headers=headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        if data.get("errors"):
            return None, str(data["errors"])

        return data.get("response", []), None

    except requests.RequestException as e:

        return None, f"Bağlantı hatası: {e}"

    except ValueError:

        return None, "API yanıtı okunamadı."

# ==========================================
# 4. FİKSTÜR SİSTEMİ
# ==========================================

def get_fixtures(league_id, start_date, end_date):

    params = {
        "league": league_id,
        "season": 2024,
        "from": str(start_date),
        "to": str(end_date),
        "timezone": "Europe/Istanbul"
    }

    return api_request("/fixtures", params)

# ==========================================
# 5. SON 5 MAÇ İSTATİSTİKLERİ
# ==========================================

def get_last5_stats(team_id, before_date, season):

    start_date = before_date - timedelta(days=365)
    end_date = before_date - timedelta(days=1)

    all_matches = []
    errors = []

    # Ücretsiz planın erişebildiği sezonları dene.
    # LAST parametresi kesinlikle kullanılmıyor.

    seasons_to_check = [season, season - 1]

    for selected_season in seasons_to_check:

        params = {
            "team": team_id,
            "season": selected_season,
            "from": str(start_date),
            "to": str(end_date)
        }

        matches, error = api_request(
            "/fixtures",
            params
        )

        if error:
            errors.append(error)

        elif matches:
            all_matches.extend(matches)

    if not all_matches:

        if errors:
            return None, "API erişim hatası: " + str(errors)

        return None, "Geçmiş maç bulunamadı."

    # Sadece tamamlanmış maçlar

    finished = []

    for match in all_matches:

        status = match["fixture"]["status"]["short"]

        if status not in ["FT", "AET", "PEN"]:
            continue

        home_goals = match["goals"]["home"]
        away_goals = match["goals"]["away"]

        if home_goals is None or away_goals is None:
            continue

        finished.append(match)

    # Tarihe göre sırala

    finished.sort(
        key=lambda x: x["fixture"]["date"],
        reverse=True
    )

    # Tekrarlanan maçları kaldır

    unique_matches = []
    seen = set()

    for match in finished:

        fixture_id = match["fixture"]["id"]

        if fixture_id not in seen:

            seen.add(fixture_id)
            unique_matches.append(match)

    last_matches = unique_matches[:5]

    if not last_matches:
        return None, "Tamamlanmış maç bulunamadı."

    scored = 0
    conceded = 0
    count = 0

    for match in last_matches:

        home_goals = match["goals"]["home"]
        away_goals = match["goals"]["away"]

        home_id = match["teams"]["home"]["id"]

        if home_id == team_id:

            scored += home_goals
            conceded += away_goals

        else:

            scored += away_goals
            conceded += home_goals

        count += 1

    return {
        "matches": count,
        "scored": scored / count,
        "conceded": conceded / count
    }, None

# ==========================================
# 6. POISSON TAHMİN MOTORU
# ==========================================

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

# ==========================================
# 7. KENAR MENÜ
# ==========================================

st.sidebar.title("⚙️ FOOTBALL SETTINGS")

league_name = st.sidebar.selectbox(
    "Lig seçimi",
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
    "Güncel sezon henüz etkin değil."
)

# ==========================================
# 8. SEKMELER
# ==========================================

tab1, tab2, tab3 = st.tabs([
    "📅 Otomatik Fikstür",
    "🎯 Maç Tahmini",
    "📊 Sistem"
])

# ==========================================
# 9. FİKSTÜR EKRANI
# ==========================================

with tab1:

    st.header("📅 Otomatik Maç Fikstürleri")

    st.write("Seçilen lig:", league_name)

    if end_date < start_date:

        st.error(
            "Bitiş tarihi başlangıç tarihinden önce olamaz."
        )

    elif st.button(
        "🔄 FİKSTÜRLERİ GETİR",
        type="primary"
    ):

        with st.spinner("Fikstürler getiriliyor..."):

            fixtures, error = get_fixtures(
                LEAGUES[league_name],
                start_date,
                end_date
            )

        if error:

            st.error(error)

        elif not fixtures:

            st.session_state["fixtures"] = []

            st.warning(
                "Bu tarih aralığında maç bulunamadı."
            )

        else:

            st.session_state["fixtures"] = fixtures

            st.session_state["fixture_league"] = league_name

            st.success(
                f"{len(fixtures)} maç bulundu."
            )

    fixtures = st.session_state.get(
        "fixtures", []
    )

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

                st.write(
                    "🏆 Lig:",
                    match["league"]["name"]
                )

                st.write("📌 Durum:", status)

                if goals["home"] is not None:

                    st.write(
                        "Skor:",
                        f'{goals["home"]} - {goals["away"]}'
                    )

                else:

                    st.write("Maç henüz başlamadı.")

# ==========================================
# 10. OTOMATİK MAÇ ANALİZİ
# ==========================================

with tab2:

    st.header("🎯 Otomatik Maç Analizi")

    fixtures = st.session_state.get(
        "fixtures", []
    )

    if not fixtures:

        st.warning(
            "Önce fikstürleri getir."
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

            season = match["league"]["season"]

            home_id = match["teams"]["home"]["id"]
            away_id = match["teams"]["away"]["id"]

            with st.spinner(
                "Son 5 maç analiz ediliyor..."
            ):

                home_stats, home_error = get_last5_stats(
                    home_id,
                    match_date,
                    season
                )

                away_stats, away_error = get_last5_stats(
                    away_id,
                    match_date,
                    season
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

                # Beklenen gol hesaplaması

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

                st.success(
                    "Analiz başarıyla tamamlandı!"
                )

                st.subheader(
                    f"{home_team} - {away_team}"
                )

                # TAKIM İSTATİSTİKLERİ

                st.subheader("📊 Son 5 Maç İstatistikleri")

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " maç sayısı",
                    home_stats["matches"]
                )

                c2.metric(
                    away_team + " maç sayısı",
                    away_stats["matches"]
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " gol ortalaması",
                    f'{home_stats["scored"]:.2f}'
                )

                c2.metric(
                    away_team + " gol ortalaması",
                    f'{away_stats["scored"]:.2f}'
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " yediği gol",
                    f'{home_stats["conceded"]:.2f}'
                )

                c2.metric(
                    away_team + " yediği gol",
                    f'{away_stats["conceded"]:.2f}'
                )

                # BEKLENEN GOL

                st.subheader("⚽ Beklenen Gol")

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team,
                    f"{home_xg:.2f}"
                )

                c2.metric(
                    away_team,
                    f"{away_xg:.2f}"
                )

                # 1X2

                st.subheader("🏆 1X2 Tahmini")

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "1 - Ev sahibi",
                    f"%{home * 100:.1f}"
                )

                c2.metric(
                    "X - Beraberlik",
                    f"%{draw * 100:.1f}"
                )

                c3.metric(
                    "2 - Deplasman",
                    f"%{away * 100:.1f}"
                )

                # ALT ÜST

                st.subheader("🥅 Alt / Üst 2.5")

                c1, c2 = st.columns(2)

                c1.metric(
                    "Üst 2.5",
                    f"%{over * 100:.1f}"
                )

                c2.metric(
                    "Alt 2.5",
                    f"%{(1 - over) * 100:.1f}"
                )

                # KG

                st.subheader("🤝 Karşılıklı Gol")

                c1, c2 = st.columns(2)

                c1.metric(
                    "KG Var",
                    f"%{btts * 100:.1f}"
                )

                c2.metric(
                    "KG Yok",
                    f"%{(1 - btts) * 100:.1f}"
                )

                # DOĞRU SKOR

                st.subheader("🎯 En Olası 5 Doğru Skor")

                for (h, a), probability in top:

                    st.write(
                        f"⚽ {home_team} {h} - {a} {away_team}"
                    )

                    st.progress(
                        min(1.0, probability)
                    )

                    st.caption(
                        f"Olasılık: %{probability * 100:.2f}"
                    )

                st.info(
                    "Bu tahminler geçmiş maçların gol "
                    "ortalamalarına dayalı Poisson modelidir. "
                    "Kesin sonuç garantisi vermez."
                )

# ==========================================
# 11. SİSTEM BİLGİSİ
# ==========================================

with tab3:

    st.header("📊 Football Predictor Pro")

    st.subheader("Desteklenen Ligler")

    for league in LEAGUES:

        st.write("⚽", league)

    st.divider()

    st.subheader("Aktif Özellikler")

    st.write("""
    ✅ Otomatik fikstür sorgulama

    ✅ Son 5 maç istatistikleri

    ✅ 1X2 tahminleri

    ✅ Doğru skor olasılıkları

    ✅ Alt / Üst 2.5

    ✅ KG Var / Yok

    ✅ Poisson tahmin motoru
    """)

    st.divider()

    st.subheader("Gelecek Geliştirmeler")

    st.write("""
    - Güncel sezon verileri
    - Canlı maç skorları
    - Canlı takım istatistikleri
    - İç saha ve deplasman performansı
    - Sakatlık ve kadro bilgileri
    - Tahmin başarı oranı
    - Geçmiş tahmin kayıtları
    """)

    st.caption(
        "Football Predictor Pro | Free Development Edition"
    )
