import time
import sqlite3
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
from ultralytics import YOLO
from camera_input_live import camera_input_live
import database as db

# --- KONFIGURASI HALAMAN ---
st.set_page_config(
    page_title="Toko Genzi - Kios Cek Harga Mandiri",
    page_icon="🏷️",
    layout="wide",
)

MODEL_PATH = "DATASET KIOS BARU.pt"
DB_PATH = "kios_cek_harga.db"

# --- CUSTOM CSS GAYA KIOS MODERN ---
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        padding: 1.4rem 2rem;
        border-radius: 16px;
        color: white;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 15px rgba(0,0,0,0.12);
    }
    .main-header h1 { margin: 0; font-size: 1.9rem; font-weight: 800; }
    .main-header p { margin: 0.3rem 0 0 0; opacity: 0.85; font-size: 0.95rem; }
    .price-card {
        background: #ffffff;
        border: 2px solid #e2e8f0;
        border-radius: 14px;
        padding: 1rem 0.6rem;
        text-align: center;
        box-shadow: 0 4px 10px rgba(0,0,0,0.04);
        margin-bottom: 0.8rem;
    }
    .price-card.highlight {
        border-color: #2563eb;
        background: #f8fafc;
    }
    .tier-title { font-size: 0.85rem; font-weight: 700; color: #475569; text-transform: uppercase; }
    .tier-price {
        font-size: 1.35rem;
        font-weight: 800;
        color: #0f172a;
        margin: 0.35rem 0;
        white-space: nowrap;
    }
    .tier-sub { font-size: 0.82rem; color: #64748b; }
    .badge-hemat {
        display: inline-block;
        background: #dcfce7;
        color: #166534;
        font-weight: 700;
        font-size: 0.78rem;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        margin-top: 0.4rem;
    }
    .footer-kiosk {
        margin-top: 2rem;
        padding: 0.9rem;
        background: #f1f5f9;
        border-radius: 12px;
        display: flex;
        justify-content: space-around;
        font-weight: 600;
        color: #334155;
        font-size: 0.9rem;
    }
</style>
""", unsafe_allow_html=True)

# --- INISIALISASI DATABASE ASLI ---
if hasattr(db, "init_db"):
    db.init_db()

# --- LOAD MODEL AI (CACHE) ---
@st.cache_resource
def load_model():
    return YOLO(MODEL_PATH)

model = load_model()

# --- HELPER DATABASE (SESUAI STRUKTUR ASLI) ---
def get_table_info():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    tables = cursor.fetchall()
    if not tables:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS produk (
                kode_yolo TEXT PRIMARY KEY,
                nama_produk TEXT,
                harga_pcs INTEGER,
                ket_pack TEXT,
                isi_pack INTEGER,
                harga_pack INTEGER,
                ket_dus TEXT,
                isi_dus INTEGER,
                harga_dus INTEGER
            )
        """)
        conn.commit()
        table_name = "produk"
    else:
        table_name = tables[0][0]

    cursor.execute(f"PRAGMA table_info({table_name})")
    cols = [row[1] for row in cursor.fetchall()]
    conn.close()
    return table_name, cols

def get_all_produk_df():
    table_name, _ = get_table_info()
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    conn.close()
    return df

def cari_produk_by_kode(kode_yolo):
    df = get_all_produk_df()
    if df.empty:
        return None
    col_kode = df.columns[0]
    hasil = df[df[col_kode].astype(str).str.lower() == str(kode_yolo).lower()]
    if hasil.empty:
        return None
    return hasil.iloc[0].to_dict()

def simpan_atau_update_produk(kode_yolo, nama_produk, harga_pcs, ket_pack, isi_pack, harga_pack, ket_dus, isi_dus, harga_dus):
    table_name, cols = get_table_info()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(f"SELECT 1 FROM {table_name} WHERE LOWER({cols[0]}) = LOWER(?)", (kode_yolo,))
    exists = cursor.fetchone() is not None

    if exists:
        set_clause = ", ".join([f"{col} = ?" for col in cols[1:9]])
        cursor.execute(
            f"UPDATE {table_name} SET {set_clause} WHERE LOWER({cols[0]}) = LOWER(?)",
            (nama_produk, int(harga_pcs), ket_pack, int(isi_pack), int(harga_pack), ket_dus, int(isi_dus), int(harga_dus), kode_yolo),
        )
    else:
        placeholders = ", ".join(["?"] * 9)
        col_names = ", ".join(cols[:9])
        cursor.execute(
            f"INSERT INTO {table_name} ({col_names}) VALUES ({placeholders})",
            (kode_yolo, nama_produk, int(harga_pcs), ket_pack, int(isi_pack), int(harga_pack), ket_dus, int(isi_dus), int(harga_dus)),
        )
    conn.commit()
    conn.close()

def hapus_produk(kode_yolo):
    table_name, cols = get_table_info()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(f"DELETE FROM {table_name} WHERE LOWER({cols[0]}) = LOWER(?)", (kode_yolo,))
    conn.commit()
    conn.close()

def format_rp(angka):
    try:
        return f"Rp {int(angka):,}".replace(",", ".")
    except Exception:
        return "Rp 0"

# --- STATE DETEKSI & FRAME TERAKHIR ---
if "last_detected" not in st.session_state:
    st.session_state["last_detected"] = {
        "kode_yolo": None,
        "confidence": 0.0,
        "last_seen": 0.0,
    }
if "last_frame" not in st.session_state:
    st.session_state["last_frame"] = None

# --- HEADER ---
st.markdown("""
<div class="main-header">
    <h1>🏷️ TOKO GENZI — Kios Cek Harga Mandiri</h1>
    <p>Arahkan kemasan produk ke kamera untuk melihat harga satuan & grosir secara otomatis</p>
</div>
""", unsafe_allow_html=True)

tab_scan, tab_kelola = st.tabs(["📷 Cek Harga Produk (Live)", "⚙️ Input & Kelola Harga"])

# ==========================================
# TAB 1: LIVE SCAN VIA HTTPS (ANTI-BLOKIR 4G/5G)
# ==========================================
with tab_scan:
    col_cam, col_info = st.columns([1.15, 1], gap="large")

    with col_cam:
        st.subheader("Kamera Pemindai Otomatis")

        # --- SWITCH KAMERA DEPAN / BELAKANG ---
        arah_kamera = st.radio(
            "Switch Kamera:",
            ["📷 Kamera Belakang", "🤳 Kamera Depan"],
            horizontal=True,
            key="switch_arah_kamera",
        )
        facing_mode = "environment" if arah_kamera == "📷 Kamera Belakang" else "user"

        if st.session_state.get("active_facing_mode") != facing_mode:
            st.session_state["active_facing_mode"] = facing_mode
            st.session_state["last_frame"] = None

        components.html(
            f"""
            <script>
            (function() {{
                const targetFacing = "{facing_mode}";
                const pWin = window.parent;
                pWin.__kiosFacingMode = targetFacing;

                function patchMediaDevices(win) {{
                    try {{
                        if (!win || !win.navigator || !win.navigator.mediaDevices) return;
                        const md = win.navigator.mediaDevices;
                        if (md.__kiosPatched) return;
                        md.__kiosPatched = true;

                        const origGetUserMedia = md.getUserMedia.bind(md);
                        md.getUserMedia = function(constraints) {{
                            const mode = pWin.__kiosFacingMode || targetFacing;
                            const nextConstraints = Object.assign({{}}, constraints || {{}});
                            if (nextConstraints.video) {{
                                const baseVideo = (typeof nextConstraints.video === "object")
                                    ? Object.assign({{}}, nextConstraints.video)
                                    : {{}};
                                baseVideo.facingMode = {{ ideal: mode }};
                                nextConstraints.video = baseVideo;
                            }}
                            return origGetUserMedia(nextConstraints);
                        }};
                    }} catch (e) {{}}
                }}

                function patchAllIframes() {{
                    patchMediaDevices(pWin);
                    const iframes = pWin.document.querySelectorAll("iframe");
                    iframes.forEach((ifr) => {{
                        try {{
                            if (ifr.contentWindow) patchMediaDevices(ifr.contentWindow);
                        }} catch (e) {{}}
                    }});
                }}

                patchAllIframes();

                if (!pWin.__kiosObserver) {{
                    pWin.__kiosObserver = new pWin.MutationObserver((mutations) => {{
                        mutations.forEach((m) => {{
                            m.addedNodes.forEach((node) => {{
                                if (node.tagName === "IFRAME") {{
                                    try {{ if (node.contentWindow) patchMediaDevices(node.contentWindow); }} catch (e) {{}}
                                    node.addEventListener("load", () => {{
                                        try {{ if (node.contentWindow) patchMediaDevices(node.contentWindow); }} catch (e) {{}}
                                    }});
                                }}
                            }});
                        }});
                        patchAllIframes();
                    }});
                    pWin.__kiosObserver.observe(pWin.document.body, {{ childList: true, subtree: true }});
                }}
            }})();
            </script>
            """,
            height=0,
        )

        cam_view = st.empty()

        if st.session_state["last_frame"] is not None:
            cam_view.image(st.session_state["last_frame"], use_container_width=True)
        else:
            cam_view.info("📷 Memuat tampilan kamera... Pastikan izin akses kamera pada browser sudah diizinkan (*Allow*).")

        image_frame = camera_input_live(
            debounce=1100,
            start_label="▶️ Mulai Kamera",
            stop_label="⏸️ Jeda Kamera",
            key=f"kios-live-scanner-{facing_mode}",
        )
        st.caption("Kamera otomatis memindai kemasan produk secara langsung tanpa perlu memotret.")

        if image_frame is not None:
            pil_img = Image.open(image_frame).convert("RGB")
            max_w = 480
            if pil_img.width > max_w:
                ratio = max_w / float(pil_img.width)
                pil_img = pil_img.resize((max_w, int(float(pil_img.height) * ratio)))

            results = model(pil_img, imgsz=320, conf=0.55, verbose=False)

            annotated_bgr = results[0].plot()
            annotated_rgb = annotated_bgr[:, :, ::-1]
            frame_ready = Image.fromarray(annotated_rgb)

            st.session_state["last_frame"] = frame_ready
            cam_view.image(frame_ready, use_container_width=True)

            detected_code = None
            best_conf = 0.0
            for box in results[0].boxes:
                conf = float(box.conf[0])
                if conf > best_conf:
                    best_conf = conf
                    cls_id = int(box.cls[0])
                    detected_code = model.names[cls_id]

            if detected_code is not None:
                st.session_state["last_detected"] = {
                    "kode_yolo": detected_code,
                    "confidence": best_conf,
                    "last_seen": time.time(),
                }

    with col_info:
        st.subheader("Rincian Harga Produk")

        scan_data = st.session_state["last_detected"]
        kode = scan_data["kode_yolo"]
        conf = scan_data["confidence"]
        selisih_waktu = time.time() - scan_data["last_seen"]

        if kode is None or selisih_waktu > 4.0:
            st.info("👋 **Menunggu Produk...** Silakan arahkan kemasan barang ke depan kamera.")
        else:
            data = cari_produk_by_kode(kode)
            if data is None:
                st.warning(
                    f"Produk terdeteksi (**{kode}** — {conf*100:.1f}%), tetapi harganya belum diinput. "
                    "Silakan buka tab **Input & Kelola Harga** untuk menambahkan harganya."
                )
            else:
                vals = list(data.values())
                nama_produk = vals[1]
                harga_pcs = int(vals[2] or 0)
                ket_pack = vals[3] or "Paket Pack"
                isi_pack = int(vals[4] or 1)
                harga_pack = int(vals[5] or 0)
                ket_dus = vals[6] or "Paket Dus"
                isi_dus = int(vals[7] or 1)
                harga_dus = int(vals[8] or 0)

                st.success(f"### ✅ {nama_produk}")
                st.caption(f"Kode Deteksi: `{kode}` | Akurasi AI: **{conf*100:.1f}%**")

                normal_pack = harga_pcs * isi_pack
                hemat_pack = int(round(((normal_pack - harga_pack) / normal_pack) * 100)) if normal_pack > 0 and harga_pack < normal_pack else 0

                normal_dus = harga_pcs * isi_dus
                hemat_dus = int(round(((normal_dus - harga_dus) / normal_dus) * 100)) if normal_dus > 0 and harga_dus < normal_dus else 0

                c1, c2, c3 = st.columns(3)
                with c1:
                    st.markdown(f"""
                    <div class="price-card">
                        <div class="tier-title">Satuan (Pcs)</div>
                        <div class="tier-price">{format_rp(harga_pcs)}</div>
                        <div class="tier-sub">Per 1 item</div>
                    </div>
                    """, unsafe_allow_html=True)

                with c2:
                    badge_p = f'<div class="badge-hemat">Lebih Hemat {hemat_pack}%</div>' if hemat_pack > 0 else ""
                    st.markdown(f"""
                    <div class="price-card highlight">
                        <div class="tier-title">Grosir Pack</div>
                        <div class="tier-price">{format_rp(harga_pack)}</div>
                        <div class="tier-sub">{ket_pack} ({isi_pack} pcs)</div>
                        {badge_p}
                    </div>
                    """, unsafe_allow_html=True)

                with c3:
                    badge_d = f'<div class="badge-hemat">Lebih Hemat {hemat_dus}%</div>' if hemat_dus > 0 else ""
                    st.markdown(f"""
                    <div class="price-card highlight">
                        <div class="tier-title">Grosir Dus</div>
                        <div class="tier-price">{format_rp(harga_dus)}</div>
                        <div class="tier-sub">{ket_dus} ({isi_dus} pcs)</div>
                        {badge_d}
                    </div>
                    """, unsafe_allow_html=True)

# ==========================================
# TAB 2: INPUT & KELOLA DAFTAR HARGA (ADMIN)
# ==========================================
with tab_kelola:
    df_produk = get_all_produk_df()
    kelas_model = list(model.names.values()) if isinstance(model.names, dict) else list(model.names)
    kode_terdaftar = set(df_produk.iloc[:, 0].astype(str).str.lower()) if not df_produk.empty else set()
    kelas_belum_ada_harga = [k for k in kelas_model if str(k).lower() not in kode_terdaftar]

    if kelas_belum_ada_harga:
        st.warning(
            f"⚠️ Ada **{len(kelas_belum_ada_harga)} kelas produk** di `DATASET KIOS BARU.pt` yang belum memiliki harga: "
            + ", ".join([f"`{k}`" for k in kelas_belum_ada_harga])
        )
    else:
        st.success("✅ Semua kelas produk pada model AI sudah memiliki data harga di database.")

    # --- FORM INPUT HARGA BARU ---
    with st.expander("➕ Input Produk & Harga Baru", expanded=True):
        opsi_kode = kelas_model + ["(Ketik Manual Kode Lain)"]
        pilihan_kode = st.selectbox("Pilih Kode Kelas YOLO (dari Model Baru)", opsi_kode)

        if pilihan_kode == "(Ketik Manual Kode Lain)":
            kode_input = st.text_input("Ketik Kode YOLO (tanpa spasi, contoh: susu_ultra_milk)")
        else:
            kode_input = pilihan_kode

        existing_item = cari_produk_by_kode(kode_input) if kode_input else None
        ex_vals = list(existing_item.values()) if existing_item else None

        with st.form("form_input_harga"):
            col_a, col_b = st.columns(2)
            with col_a:
                nama_input = st.text_input(
                    "Nama Produk Tampil di Layar",
                    value=ex_vals[1] if ex_vals else str(kode_input).replace("_", " ").title(),
                )
                harga_pcs_input = st.number_input(
                    "Harga Satuan / Pcs (Rp)",
                    min_value=0,
                    step=500,
                    value=int(ex_vals[2]) if ex_vals else 3500,
                )
                ket_pack_input = st.text_input(
                    "Keterangan Paket Pack",
                    value=ex_vals[3] if ex_vals else "1 Pack",
                )
                isi_pack_input = st.number_input(
                    "Isi per Pack (Pcs)",
                    min_value=1,
                    step=1,
                    value=int(ex_vals[4]) if ex_vals else 5,
                )

            with col_b:
                harga_pack_input = st.number_input(
                    "Harga Grosir Pack (Rp)",
                    min_value=0,
                    step=500,
                    value=int(ex_vals[5]) if ex_vals else 16500,
                )
                ket_dus_input = st.text_input(
                    "Keterangan Paket Dus",
                    value=ex_vals[6] if ex_vals else "1 Dus",
                )
                isi_dus_input = st.number_input(
                    "Isi per Dus (Pcs)",
                    min_value=1,
                    step=1,
                    value=int(ex_vals[7]) if ex_vals else 40,
                )
                harga_dus_input = st.number_input(
                    "Harga Grosir Dus (Rp)",
                    min_value=0,
                    step=1000,
                    value=int(ex_vals[8]) if ex_vals else 124000,
                )

            submit_harga = st.form_submit_button("💾 Simpan Produk & Harga", type="primary")
            if submit_harga:
                if not kode_input or not nama_input:
                    st.error("Kode YOLO dan Nama Produk wajib diisi.")
                else:
                    simpan_atau_update_produk(
                        kode_input.strip(),
                        nama_input.strip(),
                        harga_pcs_input,
                        ket_pack_input.strip(),
                        isi_pack_input,
                        harga_pack_input,
                        ket_dus_input.strip(),
                        isi_dus_input,
                        harga_dus_input,
                    )
                    st.success(f"Harga untuk **{nama_input}** (`{kode_input}`) berhasil disimpan!")
                    st.rerun()

    st.divider()
    st.subheader("Daftar Harga Tersimpan (Edit Cepat)")

    if not df_produk.empty:
        df_tampil = df_produk.copy()
        df_tampil.columns = [
            "Kode YOLO",
            "Nama Produk",
            "Harga Pcs (Rp)",
            "Keterangan Pack",
            "Isi per Pack",
            "Harga Pack (Rp)",
            "Keterangan Dus",
            "Isi per Dus",
            "Harga Dus (Rp)",
        ]

        df_edited = st.data_editor(
            df_tampil,
            use_container_width=True,
            hide_index=True,
            disabled=["Kode YOLO"],
        )

        col_btn1, col_btn2 = st.columns([1, 2])
        with col_btn1:
            if st.button("Simpan Perubahan Tabel", type="primary"):
                for _, row in df_edited.iterrows():
                    simpan_atau_update_produk(
                        row["Kode YOLO"],
                        row["Nama Produk"],
                        row["Harga Pcs (Rp)"],
                        row["Keterangan Pack"],
                        row["Isi per Pack"],
                        row["Harga Pack (Rp)"],
                        row["Keterangan Dus"],
                        row["Isi per Dus"],
                        row["Harga Dus (Rp)"],
                    )
                st.success("Seluruh perubahan tabel harga berhasil disimpan!")
                st.rerun()

        with col_btn2:
            with st.popover("🗑️ Hapus Produk dari Daftar"):
                kode_hapus = st.selectbox("Pilih produk yang ingin dihapus", df_produk.iloc[:, 0].tolist())
                if st.button("Konfirmasi Hapus"):
                    hapus_produk(kode_hapus)
                    st.warning(f"Produk `{kode_hapus}` telah dihapus.")
                    st.rerun()

# Footer Bawah Kiosk
st.markdown("""
<div class="footer-kiosk">
    <span>📞 Hubungi Staf</span>
    <span>🏷️ Cek Harga Mandiri (Live Scan)</span>
    <span>📱 Akses Perangkat Individu</span>
</div>
""", unsafe_allow_html=True)
