import streamlit as st
import pandas as pd
import networkx as nx
import altair as alt
from pyvis.network import Network
import itertools
import streamlit.components.v1 as components
import os
import re

# ==========================================
# 1. KONFIGURASI HALAMAN WEB
# ==========================================
st.set_page_config(
    page_title="Genshin Lore Explorer",
    page_icon="🔮",
    layout="wide"
)
# --- TAMBAHAN: CSS HACK BUAT KURSOR ---
st.markdown("""
    <style>
    /* Paksa kursor jadi 'tangan' (pointer) saat hover di Dropdown/Selectbox */
    div[data-baseweb="select"] > div {
        cursor: pointer !important;
    }
    /* Biar ikon panah kecilnya juga ikut berubah */
    div[data-baseweb="select"] svg {
        cursor: pointer !important;
    }
    </style>
""", unsafe_allow_html=True)

# Judul & Header
st.title("🔮 Genshin Impact Lore & Relation Explorer")
st.markdown("### Sistem Tanya Jawab Lore Archon Quest Fontaine Berbasis Knowledge Graph")
st.divider()

# ==========================================
# 2. FUNGSI LOAD DATA (VERSI ANTI-AMBIGU & REGEX)
# ==========================================
@st.cache_data
def load_data():
    # A. Load Kamus (Excel)
    try:
        df_kamus = pd.read_excel('kamus_ner_fixed.xlsx')
        
        # Normalisasi
        df_kamus.columns = df_kamus.columns.str.strip().str.lower()
        df_kamus['text'] = df_kamus['text'].str.strip()
        df_kamus['description'] = df_kamus['description'].str.strip()
        
        kamus_deskripsi = dict(zip(df_kamus['text'], df_kamus['description']))
        kamus_label = dict(zip(df_kamus['text'], df_kamus['label']))
        list_entity = sorted(df_kamus['text'].unique().tolist())
        
    except Exception as e:
        st.error(f"Error loading Excel: {e}")
        return None, None, None, None, None

    # B. Load Teks Dialog & Bangun Graf
    try:
        with open('full_fontaine.txt', 'r', encoding='utf-8') as f:
            full_text = f.read()
            
        lines = full_text.split('\n')
        relationships = []
        entity_keys = list(kamus_label.keys())
        
        # --- PERBAIKAN: Pre-compile Regex biar Cepat & Akurat ---
        # Kita bikin pola pencarian kata utuh (\bkata\b)
        # Ini mencegah "Fonta" terdeteksi di dalam "Fontaine"
        patterns = {}
        for entity in entity_keys:
            # \b artinya batas kata (Word Boundary)
            patterns[entity] = re.compile(rf"\b{re.escape(entity)}\b")

        for line in lines:
            if not line.strip(): continue
            
            found = []
            for entity, pattern in patterns.items():
                # Cek pake Regex: Apakah kata ini muncul sebagai KATA UTUH?
                if pattern.search(line):
                    found.append(entity)
            
            found = list(set(found))
            if len(found) > 1:
                for pair in itertools.combinations(found, 2):
                    relationships.append({'Source': pair[0], 'Target': pair[1]})
        
        if relationships:
            df_rel = pd.DataFrame(relationships)
            df_rel = df_rel.groupby(['Source', 'Target']).size().reset_index(name='Weight')
            G = nx.from_pandas_edgelist(df_rel, 'Source', 'Target', 'Weight')
        else:
            G = nx.Graph()
            
    except Exception as e:
        st.error(f"Error processing Text/Graph: {e}")
        return None, None, None, None, None

    return kamus_deskripsi, kamus_label, list_entity, G, df_rel

# Load Data Sekali Saja di Awal
kamus_deskripsi, kamus_label, list_entity, G, df_rel = load_data()

# ==========================================
# 3. SIDEBAR (PENCARIAN & GLOBAL STATS)
# ==========================================
with st.sidebar:
    st.header("🔍 Cari Entitas")
    
    # Dropdown Search
    selected_entity = st.selectbox(
        "Pilih Karakter / Lokasi / Item:",
        options=list_entity,
        index=None,
        placeholder="Ketik nama (contoh: Furina)..."
    )
    
    st.divider()
    
    # --- FITUR BARU: GLOBAL INSIGHT ---
    st.subheader("📊 Statistik Global")
    if G:
        top_nodes = sorted(G.degree, key=lambda x: x[1], reverse=True)[:5]
        
        # Bikin Dataframe
        top_df = pd.DataFrame(top_nodes, columns=['Nama', 'Koneksi'])
        
        # GANTI BAGIAN INI: Pake Altair biar Static (Gak bisa di-scroll)
        chart = alt.Chart(top_df).mark_bar(color="#00C0F2").encode(
            x=alt.X('Koneksi', title='Jumlah Interaksi'),
            y=alt.Y('Nama', sort='-x', title=''), # Sort biar yang gede di atas
            tooltip=['Nama', 'Koneksi']
        ).properties(
            title="Top 5 Paling Berpengaruh"
        )
        
        # Tampilkan Chart (Tanpa fitur zoom/pan)
        st.altair_chart(chart, use_container_width=True)
        
        st.caption(f"Total Entitas: {G.number_of_nodes()}")
        st.caption(f"Total Hubungan: {G.number_of_edges()}")

    st.info("💡 **Insight:** Grafik di atas menunjukkan karakter dengan interaksi terbanyak (Centrality tertinggi) dalam cerita.")

