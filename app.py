import datetime
import pandas as pd
import streamlit as st
import gspread
from google.oauth2.service_account import Credentials

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(page_title="MeepleManager - Collezione & PR", page_icon="🎲", layout="wide")

# --- STILE CSS PERSONALIZZATO (TEMA CHIARO E NITIDO) ---
st.markdown("""
<style>
    .stApp { background-color: #F7F3E8 !important; color: #2C221E !important; }
    h1, h2, h3 { color: #3E2723 !important; font-family: 'Georgia', serif; }
    [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label, .stMarkdown p {
        color: #2C221E !important;
        font-weight: 600 !important;
    }
    input, textarea, div[data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: #2C221E !important;
        border: 1px solid #B5A182 !important;
    }
    button p { color: #FFFFFF !important; }
    div[data-testid="stAlert"] p { color: #FFFFFF !important; font-weight: 700 !important; }
    div[data-testid="stSidebar"] { background-color: #2C221E !important; }
    div[data-testid="stSidebar"] * { color: #FFFDF7 !important; }
    div[data-testid="stSidebar"] button { background-color: #5D4037 !important; border: 1px solid #C8B696 !important; }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFDF7 !important;
        border: 2px solid #C8B696 !important;
        border-radius: 12px !important;
        box-shadow: 4px 4px 10px rgba(62, 39, 35, 0.12);
        padding: 15px;
        margin-bottom: 15px;
    }
    .genre-badge {
        display: inline-block; padding: 3px 10px; margin-right: 6px; margin-bottom: 6px;
        border-radius: 15px; font-size: 0.80rem; font-weight: bold; color: #FFFFFF !important;
    }
    .gen-euro { background-color: #2E7D32; }
    .gen-party { background-color: #E65100; }
    .gen-coop { background-color: #1565C0; }
    .gen-ameri { background-color: #B71C1C; }
    .gen-family { background-color: #F9A825; color: #2C221E !important; }
    .gen-card { background-color: #6A1B9A; }
    .gen-default { background-color: #5D4037; }
    .reviewer-badge {
        display: inline-block; padding: 4px 12px; border-radius: 8px;
        font-size: 0.85rem; font-weight: bold; background-color: #EFEBE9;
        border: 1px solid #8D6E63; color: #3E2723 !important; margin-bottom: 8px; margin-right: 6px;
    }
    .format-badge {
        display: inline-block; padding: 4px 12px; border-radius: 8px;
        font-size: 0.85rem; font-weight: bold; background-color: #E3F2FD;
        border: 1px solid #1976D2; color: #0D47A1 !important; margin-bottom: 8px; margin-right: 6px;
    }
    .media-ok {
        display: inline-block; padding: 3px 10px; border-radius: 8px;
        font-size: 0.82rem; font-weight: bold; background-color: #E8F5E9;
        border: 1px solid #2E7D32; color: #1B5E20 !important; margin-bottom: 8px; margin-right: 6px;
    }
    .media-no {
        display: inline-block; padding: 3px 10px; border-radius: 8px;
        font-size: 0.82rem; font-weight: bold; background-color: #FFEBEE;
        border: 1px solid #C62828; color: #B71C1C !important; margin-bottom: 8px; margin-right: 6px;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFDF7 !important; border: 2px solid #D7C4A3;
        border-radius: 10px; padding: 10px 15px;
    }
    div[data-testid="stMetric"] * { color: #2C221E !important; }
</style>
""", unsafe_allow_html=True)

# --- CONTROLLO ACCESSO CON PASSWORD ---
def verifica_login():
    if st.session_state.get("autenticato", False):
        return True
    st.title("🎲 MeepleManager — Accesso Riservato")
    st.caption("Inserisci la password della ludoteca di Federica & Nicolò")
    with st.form("login_form"):
        pwd = st.text_input("🔑 Password", type="password")
        if st.form_submit_button("Entra nello Studio"):
            if pwd == st.secrets["APP_PASSWORD"]:
                st.session_state["autenticato"] = True
                st.rerun()
            else:
                st.error("Password errata!")
    return False

if not verifica_login():
    st.stop()
# --- LISTE OPZIONI ---
GENERI_DISPONIBILI = [
    "Eurogame (Strategia)", "Party Game", "Cooperativo",
    "Ameritrash / Avventura", "Family / Introduttivo",
    "Card Game / Deck-Building", "Astratto",
    "Investigativo / Deduzione", "Per 2 Giocatori", "Espansione"
]

