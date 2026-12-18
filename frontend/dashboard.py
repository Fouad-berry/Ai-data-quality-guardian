import os
import requests
import pandas as pd
import streamlit as st

from datetime import datetime

# ============================================================
# CONFIGURATION
# ============================================================

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/api/v1")

st.set_page_config(
    page_title="AI Data Quality Guardian",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# DESIGN
# ============================================================

st.markdown(
    """
    <style>
        .stApp {
            background-color: #F5F8FF;
        }

        [data-testid="stSidebar"] {
            background-color: #FFFFFF;
        }

        .main-title {
            font-size: 2.2rem;
            font-weight: 800;
            color: #173B70;
            margin-bottom: 0;
        }

        .subtitle {
            color: #64748B;
            font-size: 1rem;
            margin-top: 5px;
            margin-bottom: 25px;
        }

        .section-title {
            color: #173B70;
            font-size: 1.3rem;
            font-weight: 700;
            margin-top: 15px;
        }

        .info-card {
            background: white;
            border-radius: 12px;
            padding: 18px;
            border: 1px solid #E5EAF3;
            margin-bottom: 10px;
        }

        .status-good {
            color: #15803D;
            font-weight: 700;
        }

        .status-warning {
            color: #D97706;
            font-weight: 700;
        }

        .status-critical {
            color: #DC2626;
            font-weight: 700;
        }

        div[data-testid="stMetric"] {
            background-color: white;
            border: 1px solid #E5EAF3;
            padding: 16px;
            border-radius: 12px;
        }

        .stButton button {
            border-radius: 8px;
            font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# API HELPERS
# ============================================================

def api_get(endpoint, params=None):
    """Effectue une requête GET vers FastAPI."""
    response = requests.get(
        f"{API_URL}{endpoint}",
        params=params,
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def api_post_file(endpoint, uploaded_file):
    """Envoie un fichier à l'API FastAPI."""
    uploaded_file.seek(0)

    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            "text/csv",
        )
    }

    response = requests.post(
        f"{API_URL}{endpoint}",
        files=files,
        timeout=300,
    )

    response.raise_for_status()
    return response.json()


def get_all_anomalies(analysis_id):
    """Récupère toutes les anomalies en utilisant la pagination."""
    anomalies = []
    limit = 500
    offset = 0

    while True:
        data = api_get(
            f"/analyses/{analysis_id}/anomalies",
            params={
                "limit": limit,
                "offset": offset,
            },
        )

        batch = data.get("results", data.get("anomalies", []))
        anomalies.extend(batch)

        total = data.get("total", len(anomalies))

        if not batch or len(anomalies) >= total:
            break

        offset += limit

    return anomalies


# ============================================================
# DATA HELPERS
# ============================================================

def get_score(scoring):
    """Récupère le score global, quel que soit le format retourné."""
    return scoring.get(
        "overall_score",
        scoring.get("quality_score", scoring.get("score", 0)),
    )


def get_dimensions(scoring):
    """Récupère les scores des différentes dimensions."""
    dimensions = scoring.get(
        "dimensions",
        scoring.get("dimension_scores", {}),
    )

    if isinstance(dimensions, dict):
        return dimensions

    return {}


def get_quality_status(score):
    if score >= 95:
        return "EXCELLENT", "🟢"
    elif score >= 85:
        return "GOOD", "🔵"
    elif score >= 70:
        return "WARNING", "🟠"
    return "CRITICAL", "🔴"


def format_date(value):
    if not value:
        return "Date inconnue"

    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return date.strftime("%d/%m/%Y à %H:%M")
    except (ValueError, AttributeError):
        return str(value)


