import os
import requests
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from datetime import datetime


# ============================================================
# CONFIGURATION
# ============================================================

API_URL = os.getenv(
    "API_URL",
    "http://127.0.0.1:8000/api/v1"
)

API_BASE_URL = API_URL.rsplit("/api/v1", 1)[0].rstrip("/")

MAX_FILE_SIZE = 50 * 1024 * 1024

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

        .footer {
            color: #94A3B8;
            font-size: 0.8rem;
            text-align: center;
            padding-top: 25px;
        }

        div[data-testid="stFileUploader"] {
            background-color: white;
            border-radius: 12px;
            padding: 15px;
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
    """Envoie un fichier CSV à l'API FastAPI."""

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


def check_api_status():
    """Vérifie si le backend FastAPI est accessible."""

    try:
        response = requests.get(
            f"{API_BASE_URL}/docs",
            timeout=3,
        )

        return response.status_code == 200

    except requests.RequestException:
        return False


def get_all_anomalies(analysis_id):
    """Récupère toutes les anomalies avec pagination."""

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

        batch = data.get(
            "results",
            data.get("anomalies", []),
        )

        anomalies.extend(batch)

        total = data.get(
            "total",
            len(anomalies),
        )

        if not batch or len(anomalies) >= total:
            break

        offset += limit

    return anomalies


# ============================================================
# DATA HELPERS
# ============================================================

def get_score(scoring):

    return scoring.get(
        "overall_score",
        scoring.get(
            "quality_score",
            scoring.get("score", 0),
        ),
    )


def get_dimensions(scoring):

    dimensions = scoring.get(
        "dimensions",
        scoring.get(
            "dimension_scores",
            {},
        ),
    )

    if not isinstance(dimensions, dict):
        return {}

    normalized = {}

    for name, value in dimensions.items():

        if isinstance(value, dict):
            value = value.get(
                "score",
                value.get("value"),
            )

        try:
            normalized[name] = float(value)
        except (ValueError, TypeError):
            continue

    return normalized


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

        date = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        return date.strftime(
            "%d/%m/%Y à %H:%M"
        )

    except (ValueError, AttributeError):
        return str(value)


def show_api_error(error):

    st.error(
        "Impossible de communiquer avec FastAPI. "
        "Vérifie que le backend est démarré."
    )

    with st.expander("Détails techniques"):
        st.code(str(error))


# ============================================================
# CHART HELPERS
# ============================================================

def create_gauge(score):

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number={
                "suffix": "/100",
                "font": {
                    "size": 38,
                    "color": "#173B70",
                },
            },
            title={
                "text": "Score global de qualité",
                "font": {
                    "size": 18,
                },
            },
            gauge={
                "axis": {
                    "range": [0, 100],
                    "tickwidth": 1,
                },
                "bar": {
                    "color": "#2563EB",
                },
                "bgcolor": "white",
                "steps": [
                    {
                        "range": [0, 70],
                        "color": "#FEE2E2",
                    },
                    {
                        "range": [70, 85],
                        "color": "#FEF3C7",
                    },
                    {
                        "range": [85, 95],
                        "color": "#DBEAFE",
                    },
                    {
                        "range": [95, 100],
                        "color": "#DCFCE7",
                    },
                ],
            },
        )
    )

    fig.update_layout(
        height=280,
        margin=dict(
            l=20,
            r=20,
            t=70,
            b=20,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
    )

    return fig


def create_severity_chart(anomalies):

    df = pd.DataFrame(anomalies)

    if df.empty or "severity" not in df.columns:
        return None

    counts = (
        df["severity"]
        .value_counts()
        .rename_axis("Gravité")
        .reset_index(name="Nombre")
    )

    colors = {
        "CRITICAL": "#DC2626",
        "HIGH": "#F97316",
        "MEDIUM": "#EAB308",
        "LOW": "#22C55E",
    }

    fig = px.pie(
        counts,
        names="Gravité",
        values="Nombre",
        hole=0.55,
        color="Gravité",
        color_discrete_map=colors,
    )

    fig.update_layout(
        height=330,
        margin=dict(
            l=10,
            r=10,
            t=20,
            b=20,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
    )

    return fig


def create_anomaly_type_chart(anomalies):

    df = pd.DataFrame(anomalies)

    if df.empty or "anomaly_type" not in df.columns:
        return None

    counts = (
        df["anomaly_type"]
        .value_counts()
        .reset_index()
    )

    counts.columns = [
        "Type",
        "Nombre",
    ]

    fig = px.bar(
        counts.sort_values("Nombre"),
        x="Nombre",
        y="Type",
        orientation="h",
        text="Nombre",
        color="Nombre",
        color_continuous_scale="Blues",
    )

    fig.update_layout(
        height=400,
        margin=dict(
            l=10,
            r=10,
            t=20,
            b=20,
        ),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
    )

    return fig


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.markdown("# 🛡️ Data Guardian")

    st.caption(
        "AI-powered Data Quality Platform"
    )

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

    st.code(
        API_URL,
        language=None,
    )

    if check_api_status():
        st.success("🟢 API en ligne")
    else:
        st.error("🔴 API indisponible")

    if st.button(
        "🔄 Actualiser les données",
        use_container_width=True,
    ):

        st.session_state.pop(
            "dashboard_anomalies",
            None,
        )

        st.session_state.pop(
            "latest_analysis",
            None,
        )

        st.rerun()

    st.divider()

    st.caption("AI Data Quality Guardian")
    st.caption("Version 1.0")


# ============================================================
# HEADER
# ============================================================

st.markdown(
    '<p class="main-title">'
    'AI Data Quality Guardian'
    '</p>',
    unsafe_allow_html=True,
)

st.markdown(
    '<p class="subtitle">'
    'Surveillez, analysez et améliorez la qualité de vos données.'
    '</p>',
    unsafe_allow_html=True,
)


# ============================================================
# PAGE 1 — DASHBOARD
# ============================================================

if page == "🏠 Tableau de bord":

    try:

        history = api_get(
            "/analyses",
            params={
                "limit": 100,
                "offset": 0,
            },
        )

        analyses = history.get(
            "results",
            [],
        )

        if not analyses:

            st.info(
                "Aucune analyse disponible. "
                "Commencez par importer un fichier CSV."
            )

        else:

            total_analyses = history.get(
                "total",
                len(analyses),
            )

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

            st.caption(
                "Les lignes, anomalies et scores moyens "
                "correspondent aux 100 analyses les plus récentes chargées."
            )

            st.divider()

            # DERNIERE ANALYSE

            latest = analyses[0]
            latest_id = latest["id"]

            detail = api_get(
                f"/analyses/{latest_id}"
            )

            scoring = detail.get(
                "scoring",
                {},
            )

            score = float(
                get_score(scoring) or 0
            )

            status, emoji = get_quality_status(score)

            st.markdown(
                "### 🎯 Qualité du dernier dataset"
            )

            left, right = st.columns([1, 1.5])

            with left:

                st.plotly_chart(
                    create_gauge(score),
                    use_container_width=True,
                    key="dashboard_gauge",
                )

                st.markdown(
                    f"### {emoji} {status}"
                )

            with right:

                st.markdown(
                    "#### 📊 Dimensions de qualité"
                )

                dimensions = get_dimensions(scoring)

                if dimensions:

                    dimension_df = pd.DataFrame(
                        [
                            {
                                "Dimension": name.replace(
                                    "_",
                                    " ",
                                ).title(),
                                "Score": value,
                            }
                            for name, value in dimensions.items()
                        ]
                    )

                    st.bar_chart(
                        dimension_df.set_index("Dimension"),
                        y="Score",
                        horizontal=True,
                    )

                else:

                    st.info(
                        "Les dimensions de qualité ne sont pas "
                        "disponibles dans cette réponse API."
                    )

            st.divider()

            # ANOMALIES

            st.markdown(
                "### 🚨 Analyse des anomalies"
            )

            if st.button(
                "Charger la répartition des anomalies",
                key="load_dashboard_anomalies",
            ):

                try:

                    with st.spinner(
                        "Récupération des anomalies..."
                    ):

                        st.session_state[
                            "dashboard_anomalies"
                        ] = get_all_anomalies(latest_id)

                except requests.RequestException as error:

                    show_api_error(error)

            anomalies = st.session_state.get(
                "dashboard_anomalies"
            )

            if anomalies is not None:

                chart1, chart2 = st.columns(2)

                with chart1:

                    st.markdown(
                        "#### Répartition par gravité"
                    )

                    severity_fig = create_severity_chart(
                        anomalies
                    )

                    if severity_fig:

                        st.plotly_chart(
                            severity_fig,
                            use_container_width=True,
                            key="dashboard_severity",
                        )

                    else:

                        st.info(
                            "Aucune donnée de gravité disponible."
                        )

                with chart2:

                    st.markdown(
                        "#### Répartition par catégorie"
                    )

                    type_fig = create_anomaly_type_chart(
                        anomalies
                    )

                    if type_fig:

                        st.plotly_chart(
                            type_fig,
                            use_container_width=True,
                            key="dashboard_types",
                        )

                    else:

                        st.info(
                            "Aucune catégorie d'anomalie disponible."
                        )

            st.divider()

            # HISTORIQUE RECENT

            left, right = st.columns(
                [1.2, 1]
            )

            with left:

                st.markdown(
                    "### 📈 Évolution des scores"
                )

                score_df = pd.DataFrame(
                    [
                        {
                            "Fichier": item.get(
                                "filename",
                                "Inconnu",
                            ),
                            "Score": item.get(
                                "quality_score",
                                0,
                            ),
                        }
                        for item in reversed(analyses)
                    ]
                )

                if not score_df.empty:

                    st.bar_chart(
                        score_df.set_index("Fichier"),
                        y="Score",
                    )

            with right:

                st.markdown(
                    "### 🧾 Dernières analyses"
                )

                recent_df = pd.DataFrame(
                    [
                        {
                            "Fichier": item.get("filename"),
                            "Score": item.get("quality_score"),
                            "Statut": item.get("status"),
                            "Date": format_date(
                                item.get("created_at")
                            ),
                        }
                        for item in analyses[:5]
                    ]
                )

                st.dataframe(
                    recent_df,
                    use_container_width=True,
                    hide_index=True,
                )

            st.divider()

            st.markdown(
                "### 🕒 Activité récente"
            )

            for item in analyses[:5]:

                item_score = item.get(
                    "quality_score",
                    0,
                )

                item_status, item_emoji = get_quality_status(
                    item_score
                )

                with st.container(border=True):

                    c1, c2, c3, c4 = st.columns(
                        [3, 1, 1, 2]
                    )

                    c1.markdown(
                        f"**{item.get('filename', 'Fichier inconnu')}**"
                    )

                    c2.metric(
                        "Score",
                        f"{item_score:.2f}",
                    )

                    c3.markdown(
                        f"{item_emoji} **{item_status}**"
                    )

                    c4.caption(
                        format_date(
                            item.get("created_at")
                        )
                    )

    except requests.RequestException as error:

        show_api_error(error)


# ============================================================
# PAGE 2 — NEW ANALYSIS
# ============================================================

elif page == "📂 Nouvelle analyse":

    st.markdown(
        '<p class="section-title">'
        'Analyser un nouveau dataset'
        '</p>',
        unsafe_allow_html=True,
    )

    st.write(
        "Importez un fichier CSV pour lancer une analyse complète "
        "de sa qualité."
    )

    uploaded_file = st.file_uploader(
        "Sélectionnez votre fichier CSV",
        type=["csv"],
        help="Taille maximale acceptée : 50 Mo.",
    )

    if uploaded_file is not None:

        st.success(
            f"Fichier sélectionné : {uploaded_file.name}"
        )

        col1, col2 = st.columns(2)

        col1.metric(
            "Nom du fichier",
            uploaded_file.name,
        )

        col2.metric(
            "Taille",
            f"{uploaded_file.size / (1024 * 1024):.2f} Mo",
        )

        if uploaded_file.size > MAX_FILE_SIZE:

            st.error(
                "Le fichier dépasse la limite de 50 Mo."
            )

        elif st.button(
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

                st.session_state[
                    "latest_analysis"
                ] = result

                st.success(
                    "Analyse terminée avec succès !"
                )

            except requests.HTTPError as error:

                st.error(
                    "L'API a refusé la demande."
                )

                if error.response is not None:

                    st.code(
                        error.response.text
                    )

            except requests.RequestException as error:

                show_api_error(error)

    result = st.session_state.get(
        "latest_analysis"
    )

    if result:

        st.divider()

        st.markdown(
            "### 🎯 Résultat de l'analyse"
        )

        score_data = result.get(
            "scoring",
            {},
        )

        score = float(
            get_score(score_data) or 0
        )

        quality = result.get(
            "quality",
            result.get("validation", {}),
        )

        status, emoji = get_quality_status(score)

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Score qualité",
            f"{score:.2f}/100",
        )

        col2.metric(
            "Statut",
            f"{emoji} {status}",
        )

        col3.metric(
            "Lignes",
            f"{result.get('total_rows', quality.get('total_rows', 0)):,}",
        )

        col4.metric(
            "Anomalies",
            f"{quality.get('total_anomalies', result.get('total_anomalies', 0)):,}",
        )

        st.markdown(
            "### 🧠 Analyse générée par Gemini"
        )

        ai_data = result.get(
            "ai_analysis",
            "",
        )

        if isinstance(ai_data, dict):

            ai_status = ai_data.get(
                "status",
                "unknown",
            )

            ai_text = ai_data.get(
                "analysis",
                ai_data.get("text", ""),
            )

            if ai_status == "success" and ai_text:

                st.markdown(ai_text)

            elif ai_text:

                st.warning(ai_text)

            else:

                st.warning(
                    "L'analyse IA n'est pas disponible."
                )

        elif isinstance(ai_data, str) and ai_data:

            st.markdown(ai_data)

        else:

            st.info(
                "Aucune explication IA disponible."
            )

        st.caption(
            "Identifiant de l'analyse : "
            f"{result.get('analysis_id', 'Non disponible')}"
        )


# ============================================================
# PAGE 3 — HISTORY
# ============================================================

elif page == "📊 Historique":

    st.markdown(
        '<p class="section-title">'
        'Historique des analyses'
        '</p>',
        unsafe_allow_html=True,
    )

    try:

        history = api_get(
            "/analyses",
            params={
                "limit": 100,
                "offset": 0,
            },
        )

        analyses = history.get(
            "results",
            [],
        )

        if not analyses:

            st.info(
                "Aucune analyse enregistrée pour le moment."
            )

        else:

            history_df = pd.DataFrame(
                [
                    {
                        "ID": item.get("id"),
                        "Fichier": item.get("filename"),
                        "Lignes": item.get("total_rows"),
                        "Anomalies": item.get("total_anomalies"),
                        "Score": item.get("quality_score"),
                        "Statut": item.get("status"),
                        "Date": format_date(
                            item.get("created_at")
                        ),
                    }
                    for item in analyses
                ]
            )

            st.dataframe(
                history_df.drop(
                    columns=["ID"]
                ),
                use_container_width=True,
                hide_index=True,
            )

            st.divider()

            st.markdown(
                "### 🔍 Explorer une analyse"
            )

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

                detail = api_get(
                    f"/analyses/{analysis_id}"
                )

                scoring = detail.get(
                    "scoring",
                    {},
                )

                score = float(
                    get_score(scoring) or 0
                )

                status, emoji = get_quality_status(
                    score
                )

                st.markdown(
                    "#### Résumé"
                )

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "Score",
                    f"{score:.2f}/100",
                )

                c2.metric(
                    "Statut",
                    f"{emoji} {status}",
                )

                c3.metric(
                    "Lignes",
                    f"{detail.get('total_rows', 0):,}",
                )

                c4.metric(
                    "Anomalies",
                    f"{detail.get('total_anomalies', 0):,}",
                )

                dimensions = get_dimensions(
                    scoring
                )

                if dimensions:

                    st.markdown(
                        "#### Dimensions de qualité"
                    )

                    dimension_df = pd.DataFrame(
                        [
                            {
                                "Dimension": name.replace(
                                    "_",
                                    " ",
                                ).title(),
                                "Score": value,
                            }
                            for name, value in dimensions.items()
                        ]
                    )

                    st.bar_chart(
                        dimension_df.set_index("Dimension"),
                        y="Score",
                        horizontal=True,
                    )

                st.markdown(
                    "#### 🚨 Anomalies détectées"
                )

                if st.button(
                    "Charger les anomalies",
                    key=f"load_{analysis_id}",
                ):

                    try:

                        with st.spinner(
                            "Récupération des anomalies..."
                        ):

                            st.session_state[
                                f"anomalies_{analysis_id}"
                            ] = get_all_anomalies(
                                analysis_id
                            )

                    except requests.RequestException as error:

                        show_api_error(error)

                anomalies = st.session_state.get(
                    f"anomalies_{analysis_id}"
                )

                if anomalies is not None:

                    if anomalies:

                        anomaly_df = pd.DataFrame(
                            anomalies
                        )

                        if "severity" in anomaly_df.columns:

                            severities = sorted(
                                anomaly_df["severity"]
                                .dropna()
                                .unique()
                            )

                            severity_filter = st.multiselect(
                                "Filtrer par gravité",
                                severities,
                                default=severities,
                                key=f"severity_{analysis_id}",
                            )

                            anomaly_df = anomaly_df[
                                anomaly_df["severity"].isin(
                                    severity_filter
                                )
                            ]

                        if "anomaly_type" in anomaly_df.columns:

                            types = sorted(
                                anomaly_df["anomaly_type"]
                                .dropna()
                                .unique()
                            )

                            type_filter = st.multiselect(
                                "Filtrer par type",
                                types,
                                default=types,
                                key=f"type_{analysis_id}",
                            )

                            anomaly_df = anomaly_df[
                                anomaly_df["anomaly_type"].isin(
                                    type_filter
                                )
                            ]

                        st.caption(
                            f"{len(anomaly_df):,} anomalie(s) "
                            "correspondent aux filtres."
                        )

                        st.dataframe(
                            anomaly_df,
                            use_container_width=True,
                            hide_index=True,
                        )

                        if "severity" in anomaly_df.columns:

                            st.markdown(
                                "##### Répartition par gravité"
                            )

                            severity_fig = create_severity_chart(
                                anomaly_df.to_dict("records")
                            )

                            if severity_fig:

                                st.plotly_chart(
                                    severity_fig,
                                    use_container_width=True,
                                    key=f"severity_chart_{analysis_id}",
                                )

                        if "anomaly_type" in anomaly_df.columns:

                            st.markdown(
                                "##### Répartition par type"
                            )

                            type_fig = create_anomaly_type_chart(
                                anomaly_df.to_dict("records")
                            )

                            if type_fig:

                                st.plotly_chart(
                                    type_fig,
                                    use_container_width=True,
                                    key=f"type_chart_{analysis_id}",
                                )

                    else:

                        st.success(
                            "Aucune anomalie détectée."
                        )

                st.markdown(
                    "#### 🧠 Explication IA"
                )

                ai_analysis = detail.get(
                    "ai_analysis"
                )

                if ai_analysis:

                    st.markdown(
                        ai_analysis
                    )

                else:

                    st.info(
                        "Aucune explication IA enregistrée."
                    )

    except requests.RequestException as error:

        show_api_error(error)


# ============================================================
# FOOTER
# ============================================================

st.markdown(
    """
    <div class="footer">
        AI Data Quality Guardian · Built with Python,
        FastAPI, PostgreSQL, Streamlit and Gemini AI
    </div>
    """,
    unsafe_allow_html=True,
)