RECENSORI_DISPONIBILI = [
    "👩 Federica",
    "🧔 Nicolò",
    "🤝 Insieme",
    "⏳ Da assegnare"
]

STATI_LAVORO = [
    "📦 Da defustellare / Provare",
    "🎬 Sul tavolo (Foto/Video)",
    "📅 Programmato",
    "✅ Pubblicato",
    "🏠 Solo Collezione"
]

FORMATI_CONTENUTO = [
    "Non specificato / Libero",
    "📱 Reel / TikTok / Short",
    "🎥 Video Recensione YouTube",
    "📸 Post Foto / Carosello",
    "✍️ Articolo Blog / Scritto",
    "🎲 Gameplay / Unboxing"
]

PIATTAFORME_VIDEO = [
    "📱 Instagram Reel",
    "🎵 TikTok",
    "🎥 YouTube (Video / Short)",
    "📘 Facebook",
    "☁️ Google Drive (File Grezzo / Montato)"
]

COLONNE_DB = [
    "id", "titolo", "editore", "generi", "tipo_acquisizione", "stato_lavoro",
    "data_embargo", "posizione_scaffale", "link_contenuto", "immagine_url",
    "giocatori", "durata", "note", "data_inserimento", "recensore",
    "partite", "voto", "contatto_pr", "formato_richiesto",
    "foto_fatte", "video_fatto"
]

COLONNE_VIDEO = [
    "id", "titolo_video", "gioco_collegato", "piattaforma", "autore",
    "data_video", "link_video", "note_video"
]

def formatta_badge_generi(generi_str):
    if not generi_str:
        return ""
    lista = [g.strip() for g in str(generi_str).split(",") if g.strip()]
    html = ""
    for g in lista:
        classe = "gen-default"
        if "Eurogame" in g: classe = "gen-euro"
        elif "Party" in g: classe = "gen-party"
        elif "Cooperativo" in g: classe = "gen-coop"
        elif "Ameritrash" in g: classe = "gen-ameri"
        elif "Family" in g: classe = "gen-family"
        elif "Card" in g: classe = "gen-card"
        html += f'<span class="genre-badge {classe}">🎲 {g}</span>'
    return html

# --- CONNESSIONE GOOGLE SHEETS ---
@st.cache_resource
def get_spreadsheet():
    p = "".join(map(chr, [104, 116, 116, 112, 115, 58, 47, 47]))
    g = "google" + "apis" + chr(46) + "com"
    w = "www" + chr(46) + g
    s = "solar-modem-509917-t3" + chr(46) + "iam" + chr(46) + "gserviceaccount" + chr(46) + "com"
    scopes = [p + w + "/auth/spreadsheets", p + w + "/auth/drive"]
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds_dict["client_email"] = "bot-ludoteca" + chr(64) + s
    creds_dict["auth_uri"] = p + "accounts" + chr(46) + "google" + chr(46) + "com/o/oauth2/auth"
    creds_dict["token_uri"] = p + "oauth2" + chr(46) + g + "/token"
    creds_dict["auth_provider_x509_cert_url"] = p + w + "/oauth2/v1/certs"
    creds_dict["client_x509_cert_url"] = p + w + "/robot/v1/metadata/x509/bot-ludoteca%40" + s
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    client = gspread.authorize(creds)
    return client.open("MeepleManager_DB")

def get_worksheet():
    sh = get_spreadsheet()
    sheet = sh.sheet1
    prima_riga = sheet.row_values(1)
    if prima_riga != COLONNE_DB:
        sheet.update("A1:U1", [COLONNE_DB])
    return sheet

def get_video_worksheet():
    sh = get_spreadsheet()
    try:
        ws = sh.worksheet("Video_Archivio")
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title="Video_Archivio", rows=500, cols=10)
    if ws.row_values(1) != COLONNE_VIDEO:
        ws.update("A1:H1", [COLONNE_VIDEO])
    return ws