def show_api_error(error):
    st.error(
        "Impossible de communiquer avec l'API FastAPI. "
        "Vérifie que le backend est bien démarré."
    )
    with st.expander("Détails techniques"):
        st.code(str(error))


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown("# 🛡️ Data Guardian")
    st.caption("AI-powered Data Quality Platform")

    st.divider()

    page = st.radio(
        "NAVIGATION",
        [
            "🏠 Tableau de bord",
            "📂 Nouvelle analyse",
            "📊 Historique",
        ],
    )

    st.divider()

    st.markdown("### ⚙️ Configuration")
    st.caption("API Backend")

    st.code(API_URL, language=None)

    if st.button("🔄 Actualiser les données", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    st.caption("AI Data Quality Guardian")
    st.caption("Version 1.0")


# ============================================================
# HEADER
# ============================================================

st.markdown(
    '<p class="main-title">AI Data Quality Guardian</p>',
    unsafe_allow_html=True,
)

st.markdown(
    '<p class="subtitle">'
    "Surveillez, analysez et améliorez la qualité de vos données."
    "</p>",
    unsafe_allow_html=True,
)


# ============================================================
# PAGE 1 — DASHBOARD
# ============================================================

if page == "🏠 Tableau de bord":

    try:
        history = api_get(
            "/analyses",
            params={"limit": 100, "offset": 0},
        )

        analyses = history.get("results", [])

        if not analyses:
            st.info(
                "Aucune analyse disponible. "
                "Commencez par importer un fichier CSV."
            )

            if st.button("📂 Lancer ma première analyse"):
                st.info(
                    "Sélectionnez « Nouvelle analyse » dans le menu latéral."
                )

        else:
            total_analyses = history.get("total", len(analyses))

            total_rows = sum(
                item.get("total_rows", 0)
                for item in analyses
            )

            total_anomalies = sum(
                item.get("total_anomalies", 0)
                for item in analyses
            )

            average_score = sum(
                item.get("quality_score", 0)
                for item in analyses
            ) / len(analyses)

            st.markdown(
                '<p class="section-title">Vue globale</p>',
                unsafe_allow_html=True,
            )

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Analyses réalisées",
                f"{total_analyses:,}".replace(",", " "),
            )

            col2.metric(
                "Lignes analysées",
                f"{total_rows:,}".replace(",", " "),
            )

            col3.metric(
                "Anomalies détectées",
                f"{total_anomalies:,}".replace(",", " "),
            )

            col4.metric(
                "Score moyen",
                f"{average_score:.2f}/100",
            )

            st.divider()

            left, right = st.columns([1.2, 1])

            with left:
                st.markdown("### 📈 Évolution des scores")

                score_df = pd.DataFrame([
                    {
                        "Fichier": item.get("filename", "Inconnu"),
                        "Score": item.get("quality_score", 0),
                    }
                    for item in reversed(analyses)
                ])

                if not score_df.empty:
                    st.bar_chart(
                        score_df.set_index("Fichier"),
                        y="Score",
                    )

            with right:
                st.markdown("### 🧾 Dernières analyses")

                recent_df = pd.DataFrame([
                    {
                        "Fichier": item.get("filename"),
                        "Score": item.get("quality_score"),
                        "Statut": item.get("status"),
                        "Date": format_date(item.get("created_at")),
                    }
                    for item in analyses[:5]
                ])

                st.dataframe(
                    recent_df,
                    use_container_width=True,
                    hide_index=True,
                )

            st.divider()

            st.markdown("### 🕒 Activité récente")

            for item in analyses[:5]:
                score = item.get("quality_score", 0)
                status, emoji = get_quality_status(score)

                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([3, 1, 1, 2])

                    c1.markdown(
                        f"**{item.get('filename', 'Fichier inconnu')}**"
                    )

                    c2.metric("Score", f"{score:.2f}")

                    c3.markdown(f"{emoji} **{status}**")

                    c4.caption(
                        format_date(item.get("created_at"))
                    )

    except requests.RequestException as error:
        show_api_error(error)


# ============================================================
# PAGE 2 — NEW ANALYSIS
# ============================================================

