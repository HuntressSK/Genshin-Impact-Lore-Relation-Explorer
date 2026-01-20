import streamlit as st
import pandas as pd
import networkx as nx
from pyvis.network import Network
import itertools
import streamlit.components.v1 as components
import os

# ==========================================
# 1. KONFIGURASI HALAMAN WEB
# ==========================================
st.set_page_config(
    page_title="Genshin Lore Explorer",
    page_icon="🔮",
    layout="wide"
)

# Judul & Header
st.title("🔮 Genshin Impact Lore & Relation Explorer")
st.markdown("### Sistem Tanya Jawab Lore Archon Quest Fontaine Berbasis Knowledge Graph")
st.divider()

# ==========================================
# 2. FUNGSI LOAD DATA (CACHE BIAR CEPAT)
# ==========================================
@st.cache_data
def load_data():
    # A. Load Kamus (Excel)
    try:
        # Ganti sheet_name sesuai file kamu (kamus_ner_fixed)
        df_kamus = pd.read_excel('kamus_ner_fixed.xlsx')
        
        # Normalisasi
        df_kamus.columns = df_kamus.columns.str.strip().str.lower()
        df_kamus['text'] = df_kamus['text'].str.strip()
        df_kamus['description'] = df_kamus['description'].str.strip()
        
        # Bikin Dictionary
        kamus_deskripsi = dict(zip(df_kamus['text'], df_kamus['description']))
        kamus_label = dict(zip(df_kamus['text'], df_kamus['label']))
        
        # Bikin List Entity buat Dropdown Search
        list_entity = sorted(df_kamus['text'].unique().tolist())
        
        status_excel = "✅ Kamus Loaded"
    except Exception as e:
        st.error(f"Error loading Excel: {e}")
        return None, None, None, None, None

    # B. Load Teks Dialog & Bangun Graf
    try:
        with open('full_fontaine.txt', 'r', encoding='utf-8') as f:
            full_text = f.read()
            
        # Logika Bangun Relasi (Sama kayak Colab)
        lines = full_text.split('\n')
        relationships = []
        
        # Kita pakai set keys dari kamus label buat deteksi
        entity_keys = list(kamus_label.keys())
        
        for line in lines:
            if not line.strip(): continue
            
            found = []
            for entity in entity_keys:
                if entity in line:
                    found.append(entity)
            
            found = list(set(found))
            if len(found) > 1:
                for pair in itertools.combinations(found, 2):
                    relationships.append({'Source': pair[0], 'Target': pair[1]})
        
        # Buat DataFrame & Graf
        if relationships:
            df_rel = pd.DataFrame(relationships)
            df_rel = df_rel.groupby(['Source', 'Target']).size().reset_index(name='Weight')
            G = nx.from_pandas_edgelist(df_rel, 'Source', 'Target', 'Weight')
        else:
            G = nx.Graph()
            
        status_txt = "✅ Graph Built"
            
    except Exception as e:
        st.error(f"Error processing Text/Graph: {e}")
        return None, None, None, None, None

    return kamus_deskripsi, kamus_label, list_entity, G, df_rel

# Load Data Sekali Saja di Awal
kamus_deskripsi, kamus_label, list_entity, G, df_rel = load_data()

# ==========================================
# 3. SIDEBAR (PENCARIAN)
# ==========================================
with st.sidebar:
    st.header("🔍 Cari Entitas")
    
    # Dropdown Search (Bisa diketik)
    selected_entity = st.selectbox(
        "Pilih Karakter / Lokasi / Item:",
        options=list_entity,
        index=None,
        placeholder="Ketik nama (contoh: Furina)..."
    )
    
    st.info("💡 **Tips:** Ketik nama untuk mencari definisi dan melihat jaringan sosialnya.")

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