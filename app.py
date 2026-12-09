import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import time

# ---------------------------------------------------------
# 1. CONFIGURAZIONE PAGINA & STILE CSS (FIX TEMA SCURO)
# ---------------------------------------------------------
st.set_page_config(
    page_title="MeepleManager",
    page_icon="🎲",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
    <style>
    div[data-testid="stMetric"] {
        background-color: #f8f9fa !important;
        border: 1px solid #dee2e6 !important;
        padding: 15px 20px !important;
        border-radius: 12px !important;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05) !important;
    }
    div[data-testid="stMetric"] label,
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] p,
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] div {
        color: #495057 !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"],
    div[data-testid="stMetric"] [data-testid="stMetricValue"] div {
        color: #111827 !important;
        font-weight: 800 !important;
    }
    div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
        color: #198754 !important;
    }
    .game-card {
        border: 1px solid rgba(128, 128, 128, 0.25);
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }
    </style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# 1B. AUTENTICAZIONE CON APP_PASSWORD
# ---------------------------------------------------------
def check_password():
    if "APP_PASSWORD" not in st.secrets:
        return True
    if st.session_state.get("authenticated", False):
        return True

    st.title("🔒 Accesso a MeepleManager")
    pwd = st.text_input("Inserisci la password dell'app", type="password")
    if st.button("Accedi", type="primary"):
        if pwd == st.secrets["APP_PASSWORD"]:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("❌ Password errata.")
    return False

if not check_password():
    st.stop()

# ---------------------------------------------------------
# 2. CONNESSIONE A GOOGLE SHEETS
# ---------------------------------------------------------
SHEET_NAME = "MeepleManager_DB"
GAMES_WORKSHEET = "Giochi"
VIDEOS_WORKSHEET = "Archivio_Video"

GAMES_COLUMNS = [
    "Titolo", "Editore", "Anno", "Giocatori Min", "Giocatori Max",
    "Durata (min)", "Categoria", "Stato", "Voto", "Partite Giocate",
    "Foto fatte", "Video fatto", "Note"
]

VIDEOS_COLUMNS = [
    "Titolo", "Gioco", "Piattaforma", "Link", "Data", "Note"
]

@st.cache_resource
def get_gspread_client():
    scopes = [
        "https://googleapis.com",
        "https://googleapis.com"
    ]
    creds_dict = dict(st.secrets["gcp_service_account"])
    if "private_key" in creds_dict:
        creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)

def get_or_create_worksheet(spreadsheet, title, headers):
    try:
        ws = spreadsheet.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=title, rows=500, cols=len(headers))
        ws.append_row(headers)
    return ws

# ---------------------------------------------------------
# 3. FUNZIONI CRUD GOOGLE SHEETS
# ---------------------------------------------------------
def to_bool(val):
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().upper() in ["TRUE", "SI", "SÌ", "1", "YES", "VERO"]

@st.cache_data(ttl=60)
def load_games_data():
    client = get_gspread_client()
    sh = client.open(SHEET_NAME)
    try:
        ws = sh.worksheet(GAMES_WORKSHEET)
    except gspread.WorksheetNotFound:
        ws = sh.get_worksheet(0)

    records = ws.get_all_records()
    if not records:
        return pd.DataFrame(columns=GAMES_COLUMNS)

    df = pd.DataFrame(records)
    for col in GAMES_COLUMNS:
        if col not in df.columns:
            df[col] = False if col in ["Foto fatte", "Video fatto"] else ""

    df["Foto fatte"] = df["Foto fatte"].apply(to_bool)
    df["Video fatto"] = df["Video fatto"].apply(to_bool)
    df["Partite Giocate"] = pd.to_numeric(df["Partite Giocate"], errors="coerce").fillna(0).astype(int)
    df["Voto"] = pd.to_numeric(df["Voto"], errors="coerce").fillna(0.0)
    return df

@st.cache_data(ttl=60)
def load_videos_data():
    client = get_gspread_client()
    sh = client.open(SHEET_NAME)
    ws = get_or_create_worksheet(sh, VIDEOS_WORKSHEET, VIDEOS_COLUMNS)
    records = ws.get_all_records()
    if not records:
        return pd.DataFrame(columns=VIDEOS_COLUMNS)
    df = pd.DataFrame(records)
    for col in VIDEOS_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    return df

def save_games_dataframe(df):
    client = get_gspread_client()
    sh = client.open(SHEET_NAME)
    try:
        ws = sh.worksheet(GAMES_WORKSHEET)
    except gspread.WorksheetNotFound:
        ws = sh.get_worksheet(0)

    df_to_save = df.copy()
    for col in GAMES_COLUMNS:
        if col not in df_to_save.columns:
            df_to_save[col] = ""
    df_to_save = df_to_save[GAMES_COLUMNS]
    df_to_save["Foto fatte"] = df_to_save["Foto fatte"].apply(lambda x: "TRUE" if to_bool(x) else "FALSE")
    df_to_save["Video fatto"] = df_to_save["Video fatto"].apply(lambda x: "TRUE" if to_bool(x) else "FALSE")

    ws.clear()
    rows = [GAMES_COLUMNS] + df_to_save.fillna("").astype(str).values.tolist()
    ws.update(rows)
    st.cache_data.clear()

