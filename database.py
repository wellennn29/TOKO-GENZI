
import sqlite3

DB_NAME = "kios_cek_harga.db"

DATA_AWAL_HARGA = [
    ("tango", "Wafer Tango", 5000, "1 Pack (10 Pcs)", 10, 47000, "1 Dus (40 Pcs)", 40, 180000),
    ("mie_goreng", "Mie Goreng", 3500, "1 Pack (5 Pcs)", 5, 16500, "1 Dus (40 Pcs)", 40, 125000),
    ("mie_soto", "Mie Soto", 3500, "1 Pack (5 Pcs)", 5, 16500, "1 Dus (40 Pcs)", 40, 125000),
    ("permen_yupi", "Permen Yupi", 2000, "1 Pack (12 Pcs)", 12, 22000, "1 Dus (12 Pack)", 144, 250000),
    ("susu_ultra_milk", "Susu Ultra Milk", 6500, "1 Pack (6 Pcs)", 6, 37000, "1 Dus (24 Pcs)", 24, 142000),
    ("susu_greefields", "Susu Greenfields", 7500, "1 Pack (6 Pcs)", 6, 43000, "1 Dus (24 Pcs)", 24, 165000),
    ("air_mineral_pristine", "Air Mineral Pristine", 4000, "1 Pack (6 Botol)", 6, 23000, "1 Dus (24 Botol)", 24, 88000),
    ("sabun_lifebuoy", "Sabun Lifebuoy", 4500, "1 Pack (4 Pcs)", 4, 17000, "1 Dus (72 Pcs)", 72, 295000),
    ("minuman_yakult", "Minuman Yakult", 2500, "1 Pack (5 Botol)", 5, 10500, "1 Dus (50 Botol)", 50, 100000),
    ("makanan_sarden", "Makanan Sarden", 11000, "1 Pack (6 Kaleng)", 6, 63000, "1 Dus (24 Kaleng)", 24, 245000),
]


def get_connection():
    return sqlite3.connect(DB_NAME, check_same_thread=False)


def init_db():
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS katalog_harga (
                kode_yolo TEXT PRIMARY KEY,
                nama_produk TEXT NOT NULL,
                harga_pcs INTEGER NOT NULL,
                info_pack TEXT NOT NULL,
                isi_pack INTEGER NOT NULL DEFAULT 1,
                harga_pack INTEGER NOT NULL,
                info_dus TEXT NOT NULL,
                isi_dus INTEGER NOT NULL DEFAULT 1,
                harga_dus INTEGER NOT NULL
            )
        """)

        # Migrasi database lama
        cursor.execute("PRAGMA table_info(katalog_harga)")
        kolom = [row[1] for row in cursor.fetchall()]

        if "isi_pack" not in kolom:
            cursor.execute(
                "ALTER TABLE katalog_harga ADD COLUMN isi_pack INTEGER NOT NULL DEFAULT 1"
            )

        if "isi_dus" not in kolom:
            cursor.execute(
                "ALTER TABLE katalog_harga ADD COLUMN isi_dus INTEGER NOT NULL DEFAULT 1"
            )

        # Data awal produk
        cursor.executemany("""
            INSERT OR IGNORE INTO katalog_harga (
                kode_yolo, nama_produk, harga_pcs,
                info_pack, isi_pack, harga_pack,
                info_dus, isi_dus, harga_dus
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, DATA_AWAL_HARGA)

        # Melengkapi jumlah isi pada data lama
        for item in DATA_AWAL_HARGA:
            cursor.execute("""
                UPDATE katalog_harga
                SET isi_pack = ?, isi_dus = ?
                WHERE kode_yolo = ?
                AND (isi_pack = 1 OR isi_dus = 1)
            """, (item[4], item[7], item[0]))

        conn.commit()


def get_katalog():
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                kode_yolo, nama_produk, harga_pcs,
                info_pack, isi_pack, harga_pack,
                info_dus, isi_dus, harga_dus
            FROM katalog_harga
        """)

        rows = cursor.fetchall()

        return {
            row[0]: {
                "nama": row[1],
                "harga_pcs": row[2],
                "info_pack": row[3],
                "isi_pack": row[4],
                "harga_pack": row[5],
                "info_dus": row[6],
                "isi_dus": row[7],
                "harga_dus": row[8],
            }
            for row in rows
        }


def update_harga(
    kode_yolo, nama_produk, harga_pcs,
    info_pack, isi_pack, harga_pack,
    info_dus, isi_dus, harga_dus
):
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE katalog_harga
            SET
                nama_produk = ?,
                harga_pcs = ?,
                info_pack = ?,
                isi_pack = ?,
                harga_pack = ?,
                info_dus = ?,
                isi_dus = ?,
                harga_dus = ?
            WHERE kode_yolo = ?
        """, (
            nama_produk,
            int(harga_pcs),
            info_pack,
            int(isi_pack),
            int(harga_pack),
            info_dus,
            int(isi_dus),
            int(harga_dus),
            kode_yolo,
        ))

        conn.commit()