def carica_giochi():
    ws = get_worksheet()
    records = ws.get_all_records()
    if not records:
        return pd.DataFrame(columns=COLONNE_DB)
    df = pd.DataFrame(records)
    for col in COLONNE_DB:
        if col not in df.columns:
            df[col] = ""
    df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
    df["partite"] = pd.to_numeric(df["partite"], errors="coerce").fillna(0).astype(int)
    df["voto"] = pd.to_numeric(df["voto"].astype(str).str.replace(",", "."), errors="coerce").fillna(0.0)
    df["voto"] = df["voto"].apply(lambda x: x / 10.0 if x > 10.0 else x).clip(0.0, 10.0)
    df["recensore"] = df["recensore"].replace("", "⏳ Da assegnare").fillna("⏳ Da assegnare")
    df["formato_richiesto"] = df["formato_richiesto"].replace("", "Non specificato / Libero").fillna("Non specificato / Libero")
    for c_str in ["titolo", "editore", "generi", "tipo_acquisizione", "stato_lavoro", "data_embargo", "posizione_scaffale", "link_contenuto", "immagine_url", "giocatori", "durata", "note", "contatto_pr", "foto_fatte", "video_fatto"]:
        df[c_str] = df[c_str].fillna("").astype(str)
    return df.sort_values(by="id", ascending=False)

def carica_video():
    ws = get_video_worksheet()
    records = ws.get_all_records()
    if not records:
        return pd.DataFrame(columns=COLONNE_VIDEO)
    df = pd.DataFrame(records)
    for col in COLONNE_VIDEO:
        if col not in df.columns:
            df[col] = ""
    df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
    for c_str in ["titolo_video", "gioco_collegato", "piattaforma", "autore", "data_video", "link_video", "note_video"]:
        df[c_str] = df[c_str].fillna("").astype(str)
    return df.sort_values(by="id", ascending=False)
def trova_riga_sheet(ws, record_id):
    col_id = ws.col_values(1)
    for idx, val in enumerate(col_id[1:], start=2):
        if str(val).strip() == str(record_id):
            return idx
    return None

def aggiungi_gioco(dati_dict):
    ws = get_worksheet()
    df = carica_giochi()
    nuovo_id = int(df["id"].max()) + 1 if not df.empty else 1
    dati_dict["id"] = nuovo_id
    riga = [dati_dict.get(col, "") for col in COLONNE_DB]
    ws.append_row(riga, value_input_option="USER_ENTERED")

def aggiorna_rapido(gioco_id, nuovo_stato, nuovo_recensore, nuovo_link, nuova_posizione, foto_ok, video_ok):
    ws = get_worksheet()
    r = trova_riga_sheet(ws, gioco_id)
    if r:
        ws.update_cell(r, COLONNE_DB.index("stato_lavoro") + 1, nuovo_stato)
        ws.update_cell(r, COLONNE_DB.index("recensore") + 1, nuovo_recensore)
        ws.update_cell(r, COLONNE_DB.index("link_contenuto") + 1, nuovo_link)
        ws.update_cell(r, COLONNE_DB.index("posizione_scaffale") + 1, nuova_posizione)
        ws.update_cell(r, COLONNE_DB.index("foto_fatte") + 1, "Sì" if foto_ok else "No")
        ws.update_cell(r, COLONNE_DB.index("video_fatto") + 1, "Sì" if video_ok else "No")

def aggiorna_completo(gioco_id, dati_dict):
    ws = get_worksheet()
    r = trova_riga_sheet(ws, gioco_id)
    if r:
        dati_dict["id"] = gioco_id
        riga = [dati_dict.get(col, "") for col in COLONNE_DB]
        ws.update(f"A{r}:U{r}", [riga], value_input_option="USER_ENTERED")

def incrementa_partite(gioco_id):
    ws = get_worksheet()
    r = trova_riga_sheet(ws, gioco_id)
    if r:
        col_p = COLONNE_DB.index("partite") + 1
        val_attuale = ws.cell(r, col_p).value
        nuovo_val = (int(val_attuale) if val_attuale and str(val_attuale).isdigit() else 0) + 1
        ws.update_cell(r, col_p, nuovo_val)

def elimina_gioco(gioco_id):
    ws = get_worksheet()
    r = trova_riga_sheet(ws, gioco_id)
    if r:
        ws.delete_rows(r)

def aggiungi_video(dati_dict):
    ws = get_video_worksheet()
    df = carica_video()
    nuovo_id = int(df["id"].max()) + 1 if not df.empty else 1
    dati_dict["id"] = nuovo_id
    riga = [dati_dict.get(col, "") for col in COLONNE_VIDEO]
    ws.append_row(riga, value_input_option="USER_ENTERED")

def elimina_video(video_id):
    ws = get_video_worksheet()
    r = trova_riga_sheet(ws, video_id)
    if r:
        ws.delete_rows(r)