elif page == "📂 Nouvelle analyse":

    st.markdown(
        '<p class="section-title">Analyser un nouveau dataset</p>',
        unsafe_allow_html=True,
    )

    st.write(
        "Importez un fichier CSV pour lancer une analyse complète "
        "de sa qualité."
    )

    uploaded_file = st.file_uploader(
        "Sélectionnez votre fichier CSV",
        type=["csv"],
        help="Taille maximale acceptée par l'API : 50 Mo.",
    )

    if uploaded_file is not None:

        st.success(f"Fichier sélectionné : {uploaded_file.name}")

        col1, col2 = st.columns(2)

        col1.metric(
            "Nom du fichier",
            uploaded_file.name,
        )

        col2.metric(
            "Taille",
            f"{uploaded_file.size / (1024 * 1024):.2f} Mo",
        )

        if st.button(
            "🚀 Lancer l'analyse",
            type="primary",
            use_container_width=True,
        ):

            try:
                with st.spinner(
                    "Analyse en cours : profilage, détection "
                    "des anomalies, scoring et intelligence artificielle..."
                ):
                    result = api_post_file(
                        "/analyze",
                        uploaded_file,
                    )

                st.success("Analyse terminée avec succès !")

                st.session_state["latest_analysis"] = result

                st.rerun()

            except requests.HTTPError as error:
                st.error("L'API a refusé la demande.")

                if error.response is not None:
                    st.code(error.response.text)

            except requests.RequestException as error:
                show_api_error(error)

    # Résultat de la dernière analyse
    result = st.session_state.get("latest_analysis")

    if result:
        st.divider()
        st.markdown("### 🎯 Résultat de l'analyse")

        score_data = result.get("scoring", {})
        score = get_score(score_data)

        quality = result.get("quality", {})

        if not quality:
            quality = result.get("validation", {})

        status, emoji = get_quality_status(score)

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Score qualité", f"{score:.2f}/100")
        col2.metric("Statut", f"{emoji} {status}")

        col3.metric(
            "Lignes",
            f"{result.get('total_rows', quality.get('total_rows', 0)):,}",
        )

        col4.metric(
            "Anomalies",
            f"{quality.get('total_anomalies', result.get('total_anomalies', 0)):,}",
        )

        st.markdown("### 🧠 Analyse générée par Gemini")

        ai_data = result.get("ai_analysis", "")

        if isinstance(ai_data, dict):
            ai_status = ai_data.get("status", "unknown")
            ai_text = ai_data.get("analysis", ai_data.get("text", ""))

            if ai_status == "success" and ai_text:
                st.markdown(ai_text)
            else:
                st.warning(
                    "L'analyse IA n'est pas disponible pour cette analyse."
                )
        elif isinstance(ai_data, str) and ai_data:
            st.markdown(ai_data)
        else:
            st.info("Aucune explication IA disponible.")

        st.caption(
            f"Identifiant de l'analyse : "
            f"{result.get('analysis_id', 'Non disponible')}"
        )


# ============================================================
# PAGE 3 — HISTORY
# ============================================================

