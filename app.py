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

# CSS personalizzato: forza il testo scuro nei contatori (st.metric)
# anche quando l'utente usa il tema scuro di sistema o di Streamlit
st.markdown("""
    <style>
    /* Sfondo chiaro e testo scuro forzato per i 4 contatori in alto */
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
    /* Stile card giochi */
    .game-card {
        border: 1px solid rgba(128, 128, 128, 0.25);
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }
    </style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# 2. CONNESSIONE A GOOGLE SHEETS
# ---------------------------------------------------------
SHEET_NAME = "MeepleManager_DB"
GAMES_WORKSHEET = "Giochi"         # Cambia se il primo foglio ha un altro nome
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
        # Aggiunge eventuali colonne mancanti in fondo all'intestazione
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
    # +2 perché riga 1 è l'intestazione e pandas parte da 0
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
            filtered_df = filtered_df[mask]

        if filter_media == "📸 Senza Foto":
            filtered_df = filtered_df[~filtered_df["Foto fatte"]]
        elif filter_media == "🎥 Senza Video":
            filtered_df = filtered_df[~filtered_df["Video fatto"]]
        elif filter_media == "✅ Media Completi":
            filtered_df = filtered_df[filtered_df["Foto fatte"] & filtered_df["Video fatto"]]

        if filter_stato != "Tutti":
            filtered_df = filtered_df[filtered_df["Stato"] == filter_stato]

        st.caption(f"Visualizzati **{len(filtered_df)}** giochi")

        cols = st.columns(3)
        for i, (idx, row) in enumerate(filtered_df.iterrows()):
            with cols[i % 3]:
                with st.container(border=True):
                    st.markdown(f"### {row['Titolo']}")
                    st.caption(f"🏢 {row['Editore'] or 'N/D'} • 📅 {row['Anno'] or 'N/D'} • 🏷️ {row['Categoria'] or 'Generale'}")
                    st.write(
                        f"👥 **{row['Giocatori Min']}-{row['Giocatori Max']}** gioc. | "
                        f"⏱️ **{row['Durata (min)']}** min | "
                        f"⭐ **{row['Voto']}**/10"
                    )
                    st.write(f"📌 Stato: **{row['Stato']}** | 🕹️ Partite: **{row['Partite Giocate']}**")

                    # Badge rapidi stato Foto e Video
                    b_col1, b_col2 = st.columns(2)
                    with b_col1:
                        st.markdown("📸 **Foto:** ✅ Sì" if row["Foto fatte"] else "📸 **Foto:** ❌ No")
                    with b_col2:
                        st.markdown("🎥 **Video:** ✅ Sì" if row["Video fatto"] else "🎥 **Video:** ❌ No")

                    if row["Note"]:
                        st.caption(f"📝 _{row['Note']}_")

                    # Azioni rapide direttamente dalla scheda
                    btn_c1, btn_c2, btn_c3 = st.columns(3)
                    with btn_c1:
                        if st.button("+1 Partita", key=f"play_{idx}", use_container_width=True):
                            df_games.at[idx, "Partite Giocate"] = int(row["Partite Giocate"]) + 1
                            save_games_dataframe(df_games)
                            st.rerun()
                    with btn_c2:
                        label_foto = "📸 Tolgi" if row["Foto fatte"] else "📸 Fatta"
                        if st.button(label_foto, key=f"foto_{idx}", use_container_width=True):
                            df_games.at[idx, "Foto fatte"] = not row["Foto fatte"]
                            save_games_dataframe(df_games)
                            st.rerun()
                    with btn_c3:
                        label_video = "🎥 Togli" if row["Video fatto"] else "🎥 Fatto"
                        if st.button(label_video, key=f"video_{idx}", use_container_width=True):
                            df_games.at[idx, "Video fatto"] = not row["Video fatto"]
                            save_games_dataframe(df_games)
                            st.rerun()
# ---------------------------------------------------------
# SEZIONE 2: REGISTRA NUOVO GIOCO
# ---------------------------------------------------------
elif menu == "➕ Registra Nuovo Gioco":
    st.subheader("➕ Registra un nuovo gioco in ludoteca")

    with st.form("form_nuovo_gioco", clear_on_submit=True):
        c1, c2, c3 = st.columns([2, 1, 1])
        with c1:
            titolo = st.text_input("Titolo del Gioco *", placeholder="Es. Ticket to Ride: Europa")
        with c2:
            editore = st.text_input("Editore", placeholder="Es. Days of Wonder")
        with c3:
            anno = st.number_input("Anno", min_value=1900, max_value=2030, value=2024, step=1)

        c4, c5, c6, c7 = st.columns(4)
        with c4:
            g_min = st.number_input("Giocatori Min", min_value=1, max_value=20, value=2, step=1)
        with c5:
            g_max = st.number_input("Giocatori Max", min_value=1, max_value=99, value=4, step=1)
        with c6:
            durata = st.number_input("Durata (min)", min_value=5, max_value=600, value=45, step=5)
        with c7:
            categoria = st.selectbox(
                "Categoria",
                ["Family", "Eurogame", "Party Game", "Cooperativo", "Card Game", "Strategia", "Astratto", "Altro"]
            )

        c8, c9, c10 = st.columns(3)
        with c8:
            stato = st.selectbox("Stato", ["In Collezione", "Da Provare", "Wishlist", "Prestato", "Venduto"])
        with c9:
            voto = st.slider("Voto personale", min_value=0.0, max_value=10.0, value=7.5, step=0.5)
        with c10:
            partite = st.number_input("Partite già giocate", min_value=0, max_value=1000, value=0, step=1)

        st.markdown("#### 🎬 Stato Contenuti Multimediali")
        m_col1, m_col2 = st.columns(2)
        with m_col1:
            foto_fatte = st.checkbox("📸 Foto fatte", value=False)
        with m_col2:
            video_fatto = st.checkbox("🎥 Video fatto", value=False)

        note = st.text_area("Note / Espansioni / Impressioni", placeholder="Appunti sul gioco o idee per i contenuti...")

        submitted = st.form_submit_button("💾 Salva Gioco su Google Sheets", type="primary", use_container_width=True)

        if submitted:
            if not titolo.strip():
                st.error("⚠️ Inserisci almeno il **Titolo del Gioco**.")
            else:
                nuovo_gioco = {
                    "Titolo": titolo.strip(),
                    "Editore": editore.strip(),
                    "Anno": anno,
                    "Giocatori Min": g_min,
                    "Giocatori Max": g_max,
                    "Durata (min)": durata,
                    "Categoria": categoria,
                    "Stato": stato,
                    "Voto": voto,
                    "Partite Giocate": partite,
                    "Foto fatte": foto_fatte,
                    "Video fatto": video_fatto,
                    "Note": note.strip()
                }
                with st.spinner("Salvataggio su MeepleManager_DB in corso..."):
                    add_game_row(nuovo_gioco)
                st.success(f"✅ **{titolo}** aggiunto con successo!")
                time.sleep(1)
                st.rerun()

# ---------------------------------------------------------
# SEZIONE 3: CATALOGO COMPLETO (TABELLA MODIFICABILE)
# ---------------------------------------------------------
elif menu == "📚 Catalogo Completo":
    st.subheader("📚 Catalogo Completo & Modifica Rapida")
    st.caption("Modifica direttamente le celle (inclusi i flag 📸 Foto fatte e 🎥 Video fatto) e clicca su **Salva Modifiche**.")

    if df_games.empty:
        st.info("Nessun gioco nel catalogo.")
    else:
        edited_df = st.data_editor(
            df_games,
            use_container_width=True,
            num_rows="dynamic",
            column_config={
                "Foto fatte": st.column_config.CheckboxColumn("📸 Foto fatte", default=False),
                "Video fatto": st.column_config.CheckboxColumn("🎥 Video fatto", default=False),
                "Voto": st.column_config.NumberColumn("Voto", min_value=0.0, max_value=10.0, step=0.5),
                "Partite Giocate": st.column_config.NumberColumn("Partite", min_value=0, step=1),
                "Link": st.column_config.LinkColumn("Link")
            },
            key="editor_catalogo"
        )

        if st.button("💾 Salva Modifiche sul Foglio Google", type="primary"):
            with st.spinner("Aggiornamento Google Sheets..."):
                save_games_dataframe(edited_df)
            st.success("✅ Database aggiornato con successo!")
            time.sleep(1)
            st.rerun()
# ---------------------------------------------------------
# SEZIONE 4: NUOVA SEZIONE ARCHIVIO VIDEO & REEL
# ---------------------------------------------------------
elif menu == "🎬 Archivio Video & Reel":
    st.subheader("🎬 Archivio Video & Reel")
    st.caption("Cataloga e consulta tutti i link dei tuoi contenuti su **YouTube**, **Instagram**, **TikTok** e **Google Drive**.")

    # Form per aggiungere un nuovo video/reel
    with st.expander("➕ Aggiungi nuovo Video / Reel all'archivio", expanded=True):
        with st.form("form_nuovo_video", clear_on_submit=True):
            v_col1, v_col2, v_col3 = st.columns([2, 1.5, 1])
            with v_col1:
                v_titolo = st.text_input("Titolo Video / Reel *", placeholder="Es. Unboxing & Tutorial Rapido")
            with v_col2:
                lista_giochi = ["Generale / Altro"] + sorted(df_games["Titolo"].dropna().unique().tolist()) if not df_games.empty else ["Generale / Altro"]
                v_gioco = st.selectbox("Gioco Collegato", lista_giochi)
            with v_col3:
                v_piattaforma = st.selectbox(
                    "Piattaforma *",
                    ["YouTube", "Instagram", "TikTok", "Google Drive"]
                )

            v_col4, v_col5 = st.columns([2.5, 1])
            with v_col4:
                v_link = st.text_input("URL / Link del contenuto *", placeholder="https://...")
            with v_col5:
                v_data = st.date_input("Data pubblicazione/caricamento", value=datetime.today())

            v_note = st.text_input("Note / Hashtag / Stato montaggio", placeholder="Es. Reel 60s, copertina pronta...")

            v_submit = st.form_submit_button("📥 Salva nell'Archivio Video", type="primary", use_container_width=True)

            if v_submit:
                if not v_titolo.strip() or not v_link.strip():
                    st.error("⚠️ Inserisci sia il **Titolo** che il **Link** del video.")
                else:
                    nuovo_video = {
                        "Titolo": v_titolo.strip(),
                        "Gioco": v_gioco,
                        "Piattaforma": v_piattaforma,
                        "Link": v_link.strip(),
                        "Data": v_data.strftime("%Y-%m-%d"),
                        "Note": v_note.strip()
                    }
                    with st.spinner("Salvataggio link su Google Sheets..."):
                        add_video_row(nuovo_video)
                    st.success(f"✅ Video **{v_titolo}** salvato nell'archivio!")
                    time.sleep(1)
                    st.rerun()

    st.divider()

    # Filtri e visualizzazione Archivio Video
    if df_videos.empty:
        st.info("📭 Nessun video o reel ancora salvato. Usa il modulo qui sopra per aggiungere il primo link!")
    else:
        # Contatori rapidi per piattaforma
        p_counts = df_videos["Piattaforma"].value_counts()
        pc1, pc2, pc3, pc4 = st.columns(4)
        pc1.metric("▶️ YouTube", int(p_counts.get("YouTube", 0)))
        pc2.metric("📸 Instagram", int(p_counts.get("Instagram", 0)))
        pc3.metric("🎵 TikTok", int(p_counts.get("TikTok", 0)))
        pc4.metric("📁 Google Drive", int(p_counts.get("Google Drive", 0)))

        st.markdown("### 🗂️ Elenco Contenuti Catalogati")

        vf1, vf2 = st.columns([1, 2])
        with vf1:
            filtro_piattaforma = st.multiselect(
                "Filtra per Piattaforma",
                ["YouTube", "Instagram", "TikTok", "Google Drive"],
                default=["YouTube", "Instagram", "TikTok", "Google Drive"]
            )
        with vf2:
            cerca_video = st.text_input("🔍 Cerca per titolo, gioco o nota", placeholder="Cerca nell'archivio video...")

        df_v_filtered = df_videos[df_videos["Piattaforma"].isin(filtro_piattaforma)].copy()
        if cerca_video:
            v_mask = (
                df_v_filtered["Titolo"].astype(str).str.contains(cerca_video, case=False, na=False) |
                df_v_filtered["Gioco"].astype(str).str.contains(cerca_video, case=False, na=False) |
                df_v_filtered["Note"].astype(str).str.contains(cerca_video, case=False, na=False)
            )
            df_v_filtered = df_v_filtered[v_mask]

        # Icone per piattaforma
        platform_icons = {
            "YouTube": "▶️ YouTube",
            "Instagram": "📸 Instagram",
            "TikTok": "🎵 TikTok",
            "Google Drive": "📁 Google Drive"
        }

        for idx, v_row in df_v_filtered.iterrows():
            with st.container(border=True):
                vc1, vc2, vc3 = st.columns([3, 1.2, 0.8])
                with vc1:
                    badge_piatt = platform_icons.get(v_row["Piattaforma"], v_row["Piattaforma"])
                    st.markdown(f"**{v_row['Titolo']}** — `{badge_piatt}`")
                    st.caption(f"🎲 Gioco: **{v_row['Gioco']}** | 📅 Data: **{v_row['Data']}**")
                    if v_row["Note"]:
                        st.write(f"📝 {v_row['Note']}")
                with vc2:
                    st.link_button("🔗 Apri Contenuto", url=str(v_row["Link"]), use_container_width=True)
                with vc3:
                    if st.button("🗑️ Elimina", key=f"del_vid_{idx}", use_container_width=True):
                        delete_video_row(idx)
                        st.toast("Video rimosso dall'archivio.")
                        time.sleep(0.8)
                        st.rerun()