def mostra_semaforo_embargo(embargo_str):
    if not embargo_str:
        return
    try:
        data_emb = datetime.date.fromisoformat(str(embargo_str).strip())
        oggi = datetime.date.today()
        giorni_mancanti = (data_emb - oggi).days
        if giorni_mancanti > 0:
            st.error(f"🔴 EMBARGO ATTIVO fino al **{data_emb.strftime('%d/%m/%Y')}** (mancano {giorni_mancanti} giorni)")
        elif giorni_mancanti == 0:
            st.warning(f"🟡 EMBARGO SCADE OGGI (**{data_emb.strftime('%d/%m/%Y')}**) — Pubblicabile!")
        else:
            st.success(f"🟢 VIA LIBERA — Embargo terminato il {data_emb.strftime('%d/%m/%Y')}")
    except ValueError:
        st.warning(f"🔒 Data Embargo: **{embargo_str}**")

# --- INTERFACCIA UTENTE & SIDEBAR ---
st.title("🎲 MeepleManager — Ludoteca & PR Studio")
st.caption("Gestione omaggi editoriali, recensioni e collezione da tavolo (Cloud Sync)")

menu = st.sidebar.radio("🧭 Plancia di Comando", [
    "📋 Tavolo Recensioni (PR)",
    "➕ Nuovo Gioco nella Scatola",
    "📚 Scaffali & Collezione",
    "🎬 Archivio Video & Reel"
])

st.sidebar.divider()
if st.sidebar.button("🔄 Aggiorna Dati dal Cloud"):
    st.rerun()
if st.sidebar.button("🚪 Esci (Logout)"):
    st.session_state["autenticato"] = False
    st.rerun()

