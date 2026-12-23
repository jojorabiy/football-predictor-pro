
import streamlit as st
import requests
import csv
import io
import math
from datetime import date, timedelta

# =====================================
# FUTBOL TAHMİN PRO
# ÜCRETSİZ TÜRKÇE SÜRÜM
# =====================================

st.set_page_config(
    page_title="Futbol Tahmin Pro",
    page_icon="⚽",
    layout="wide"
)

# =====================================
# TASARIM
# =====================================

st.markdown("""
<style>
.stApp {
    background-color: #0b1220;
    color: #ffffff;
}
section[data-testid="stSidebar"] {
    background-color: #111c2d;
}
h1, h2, h3 {
    color: #ffffff !important;
}
div[data-testid="stMetric"] {
    background: #17243a;
    padding: 15px;
    border-radius: 12px;
    border: 1px solid #263b57;
}
div.stButton > button {
    border-radius: 10px;
    font-weight: bold;
}
</style>
""", unsafe_allow_html=True)

st.title("⚽ FUTBOL TAHMİN PRO")
st.caption("Profesyonel Futbol Analiz ve Tahmin Platformu")

st.divider()

# =====================================
# VERİ KAYNAĞI
# =====================================

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "oladeeayo/open-matchday/master/data/"
)

SEASON_CODE = "2627"

LIGLER = {
    "İngiltere Premier Lig": "ENG_1_premier-league",
    "İspanya La Liga": "ESP_1_la-liga",
    "UEFA Şampiyonlar Ligi": "UEFA_1_champions-league",
    "İtalya Serie A": "ITA_1_serie-a",
    "Almanya Bundesliga": "GER_1_bundesliga",
    "Türkiye Süper Lig": "TUR_1_super-lig",
    "Fransa Ligue 1": "FRA_1_ligue-1"
}

# =====================================
# CSV İNDİRME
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
            "Veriler alınamadı. "
            "Kaynakta dosya bulunmuyor olabilir. "
            + error1
        )

    return results or [], fixtures or [], None


# =====================================
# TARİH VE SKOR YARDIMCILARI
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
# FİKSTÜRLER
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
# TAKIM İSTATİSTİKLERİ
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
# POISSON TAHMİN MODELİ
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
# YAN MENÜ
# =====================================

st.sidebar.title("⚙️ AYARLAR")

lig_adi = st.sidebar.selectbox(
    "Lig Seçimi",
    list(LIGLER.keys())
)

bugun = date.today()

baslangic = st.sidebar.date_input(
    "Başlangıç Tarihi",
    value=bugun
)

bitis = st.sidebar.date_input(
    "Bitiş Tarihi",
    value=bugun + timedelta(days=7)
)

st.sidebar.info(
    "Sezon: 2026/2027"
)

st.sidebar.caption(
    "Ücretsiz CSV Veri Kaynağı"
)

# =====================================
# SEKME MENÜSÜ
# =====================================

tab1, tab2, tab3 = st.tabs([
    "📅 FİKSTÜRLER",
    "🎯 MAÇ TAHMİNLERİ",
    "📊 SİSTEM"
])


# =====================================
# FİKSTÜR EKRANI
# =====================================

with tab1:

    st.header("📅 Otomatik Maç Fikstürleri")

    if bitis < baslangic:

        st.error("Geçersiz tarih aralığı.")

    elif st.button(
        "🔄 FİKSTÜRLERİ GETİR",
        type="primary"
    ):

        with st.spinner("Futbol verileri indiriliyor..."):

            results, fixtures, error = get_league_data(
                LIGLER[lig_adi]
            )

        if error:

            st.error(error)

            st.session_state.pop("results", None)
            st.session_state.pop("matches", None)

        else:

            matches = get_matches(
                results,
                fixtures,
                baslangic,
                bitis
            )

            st.session_state["results"] = results
            st.session_state["matches"] = matches
            st.session_state["selected_league"] = lig_adi

            st.success(
                str(len(matches)) + " maç bulundu."
            )

            if not matches:
                st.info(
                    "Bu tarih aralığında maç bulunamadı."
                )

    matches = st.session_state.get("matches", [])

    if (
        matches
        and st.session_state.get("selected_league") == lig_adi
    ):

        for match in matches:

            with st.expander(
                match["home"] + " - " + match["away"]
            ):

                st.write("Tarih:", match["date"])
                st.write("Saat:", match["time"] or "Belirtilmemiş")

                if match["played"]:

                    st.success(
                        "Maç Sonucu: "
                        + str(match["home_goals"])
                        + " - "
                        + str(match["away_goals"])
                    )

                else:

                    st.info("Maç Henüz Oynanmadı")