def add_game_row(game_dict):
    client = get_gspread_client()
    sh = client.open(SHEET_NAME)
    try:
        ws = sh.worksheet(GAMES_WORKSHEET)
    except gspread.WorksheetNotFound:
        ws = sh.get_worksheet(0)

    existing_headers = ws.row_values(1)
    if not existing_headers:
        ws.append_row(GAMES_COLUMNS)
        existing_headers = GAMES_COLUMNS
    else:
        for col in ["Foto fatte", "Video fatto"]:
            if col not in existing_headers:
                existing_headers.append(col)
                ws.update("1:1", [existing_headers])

    row_values = []
    for h in existing_headers:
        val = game_dict.get(h, "")
        if h in ["Foto fatte", "Video fatto"]:
            val = "TRUE" if to_bool(val) else "FALSE"
        row_values.append(str(val))

    ws.append_row(row_values)
    st.cache_data.clear()

def add_video_row(video_dict):
    client = get_gspread_client()
    sh = client.open(SHEET_NAME)
    ws = get_or_create_worksheet(sh, VIDEOS_WORKSHEET, VIDEOS_COLUMNS)
    row_values = [str(video_dict.get(col, "")) for col in VIDEOS_COLUMNS]
    ws.append_row(row_values)
    st.cache_data.clear()

def delete_video_row(row_index_in_df):
    client = get_gspread_client()
    sh = client.open(SHEET_NAME)
    ws = get_or_create_worksheet(sh, VIDEOS_WORKSHEET, VIDEOS_COLUMNS)
    ws.delete_rows(int(row_index_in_df) + 2)
    st.cache_data.clear()

# ---------------------------------------------------------
# 4. CARICAMENTO INIZIALE & SIDEBAR DI NAVIGAZIONE
# ---------------------------------------------------------
df_games = load_games_data()
df_videos = load_videos_data()

st.sidebar.title("🎲 MeepleManager")
st.sidebar.caption("Gestione Ludoteca & Content Creation")

menu = st.sidebar.radio(
    "Navigazione",
    [
        "📊 Dashboard & Schede Rapide",
        "➕ Registra Nuovo Gioco",
        "📚 Catalogo Completo",
        "🎬 Archivio Video & Reel"
    ]
)

st.sidebar.divider()
if st.sidebar.button("🔄 Sincronizza con Google Sheets", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

# ---------------------------------------------------------
# 5. INTESTAZIONE & 4 CONTATORI IN ALTO (KPI)
# ---------------------------------------------------------
st.title("🎲 MeepleManager")

tot_giochi = len(df_games)
tot_partite = int(df_games["Partite Giocate"].sum()) if not df_games.empty else 0
tot_foto = int(df_games["Foto fatte"].sum()) if not df_games.empty else 0
tot_video = int(df_games["Video fatto"].sum()) if not df_games.empty else 0

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric(label="📦 Giochi in Ludoteca", value=tot_giochi)
with col2:
    st.metric(label="🕹️ Partite Giocate", value=tot_partite)
with col3:
    st.metric(label="📸 Foto Fatte", value=f"{tot_foto} / {tot_giochi}")
with col4:
    st.metric(label="🎥 Video Fatti", value=f"{tot_video} / {tot_giochi}")

st.divider()

# ---------------------------------------------------------
# SEZIONE 1: DASHBOARD & SCHEDE RAPIDE
# ---------------------------------------------------------
if menu == "📊 Dashboard & Schede Rapide":
    st.subheader("⚡ Schede Rapide Giochi")

    if df_games.empty:
        st.info("Nessun gioco presente nel database. Vai su **➕ Registra Nuovo Gioco** per iniziare!")
    else:
        f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
        with f_col1:
            search_q = st.text_input("🔍 Cerca titolo o editore", placeholder="Es. Catan, Azul...")
        with f_col2:
            filter_media = st.selectbox(
                "Filtro Media",
                ["Tutti", "📸 Senza Foto", "🎥 Senza Video", "✅ Media Completi"]
            )
        with f_col3:
            filter_stato = st.selectbox(
                "Stato",
                ["Tutti"] + sorted(df_games["Stato"].dropna().unique().tolist())
            )

        filtered_df = df_games.copy()
        if search_q:
            mask = (
                filtered_df["Titolo"].astype(str).str.contains(search_q, case=False, na=False) |
                filtered_df["Editore"].astype(str).str.contains(search_q, case=False, na=False)
            )
