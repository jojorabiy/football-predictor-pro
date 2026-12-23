

import streamlit as st
import math

# =====================================
# FOOTBALL PREDICTOR PRO
# =====================================

st.set_page_config(
    page_title="Football Predictor Pro",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL PREDICTOR PRO")
st.caption("Akıllı Futbol Maç Tahmin Sistemi")

LEAGUES = [
    "Premier League",
    "La Liga",
    "Champions League",
    "Serie A",
    "Bundesliga",
    "Türkiye Süper Lig",
    "Ligue 1"
]

# =====================================
# POISSON MODEL
# =====================================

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

    top_scores = sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]

    return home, draw, away, over, btts, top_scores


# =====================================
# SIDEBAR
# =====================================

st.sidebar.title("⚙️ Ayarlar")

league = st.sidebar.selectbox(
    "Lig seç",
    LEAGUES
)

st.sidebar.info(
    "Otomatik fikstür ve canlı veri bağlantısı "
    "bir sonraki aşamada eklenecek."
)

# =====================================
# MAIN DASHBOARD
# =====================================

tab1, tab2 = st.tabs([
    "🎯 Maç Tahmini",
    "📊 Sistem Hakkında"
])

with tab1:

    st.subheader("Maç bilgileri")

    c1, c2 = st.columns(2)

    with c1:
        home_team = st.text_input(
            "Ev sahibi takım",
            "Galatasaray"
        )

    with c2:
        away_team = st.text_input(
            "Deplasman takımı",
            "Fenerbahçe"
        )

    st.divider()

    st.subheader("Takım istatistikleri")

    st.write(
        "Takımların maç başına ortalama gol verilerini gir."
    )

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("### 🏠 Ev sahibi")

        home_scored = st.number_input(
            "Attığı gol ortalaması",
            0.0, 10.0, 1.7, 0.1,
            key="hs"
        )

        home_conceded = st.number_input(
            "Yediği gol ortalaması",
            0.0, 10.0, 1.0, 0.1,
            key="hc"
        )

    with c2:
        st.markdown("### ✈️ Deplasman")

        away_scored = st.number_input(
            "Attığı gol ortalaması",
            0.0, 10.0, 1.3, 0.1,
            key="as"
        )

        away_conceded = st.number_input(
            "Yediği gol ortalaması",
            0.0, 10.0, 1.2, 0.1,
            key="ac"
        )

    st.caption(
        "En iyi sonuç için ev sahibinin iç saha, "
        "deplasman takımının dış saha ortalamalarını gir."
    )

    if st.button(
        "⚽ MAÇI ANALİZ ET",
        type="primary",
        use_container_width=True
    ):

        if not home_team.strip() or not away_team.strip():
            st.error("İki takımın adını da gir.")

        else:

            home_xg = max(
                0.05,
                (home_scored + away_conceded) / 2 * 1.07
            )

            away_xg = max(
                0.05,
                (away_scored + home_conceded) / 2
            )

            home, draw, away, over, btts, scores = (
                predict(home_xg, away_xg)
            )

            st.divider()

            st.header(
                f"{home_team} - {away_team}"
            )

            st.metric(
                "Beklenen gol",
                f"{home_xg:.2f} - {away_xg:.2f}"
            )

            st.subheader("🏆 Maç sonucu tahmini")

            c1, c2, c3 = st.columns(3)

            c1.metric("1 - Ev sahibi", f"{home:.1%}")
            c2.metric("X - Beraberlik", f"{draw:.1%}")
            c3.metric("2 - Deplasman", f"{away:.1%}")

            st.subheader("⚽ Gol tahminleri")

            c1, c2 = st.columns(2)

            c1.metric("Üst 2.5", f"{over:.1%}")
            c2.metric("Alt 2.5", f"{1-over:.1%}")

            c1, c2 = st.columns(2)

            c1.metric("KG Var", f"{btts:.1%}")
            c2.metric("KG Yok", f"{1-btts:.1%}")

            st.subheader("🎯 En olası 5 skor")

            for (h, a), probability in scores:
                st.write(
                    f"**{home_team} {h} - {a} {away_team}**"
                    f" — %{probability*100:.2f}"
                )

            st.caption(
                "Tahminler istatistiksel olasılıklardır. "
                "Kesin sonuç garantisi vermez."
            )

with tab2:

    st.subheader("Sistem bilgileri")

    st.write("Desteklenen ligler:")

    for item in LEAGUES:
        st.write("⚽ " + item)

    st.write("""
    Tahmin motoru Poisson olasılık modelini kullanır.

    Gelecek sürümlerde:
    - Otomatik maç fikstürü
    - Canlı futbol istatistikleri
    - Son 5-10 maç analizi
    - Tahmin geçmişi
    - Gerçek tahmin başarı oranı
    eklenecektir.
    """)

    st.info(
        "Bu sürüm manuel girilen istatistiklerle çalışır. "
        "Henüz canlı veri bağlantısı yoktur."
    )

st.divider()

st.caption(
    "FOOTBALL PREDICTOR PRO | Ücretsiz proje"
)