# ==========================================
# SEZIONE 1: AGGIUNGI NUOVO GIOCO
# ==========================================
if menu == "➕ Nuovo Gioco nella Scatola":
    st.header("📦 Registra un nuovo gioco")
    ha_embargo = st.checkbox("🔒 Il gioco ha una data di Embargo?")

    with st.form("form_gioco", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            titolo = st.text_input("Titolo del Gioco *")
            editore = st.text_input("Casa Editrice / Distributore (es. Asmodee, Cranio...)")
            contatto_pr = st.text_input("📩 Referente / Email PR (per inviare il link a fine lavoro)")
            generi_scelti = st.multiselect("Generi & Meccaniche", GENERI_DISPONIBILI)
            tipo_acq = st.selectbox("Provenienza", ["🎁 Omaggio Editore (PR)", "🛒 Acquistato", "🧪 Prototipo", "🎀 Regalo"])
            recensore = st.selectbox("Chi recensisce / prova il gioco?", RECENSORI_DISPONIBILI)
        with c2:
            stato = st.selectbox("Stato Lavoro Editoriale", STATI_LAVORO)
            formato_richiesto = st.selectbox("🎬 Formato concordato con l'Editore", FORMATI_CONTENUTO)
            data_embargo = st.date_input("Data fine Embargo", value=datetime.date.today()) if ha_embargo else None
            posizione = st.text_input("Posizione Scaffale (es. Kallax A - Ripiano 2)")
            c_gd1, c_gd2 = st.columns(2)
            with c_gd1:
                giocatori = st.text_input("Giocatori (es. 2-4)")
            with c_gd2:
                durata = st.text_input("Durata (es. 45 min)")
            c_sub1, c_sub2 = st.columns(2)
            with c_sub1:
                partite = st.number_input("Partite già giocate", min_value=0, step=1, value=0)
            with c_sub2:
                voto = st.number_input("Voto (0 = non votato)", min_value=0.0, max_value=10.0, step=0.5, value=0.0)
            c_fl1, c_fl2 = st.columns(2)
            with c_fl1:
                foto_fatte = st.checkbox("📸 Foto fatte")
            with c_fl2:
                video_fatto = st.checkbox("🎥 Video fatto")

        immagine_url = st.text_input("🖼️ URL Immagine Scatola (tasto destro su Google Immagini -> Copia indirizzo immagine)")
        link_contenuto = st.text_input("🔗 Link al Video / Post / Articolo (se già pubblicato)")
        note = st.text_area("📝 Note (Accordi con l'editore, prime impressioni, materiali...)")

        if st.form_submit_button("💾 Aggiungi alla Collezione"):
            if not titolo:
                st.error("Il titolo è obbligatorio!")
            else:
                dati_nuovi = {
                    "titolo": titolo,
                    "editore": editore,
                    "generi": ", ".join(generi_scelti),
                    "tipo_acquisizione": tipo_acq,
                    "stato_lavoro": stato,
                    "data_embargo": str(data_embargo) if data_embargo else "",
                    "posizione_scaffale": posizione,
                    "link_contenuto": link_contenuto,
                    "immagine_url": immagine_url,
                    "giocatori": giocatori,
                    "durata": durata,
                    "note": note,
                    "data_inserimento": str(datetime.date.today()),
                    "recensore": recensore,
                    "partite": int(partite),
                    "voto": float(voto),
                    "contatto_pr": contatto_pr,
                    "formato_richiesto": formato_richiesto,
                    "foto_fatte": "Sì" if foto_fatte else "No",
                    "video_fatto": "Sì" if video_fatto else "No"
                }
                aggiungi_gioco(dati_nuovi)
                st.success(f"🎲 '{titolo}' salvato su Google Sheets!")
# ==========================================
# SEZIONE 2: DASHBOARD & PIPELINE PR
# ==========================================
elif menu == "📋 Tavolo Recensioni (PR)":
    st.header("🎯 Pipeline Editoriale & Omaggi")
    df = carica_giochi()
    if df.empty:
        st.info("La ludoteca è ancora vuota! Vai su 'Nuovo Gioco nella Scatola' per iniziare.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("🎲 Totale Scatole", len(df))
        m2.metric("📦 Da Provare", len(df[df["stato_lavoro"] == "📦 Da defustellare / Provare"]))
        m3.metric("🎬 In Lavorazione", len(df[df["stato_lavoro"].isin(["🎬 Sul tavolo (Foto/Video)", "📅 Programmato"])]))
        m4.metric("✅ Pubblicati", len(df[df["stato_lavoro"] == "✅ Pubblicato"]))

        st.divider()
        f1, f2, f3 = st.columns([2, 1.5, 1.5])
        with f1:
            cerca_pr = st.text_input("🔍 Cerca gioco, editore, contatto PR o scaffale:")
        with f2:
            filtro_rec = st.multiselect("👤 Filtra per Recensore:", RECENSORI_DISPONIBILI, default=RECENSORI_DISPONIBILI)
        with f3:
            filtro_stato = st.multiselect(
                "📌 Filtra per Stato:",
                STATI_LAVORO,
                default=[s for s in STATI_LAVORO if s != "🏠 Solo Collezione"]
            )

        df_f = df.copy()
        if cerca_pr:
            mask = (
                df_f["titolo"].str.contains(cerca_pr, case=False, na=False) |
                df_f["editore"].str.contains(cerca_pr, case=False, na=False) |
                df_f["contatto_pr"].str.contains(cerca_pr, case=False, na=False) |
                df_f["posizione_scaffale"].str.contains(cerca_pr, case=False, na=False) |
                df_f["note"].str.contains(cerca_pr, case=False, na=False)
            )
            df_f = df_f[mask]
        if filtro_rec:
            df_f = df_f[df_f["recensore"].isin(filtro_rec)]
        if filtro_stato:
            df_f = df_f[df_f["stato_lavoro"].isin(filtro_stato)]

        st.caption(f"Mostrati **{len(df_f)}** giochi su {len(df)}")

        for _, row in df_f.iterrows():
            with st.container(border=True):
                col_img, col_info, col_edit = st.columns([1, 2.6, 1.8])
                with col_img:
                    if row["immagine_url"] and row["immagine_url"].startswith("http"):
                        st.image(row["immagine_url"], use_container_width=True)
                    else:
                        st.markdown("### 🎲")
                    b_p1, b_p2 = st.columns([1.2, 1])
                    with b_p1:
                        st.markdown(f"🎮 **{row['partite']}** part.")
                    with b_p2:
                        if st.button("➕1", key=f"play_{row['id']}", help="Aggiungi una partita giocata"):
                            incrementa_partite(row["id"])
                            st.rerun()
                    if row["voto"] > 0:
                        st.markdown(f"⭐ Voto: **{row['voto']}/10**")

                with col_info:
                    st.subheader(row["titolo"])
                    foto_is_ok = str(row.get("foto_fatte", "")).strip().lower() in ["sì", "si", "true", "1"]
                    video_is_ok = str(row.get("video_fatto", "")).strip().lower() in ["sì", "si", "true", "1"]

                    badges_top = f'<span class="reviewer-badge">{row["recensore"]}</span>'
                    if row["formato_richiesto"] and row["formato_richiesto"] != "Non specificato / Libero":
                        badges_top += f'<span class="format-badge">{row["formato_richiesto"]}</span>'
                    badges_top += f'<span class="{"media-ok" if foto_is_ok else "media-no"}">📸 Foto: {"Sì" if foto_is_ok else "No"}</span>'
                    badges_top += f'<span class="{"media-ok" if video_is_ok else "media-no"}">🎥 Video: {"Sì" if video_is_ok else "No"}</span>'
                    st.markdown(badges_top, unsafe_allow_html=True)

                    st.markdown(f"**Editore:** {row['editore'] or 'N/D'} | **Provenienza:** {row['tipo_acquisizione']}")
                    if row["contatto_pr"]:
                        st.markdown(f"📩 **Contatto PR:** `{row['contatto_pr']}`")
                    st.markdown(f"👥 {row['giocatori'] or '?'} gioc. | ⏱️ {row['durata'] or '?'} | 📍 **{row['posizione_scaffale'] or 'Scaffale da assegnare'}**")

                    mostra_semaforo_embargo(row["data_embargo"])
                    st.markdown(formatta_badge_generi(row["generi"]), unsafe_allow_html=True)
                    if row["note"]:
                        st.caption(f"📝 {row['note']}")
                    if row["link_contenuto"]:
                        st.markdown(f"🔗 [Apri contenuto pubblicato]({row['link_contenuto']})")

                with col_edit:
                    idx_stato = STATI_LAVORO.index(row["stato_lavoro"]) if row["stato_lavoro"] in STATI_LAVORO else 0
                    idx_rec = RECENSORI_DISPONIBILI.index(row["recensore"]) if row["recensore"] in RECENSORI_DISPONIBILI else 3
                    nuovo_rec = st.selectbox("Assegnato a", RECENSORI_DISPONIBILI, index=idx_rec, key=f"rec_{row['id']}")
                    nuovo_stato = st.selectbox("Stato", STATI_LAVORO, index=idx_stato, key=f"st_{row['id']}")
                    cf1, cf2 = st.columns(2)
                    with cf1:
                        nuova_foto = st.checkbox("📸 Foto", value=foto_is_ok, key=f"ft_{row['id']}")
                    with cf2:
                        nuovo_video = st.checkbox("🎥 Video", value=video_is_ok, key=f"vd_{row['id']}")
                    nuova_pos = st.text_input("Scaffale", value=row["posizione_scaffale"] or "", key=f"pos_{row['id']}")
                    nuovo_link = st.text_input("Link Pubblicazione", value=row["link_contenuto"] or "", key=f"lnk_{row['id']}")
                    if st.button("💾 Salva modifiche rapide", key=f"btn_{row['id']}", use_container_width=True):
                        aggiorna_rapido(row["id"], nuovo_stato, nuovo_rec, nuovo_link, nuova_pos, nuova_foto, nuovo_video)
                        st.toast("Scheda aggiornata su Google Sheets!", icon="✅")
                        st.rerun()
                # --- MODIFICA COMPLETA / ELIMINAZIONE ---
                with st.expander("✏️ Modifica scheda completa / Elimina gioco"):
                    with st.form(key=f"edit_full_{row['id']}"):
                        ec1, ec2 = st.columns(2)
                        with ec1:
                            e_titolo = st.text_input("Titolo *", value=row["titolo"])
                            e_editore = st.text_input("Editore", value=row["editore"] or "")
                            e_contatto = st.text_input("📩 Referente / Email PR", value=row["contatto_pr"] or "")
                            generi_attuali = [g.strip() for g in str(row["generi"] or "").split(",") if g.strip() in GENERI_DISPONIBILI]
                            e_generi = st.multiselect("Generi", GENERI_DISPONIBILI, default=generi_attuali)
                            opz_acq = ["🎁 Omaggio Editore (PR)", "🛒 Acquistato", "🧪 Prototipo", "🎀 Regalo"]
                            idx_acq = opz_acq.index(row["tipo_acquisizione"]) if row["tipo_acquisizione"] in opz_acq else 0
                            e_acq = st.selectbox("Provenienza", opz_acq, index=idx_acq)
                        with ec2:
                            idx_fmt = FORMATI_CONTENUTO.index(row["formato_richiesto"]) if row["formato_richiesto"] in FORMATI_CONTENUTO else 0
                            e_formato = st.selectbox("🎬 Formato concordato", FORMATI_CONTENUTO, index=idx_fmt)
                            e_embargo = st.text_input("Data Embargo (AAAA-MM-GG)", value=row["data_embargo"] or "")
                            e_giocatori = st.text_input("Giocatori", value=row["giocatori"] or "")
                            e_durata = st.text_input("Durata", value=row["durata"] or "")
                            e_partite = st.number_input("Partite giocate", min_value=0, step=1, value=int(row["partite"]))
                            e_voto = st.number_input("Voto (0-10)", min_value=0.0, max_value=10.0, step=0.5, value=float(row["voto"]))
                        e_img = st.text_input("URL Immagine", value=row["immagine_url"] or "")
                        e_note = st.text_area("Note", value=row["note"] or "")

                        b_save, b_del = st.columns([3, 1])
                        with b_save:
                            if st.form_submit_button("✅ Conferma Modifiche"):
                                dati_agg = {
                                    "titolo": e_titolo,
                                    "editore": e_editore,
                                    "generi": ", ".join(e_generi),
                                    "tipo_acquisizione": e_acq,
                                    "stato_lavoro": nuovo_stato,
                                    "data_embargo": e_embargo,
                                    "posizione_scaffale": nuova_pos,
                                    "link_contenuto": nuovo_link,
                                    "immagine_url": e_img,
                                    "giocatori": e_giocatori,
                                    "durata": e_durata,
                                    "note": e_note,
                                    "data_inserimento": row.get("data_inserimento", str(datetime.date.today())),
                                    "recensore": nuovo_rec,
                                    "partite": int(e_partite),
                                    "voto": float(e_voto),
                                    "contatto_pr": e_contatto,
                                    "formato_richiesto": e_formato,
                                    "foto_fatte": "Sì" if nuova_foto else "No",
                                    "video_fatto": "Sì" if nuovo_video else "No"
                                }
                                aggiorna_completo(row["id"], dati_agg)
                                st.success("Scheda aggiornata!")
                                st.rerun()
                        with b_del:
                            if st.form_submit_button("🗑️ Elimina", type="primary"):
                                elimina_gioco(row["id"])
                                st.warning("Gioco eliminato.")
                                st.rerun()

# ==========================================
# SEZIONE 3: SCAFFALI, RICERCA & REPORT PR
# ==========================================
elif menu == "📚 Scaffali & Collezione":
    st.header("📚 Catalogo Completo & Ricerca Avanzata")
    df = carica_giochi()
    if df.empty:
        st.info("Nessun gioco in catalogo.")
    else:
        s1, s2, s3 = st.columns([2, 1.5, 1.5])
        with s1:
            cerca_testo = st.text_input("🔍 Cerca titolo, editore, contatto PR o scaffale:")
        with s2:
            filtro_gen = st.multiselect("🎲 Filtra per Genere:", GENERI_DISPONIBILI)
        with s3:
            filtro_rec_cat = st.multiselect("👤 Filtra per Recensore:", RECENSORI_DISPONIBILI)

        df_cat = df.copy()
        if cerca_testo:
            mask = (
                df_cat["titolo"].str.contains(cerca_testo, case=False, na=False) |
                df_cat["editore"].str.contains(cerca_testo, case=False, na=False) |
                df_cat["contatto_pr"].str.contains(cerca_testo, case=False, na=False) |
                df_cat["posizione_scaffale"].str.contains(cerca_testo, case=False, na=False) |
                df_cat["note"].str.contains(cerca_testo, case=False, na=False)
            )
            df_cat = df_cat[mask]
        if filtro_gen:
            for g in filtro_gen:
                df_cat = df_cat[df_cat["generi"].str.contains(g, case=False, na=False, regex=False)]
        if filtro_rec_cat:
            df_cat = df_cat[df_cat["recensore"].isin(filtro_rec_cat)]

        colonne_tabella = [
            "titolo", "editore", "contatto_pr", "recensore", "formato_richiesto",
            "foto_fatte", "video_fatto", "stato_lavoro", "data_embargo",
            "partite", "voto", "posizione_scaffale", "link_contenuto"
        ]
        st.dataframe(df_cat[colonne_tabella], use_container_width=True, hide_index=True)

        csv_data = df_cat[colonne_tabella].to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Scarica Report PR / Catalogo (Excel CSV)",
            data=csv_data,
            file_name=f"report_ludoteca_{datetime.date.today()}.csv",
            mime="text/csv"
        )

# ==========================================
# SEZIONE 4: ARCHIVIO VIDEO & REEL
# ==========================================
elif menu == "🎬 Archivio Video & Reel":
    st.header("🎬 Archivio Video, Reel & Google Drive")
    st.caption("Conserva i link ai video pubblicati su Social/YouTube o alle cartelle su Google Drive")

    df_giochi = carica_giochi()
    lista_giochi_opz = ["— Altro / Generale —"] + (df_giochi["titolo"].tolist() if not df_giochi.empty else [])

    with st.expander("➕ Aggiungi nuovo Video all'archivio", expanded=True):
        with st.form("form_video", clear_on_submit=True):
            vc1, vc2 = st.columns(2)
            with vc1:
                v_titolo = st.text_input("Titolo del Video / Reel *")
                v_gioco = st.selectbox("🎲 Gioco da tavolo collegato", lista_giochi_opz)
                v_piattaforma = st.selectbox("📱 Piattaforma / Dove è salvato", PIATTAFORME_VIDEO)
            with vc2:
                v_autore = st.selectbox("👤 Chi ha realizzato il video?", RECENSORI_DISPONIBILI)
                v_data = st.date_input("📅 Data pubblicazione / salvataggio", value=datetime.date.today())
                v_link = st.text_input("🔗 Link del Video (YouTube, Instagram, TikTok o Google Drive) *")
            v_note = st.text_input("📝 Note brevi (es. Montaggio verticale 60s, link da girare all'editore...)")

            if st.form_submit_button("💾 Salva Video in Archivio"):
                if not v_titolo or not v_link:
                    st.error("Inserisci almeno il Titolo e il Link del video!")
                else:
                    aggiungi_video({
                        "titolo_video": v_titolo,
                        "gioco_collegato": v_gioco,
                        "piattaforma": v_piattaforma,
                        "autore": v_autore,
                        "data_video": str(v_data),
                        "link_video": v_link.strip(),
                        "note_video": v_note
                    })
                    st.success(f"🎬 Video '{v_titolo}' salvato nell'archivio!")
                    st.rerun()

    st.divider()
    df_vid = carica_video()
    if df_vid.empty:
        st.info("Nessun video ancora salvato. Usa il modulo qui sopra per archiviare il primo!")
    else:
        vf1, vf2 = st.columns([2, 1.5])
        with vf1:
            cerca_vid = st.text_input("🔍 Cerca video per titolo, gioco o nota:")
        with vf2:
            filtro_piatt = st.multiselect("📱 Filtra per Piattaforma:", PIATTAFORME_VIDEO)

        df_vf = df_vid.copy()
        if cerca_vid:
            mask_v = (
                df_vf["titolo_video"].str.contains(cerca_vid, case=False, na=False) |
                df_vf["gioco_collegato"].str.contains(cerca_vid, case=False, na=False) |
                df_vf["note_video"].str.contains(cerca_vid, case=False, na=False)
            )
            df_vf = df_vf[mask_v]
        if filtro_piatt:
            df_vf = df_vf[df_vf["piattaforma"].isin(filtro_piatt)]

        st.caption(f"Mostrati **{len(df_vf)}** video su {len(df_vid)}")

        for _, vrow in df_vf.iterrows():
            with st.container(border=True):
                cv_info, cv_player = st.columns([1.8, 1.4])
                with cv_info:
                    st.subheader(vrow["titolo_video"])
                    st.markdown(f'<span class="format-badge">{vrow["piattaforma"]}</span> <span class="reviewer-badge">{vrow["autore"]}</span>', unsafe_allow_html=True)
                    st.markdown(f"🎲 **Gioco:** {vrow['gioco_collegato']} | 📅 **Data:** {vrow['data_video']}")
                    if vrow["note_video"]:
                        st.caption(f"📝 {vrow['note_video']}")
                    st.markdown(f"🔗 [Apri link video originale]({vrow['link_video']})")
                    if st.button("🗑️ Elimina video", key=f"del_vid_{vrow['id']}"):
                        elimina_video(vrow["id"])
                        st.rerun()
                with cv_player:
                    if "youtu" in vrow["link_video"].lower():
                        st.video(vrow["link_video"])
                    else:
                        st.info("Anteprima diretta disponibile per YouTube; clicca sul link a sinistra per aprire Instagram, TikTok o Google Drive.")