# ==========================================
# 4. LOGIKA TAMPILAN UTAMA
# ==========================================

if selected_entity:
    # --- KOLOM KIRI: LORE (DEFINISI) ---
    col1, col2 = st.columns([1, 2]) # Kiri kecil, Kanan besar (buat graf)
    
    with col1:
        st.subheader(f"📌 {selected_entity}")
        
        label = kamus_label.get(selected_entity, "Unknown")
        deskripsi = kamus_deskripsi.get(selected_entity, "Tidak ada data deskripsi.")
        
        # Tampilkan Label dengan Warna Warni
        color_map = {
            'CHARACTER': 'blue', 'LOCATION': 'green', 'ORGANIZATION': 'orange',
            'ITEM': 'red', 'EVIDENCE': 'violet'
        }
        c = color_map.get(label, 'grey')
        st.markdown(f":{c}[**{label}**]")
        
        st.markdown("#### 📖 Lore / Definisi")
        st.info(deskripsi)
        
        # Statistik Singkat
        if selected_entity in G:
            degree = G.degree[selected_entity]
            st.metric("Total Interaksi", f"{degree} Koneksi")
            st.divider()
            st.markdown("#### 🤝 Analisis Koneksi")

        if selected_entity in G:
            # Ambil semua tetangga & berat interaksinya
            neighbors = []
            for neighbor in G.neighbors(selected_entity):
                weight = G[selected_entity][neighbor]['Weight']
                role = kamus_label.get(neighbor, "Unknown")
                neighbors.append({"Entitas": neighbor, "Role": role, "Interaksi": weight})
            
            # Ubah ke DataFrame & Sortir
            df_neighbors = pd.DataFrame(neighbors)
            
            if not df_neighbors.empty:
                df_neighbors = df_neighbors.sort_values(by="Interaksi", ascending=False).head(5)
                
                # Tampilkan Tabel Rapi tanpa Index
                st.dataframe(
                    df_neighbors, 
                    hide_index=True, 
                    use_container_width=True,
                    column_config={
                        "Interaksi": st.column_config.ProgressColumn(
                            "Kekuatan Hubungan",
                            format="%d x",
                            min_value=0,
                            max_value=int(df_neighbors["Interaksi"].max()),
                        )
                    }
                )
                st.caption("Tabel di atas menunjukkan 5 entitas yang paling sering muncul bersama karakter ini.")
            else:
                st.write("Belum ada data interaksi signifikan.")

    # --- KOLOM KANAN: GRAF RELASI (VISUALISASI) ---
    with col2:
        st.subheader("🕸️ Jaringan Relasi")
        
        if selected_entity in G:
            # 1. Ambil Sub-Graph (Hanya tetangga si karakter)
            neighbors = list(G.neighbors(selected_entity))
            neighbors.append(selected_entity) # Masukkan diri sendiri
            sub_G = G.subgraph(neighbors)
            
            # 2. Buat PyVis Network
            net = Network(height="500px", width="100%", bgcolor="#222222", font_color="white")
            
            # --- BAGIAN PENGATURAN FISIKA (FIX GETAR) ---
            net.barnes_hut(
                gravity=-3000,        # Tolak menolak antar node (biar gak numpuk)
                central_gravity=0.3,  # Tarikan ke tengah
                spring_length=200,    # Panjang tali antar node (biar lebih lega)
                spring_strength=0.05, # Kekuatan tali
                damping=0.9,          # <--- INI REMNYA! (0.9 = Sangat Kalem / Hampir Statis)
                overlap=0
            )
            
            # 3. Masukkan Node & Edge dari Sub-Graph
            for node in sub_G.nodes():
                # Warna Node (Merah buat yg dicari, Biru buat temannya)
                if node == selected_entity:
                    color = "#FF4B4B" # Merah Streamlit
                    size = 25
                else:
                    color = "#00C0F2" # Biru
                    size = 15
                
                # Tooltip muncul pas di-hover
                title_desc = kamus_deskripsi.get(node, "")
                net.add_node(node, label=node, title=f"{node}\n{title_desc}", color=color, size=size)
            
            for source, target, data in sub_G.edges(data=True):
                net.add_edge(source, target, value=data['Weight'], color='#555555')
            
            # 4. Simpan ke File HTML Sementara & Tampilkan
            net.save_graph("temp_graph.html")
            
            # Baca file HTML dan tampilkan di Streamlit
            with open("temp_graph.html", 'r', encoding='utf-8') as f:
                source_code = f.read()
            components.html(source_code, height=520)
            
            # Hapus file temp biar bersih
            os.remove("temp_graph.html")
            
        else:
            st.warning("⚠️ Karakter ini ada di Kamus, tapi tidak ditemukan interaksi dalam Dialog Teks.")

else:
    # Tampilan Awal (Belum milih apa-apa)
    st.markdown("""
    <div style='text-align: center; margin-top: 50px;'>
        <h2>👋 Selamat Datang Traveler!</h2>
        <p>Silakan pilih nama entitas di menu sebelah kiri untuk memulai investigasi.</p>
    </div>
    """, unsafe_allow_html=True)