elif page == "📊 Historique":

    st.markdown(
        '<p class="section-title">Historique des analyses</p>',
        unsafe_allow_html=True,
    )

    try:
        history = api_get(
            "/analyses",
            params={"limit": 100, "offset": 0},
        )

        analyses = history.get("results", [])

        if not analyses:
            st.info("Aucune analyse enregistrée pour le moment.")

        else:
            history_df = pd.DataFrame([
                {
                    "ID": item.get("id"),
                    "Fichier": item.get("filename"),
                    "Lignes": item.get("total_rows"),
                    "Anomalies": item.get("total_anomalies"),
                    "Score": item.get("quality_score"),
                    "Statut": item.get("status"),
                    "Date": format_date(item.get("created_at")),
                }
                for item in analyses
            ])

            st.dataframe(
                history_df.drop(columns=["ID"]),
                use_container_width=True,
                hide_index=True,
            )

            st.divider()

            st.markdown("### 🔍 Explorer une analyse")

            selected_analysis = st.selectbox(
                "Choisissez une analyse",
                analyses,
                format_func=lambda item: (
                    f"{item.get('filename')} — "
                    f"{item.get('quality_score', 0):.2f}/100 — "
                    f"{format_date(item.get('created_at'))}"
                ),
            )

            if selected_analysis:
                analysis_id = selected_analysis["id"]

                try:
                    detail = api_get(
                        f"/analyses/{analysis_id}"
                    )

                    scoring = detail.get("scoring", {})
                    score = get_score(scoring)
                    status, emoji = get_quality_status(score)

                    st.markdown("#### Résumé")

                    c1, c2, c3, c4 = st.columns(4)

                    c1.metric("Score", f"{score:.2f}/100")
                    c2.metric("Statut", f"{emoji} {status}")

                    c3.metric(
                        "Lignes",
                        f"{detail.get('total_rows', 0):,}",
                    )

                    c4.metric(
                        "Anomalies",
                        f"{detail.get('total_anomalies', 0):,}",
                    )

                    # Dimensions de qualité
                    dimensions = get_dimensions(scoring)

                    if dimensions:
                        st.markdown("#### Dimensions de qualité")

                        dimension_df = pd.DataFrame([
                            {
                                "Dimension": name.replace("_", " ").title(),
                                "Score": value,
                            }
                            for name, value in dimensions.items()
                            if isinstance(value, (int, float))
                        ])

                        if not dimension_df.empty:
                            st.bar_chart(
                                dimension_df.set_index("Dimension")
                            )

                    # Anomalies
                    st.markdown("#### 🚨 Anomalies détectées")

                    if st.button(
                        "Charger les anomalies",
                        key=f"load_{analysis_id}",
                    ):
                        with st.spinner(
                            "Récupération des anomalies..."
                        ):
                            anomalies = get_all_anomalies(analysis_id)

                        st.session_state[
                            f"anomalies_{analysis_id}"
                        ] = anomalies

                    anomalies = st.session_state.get(
                        f"anomalies_{analysis_id}"
                    )

                    if anomalies is not None:

                        if anomalies:
                            anomaly_df = pd.DataFrame(anomalies)

                            if "severity" in anomaly_df.columns:
                                severity_filter = st.multiselect(
                                    "Filtrer par gravité",
                                    sorted(
                                        anomaly_df["severity"]
                                        .dropna()
                                        .unique()
                                    ),
                                    default=sorted(
                                        anomaly_df["severity"]
                                        .dropna()
                                        .unique()
                                    ),
                                )

                                anomaly_df = anomaly_df[
                                    anomaly_df["severity"].isin(
                                        severity_filter
                                    )
                                ]

                            if "anomaly_type" in anomaly_df.columns:
                                type_filter = st.multiselect(
                                    "Filtrer par type d'anomalie",
                                    sorted(
                                        anomaly_df["anomaly_type"]
                                        .dropna()
                                        .unique()
                                    ),
                                    default=sorted(
                                        anomaly_df["anomaly_type"]
                                        .dropna()
                                        .unique()
                                    ),
                                )

                                anomaly_df = anomaly_df[
                                    anomaly_df["anomaly_type"].isin(
                                        type_filter
                                    )
                                ]

                            st.dataframe(
                                anomaly_df,
                                use_container_width=True,
                                hide_index=True,
                            )

                            if "severity" in anomaly_df.columns:
                                st.markdown("##### Répartition par gravité")

                                severity_counts = (
                                    anomaly_df["severity"]
                                    .value_counts()
                                    .rename_axis("Gravité")
                                    .to_frame("Nombre")
                                )

                                st.bar_chart(severity_counts)

                            if "anomaly_type" in anomaly_df.columns:
                                st.markdown("##### Répartition par type")

                                type_counts = (
                                    anomaly_df["anomaly_type"]
                                    .value_counts()
                                    .rename_axis("Type")
                                    .to_frame("Nombre")
                                )

                                st.bar_chart(type_counts)

                        else:
                            st.success("Aucune anomalie détectée.")

                    # Gemini
                    st.markdown("#### 🧠 Explication IA")

                    ai_analysis = detail.get("ai_analysis")

                    if ai_analysis:
                        st.markdown(ai_analysis)
                    else:
                        st.info(
                            "Aucune explication IA enregistrée."
                        )

                except requests.RequestException as error:
                    show_api_error(error)

    except requests.RequestException as error:
        show_api_error(error)