# =====================================
# TAHMİN EKRANI
# =====================================

with tab2:

    st.header("🎯 Otomatik Maç Analizi")

    matches = st.session_state.get("matches", [])

    results = st.session_state.get("results", [])

    if (
        st.session_state.get("selected_league") != lig_adi
    ):
        matches = []
        results = []

    upcoming = [
        i for i, match in enumerate(matches)
        if not match["played"]
    ]

    if not upcoming:

        st.warning(
            "Önce yaklaşan maçları içeren fikstürleri yükleyin."
        )

    else:

        selected = st.selectbox(
            "Analiz Edilecek Maçı Seçin",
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

            match_date = date.fromisoformat(
                match["date"]
            )

            with st.spinner("Son maçlar analiz ediliyor..."):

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
                    "Yeterli geçmiş maç verisi bulunamadı. "
                    "En az üç önceki maç gereklidir."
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

                st.success("Maç analizi tamamlandı!")

                st.subheader(
                    home_team + " - " + away_team
                )

                st.subheader("📊 Takım İstatistikleri")

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " Maç Sayısı",
                    home_stats["matches"]
                )

                c2.metric(
                    away_team + " Maç Sayısı",
                    away_stats["matches"]
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " Attığı Gol Ortalaması",
                    f'{home_stats["scored"]:.2f}'
                )

                c2.metric(
                    away_team + " Attığı Gol Ortalaması",
                    f'{away_stats["scored"]:.2f}'
                )

                c1, c2 = st.columns(2)

                c1.metric(
                    home_team + " Yediği Gol Ortalaması",
                    f'{home_stats["conceded"]:.2f}'
                )

                c2.metric(
                    away_team + " Yediği Gol Ortalaması",
                    f'{away_stats["conceded"]:.2f}'
                )

                st.subheader("⚽ Beklenen Goller (xG)")

                c1, c2 = st.columns(2)

                c1.metric(home_team, f"{home_xg:.2f}")
                c2.metric(away_team, f"{away_xg:.2f}")

                st.subheader("🏆 Maç Sonucu Olasılıkları")

                c1, c2, c3 = st.columns(3)

                c1.metric("MS 1 - Ev Sahibi", f"%{home*100:.1f}")
                c2.metric("MS X - Beraberlik", f"%{draw*100:.1f}")
                c3.metric("MS 2 - Deplasman", f"%{away*100:.1f}")

                st.subheader("🥅 2.5 Gol Alt / Üst")

                c1, c2 = st.columns(2)

                c1.metric("2.5 Gol Üst", f"%{over*100:.1f}")
                c2.metric("2.5 Gol Alt", f"%{(1-over)*100:.1f}")

                st.subheader("🤝 Karşılıklı Gol")

                c1, c2 = st.columns(2)

                c1.metric("KG Var", f"%{btts*100:.1f}")
                c2.metric("KG Yok", f"%{(1-btts)*100:.1f}")

                st.subheader("🎯 En Olası 5 Doğru Skor")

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
                        f"Gerçekleşme olasılığı: %{probability*100:.2f}"
                    )

                st.info(
                    "Tahminler istatistiksel olasılıklardır. "
                    "Kesin sonuç garantisi vermez."
                )


# =====================================
# SİSTEM EKRANI
# =====================================

with tab3:

    st.header("📊 Futbol Tahmin Pro")

    st.subheader("Desteklenen Ligler")

    for league in LIGLER:
        st.write("⚽", league)

    st.divider()

    st.subheader("Sistem Özellikleri")

    st.markdown("""
    - Otomatik maç fikstürleri
    - Geçmiş maç istatistikleri
    - Son 5 maç analizi
    - MS 1 / X / 2 tahminleri
    - Doğru skor olasılıkları
    - 2.5 Gol Alt / Üst
    - Karşılıklı Gol Var / Yok
    - Poisson tahmin modeli
    """)

    st.divider()

    st.caption(
        "Futbol Tahmin Pro | Ücretsiz Sürüm"
    )
