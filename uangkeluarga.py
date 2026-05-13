import sqlite3
import csv
import io
from datetime import datetime, timedelta
from collections import defaultdict
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Updater, CommandHandler, CallbackQueryHandler, CallbackContext

TOKEN = "8798729229:AAEheYYn7RP2eQnew1m0lEvg_MWWJM1cisk"

# ========== KONFIGURASI KELUARGA ==========
KELUARGA_ID = "FAMILY"

# ========== DATABASE ==========
conn = sqlite3.connect('keluarga.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''CREATE TABLE IF NOT EXISTS catatan (
    id INTEGER PRIMARY KEY,
    user_id TEXT,
    deskripsi TEXT,
    jumlah INTEGER,
    kategori TEXT,
    tanggal TEXT,
    waktu TEXT,
    pencatat TEXT
)''')

cursor.execute('''CREATE TABLE IF NOT EXISTS budget (
    user_id TEXT PRIMARY KEY,
    jumlah INTEGER,
    bulan TEXT
)''')
conn.commit()

# ========== FUNGSI BANTU ==========
def get_kategori(deskripsi):
    kata_kunci = {
        'makan': 'Makanan', 'nasi': 'Makanan', 'goreng': 'Makanan',
        'ojek': 'Transport', 'grab': 'Transport', 'gojek': 'Transport', 'bensin': 'Transport',
        'belanja': 'Belanja', 'baju': 'Belanja', 'sepatu': 'Belanja',
        'listrik': 'Tagihan', 'air': 'Tagihan', 'internet': 'Tagihan', 'pulsa': 'Tagihan',
        'hiburan': 'Hiburan', 'nonton': 'Hiburan', 'game': 'Hiburan',
        'obat': 'Kesehatan', 'dokter': 'Kesehatan'
    }
    for kata, kategori in kata_kunci.items():
        if kata in deskripsi.lower():
            return kategori
    return 'Lainnya'

def format_rupiah(jumlah):
    return f"Rp{jumlah:,}".replace(',', '.')

# ========== START ==========
def start(update: Update, context: CallbackContext):
    keyboard = [
        [InlineKeyboardButton("📝 Tambah Pengeluaran", callback_data='tambah')],
        [InlineKeyboardButton("📊 Hari Ini", callback_data='hari_ini'),
         InlineKeyboardButton("📈 Minggu Ini", callback_data='minggu_ini')],
        [InlineKeyboardButton("📅 Bulan Ini", callback_data='bulan_ini'),
         InlineKeyboardButton("📁 Per Kategori", callback_data='kategori')],
        [InlineKeyboardButton("💰 Budget", callback_data='budget'),
         InlineKeyboardButton("📊 Statistik", callback_data='statistik')],
        [InlineKeyboardButton("🔍 Cari", callback_data='cari'),
         InlineKeyboardButton("✏️ Edit/Hapus", callback_data='edit_hapus')],
        [InlineKeyboardButton("📎 Export", callback_data='export'),
         InlineKeyboardButton("📋 Bantuan", callback_data='help')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    update.message.reply_text(
        "👨‍👩‍👧‍👦 KEUANGAN KELUARGA 👨‍👩‍👧‍👦\n\n"
        "✅ SEMUA DATA BERSATU! Anda dan pasangan bisa saling melihat.\n\n"
        "📌 Cara cepat:\n"
        "• /add makan 25000\n"
        "• /today - Lihat hari ini\n"
        "• /export - Export bulan ini\n"
        "• /export_bulan 2026-05 - Export bulan tertentu\n\n"
        "Klik tombol di bawah:",
        reply_markup=reply_markup
    )

# ========== TAMBAH PENGELUARAN ==========
def add(update: Update, context: CallbackContext):
    args = context.args
    if not args:
        update.message.reply_text("📝 Tambah Pengeluaran\n\n/add [deskripsi] [jumlah]\n\nContoh: /add nasi goreng 25000")
        return

    try:
        if len(args) >= 2:
            deskripsi = ' '.join(args[:-1])
            jumlah = int(args[-1])
        else:
            deskripsi = "pengeluaran"
            jumlah = int(args[0])

        user_id = KELUARGA_ID
        pencatat = update.effective_user.first_name

        now = datetime.now()
        tanggal = now.strftime("%Y-%m-%d")
        waktu = now.strftime("%H:%M:%S")
        kategori = get_kategori(deskripsi)

        cursor.execute(
            "INSERT INTO catatan (user_id, deskripsi, jumlah, kategori, tanggal, waktu, pencatat) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, deskripsi, jumlah, kategori, tanggal, waktu, pencatat)
        )
        conn.commit()

        update.message.reply_text(
            f"✅ Ditambahkan!\n\n📝 {deskripsi}\n💰 {format_rupiah(jumlah)}\n📁 {kategori}\n👤 {pencatat}\n📅 {tanggal} {waktu}"
        )
    except ValueError:
        update.message.reply_text("❌ Jumlah harus angka!")

# ========== HARI INI ==========
def today(update: Update, context: CallbackContext):
    tanggal = datetime.now().strftime("%Y-%m-%d")
    hari = datetime.now().strftime("%A")

    hari_map = {
        'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu',
        'Thursday': 'Kamis', 'Friday': 'Jumat', 'Saturday': 'Sabtu', 'Sunday': 'Minggu'
    }
    hari_indo = hari_map.get(hari, hari)

    cursor.execute(
        "SELECT pencatat, deskripsi, jumlah, kategori FROM catatan WHERE user_id=? AND tanggal=? ORDER BY waktu DESC",
        (KELUARGA_ID, tanggal)
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text(f"📭 {hari_indo}, {tanggal}\n\nBelum ada pengeluaran keluarga hari ini.")
        return

    total = sum(j for _, _, j, _ in data)
    teks = f"👨‍👩‍👧‍👦 {hari_indo}, {tanggal}\n\n"
    for p, d, j, k in data:
        teks += f"• [{p}] {d} ({k}) - {format_rupiah(j)}\n"
    teks += f"\n💰 TOTAL: {format_rupiah(total)}"
    update.message.reply_text(teks)

# ========== MINGGU INI ==========
def week(update: Update, context: CallbackContext):
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)

    cursor.execute(
        "SELECT tanggal, SUM(jumlah), COUNT(*) FROM catatan WHERE user_id=? AND tanggal BETWEEN ? AND ? GROUP BY tanggal ORDER BY tanggal DESC",
        (KELUARGA_ID, start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text("📭 Belum ada data keluarga 7 hari terakhir")
        return

    teks = "👨‍👩‍👧‍👦 7 Hari Terakhir\n\n"
    total = 0
    for tgl, jml, count in data:
        teks += f"📅 {tgl}: {format_rupiah(jml)} ({count} transaksi)\n"
        total += jml
    teks += f"\n💰 TOTAL: {format_rupiah(total)}"
    update.message.reply_text(teks)

# ========== BULAN INI ==========
def month(update: Update, context: CallbackContext):
    bulan_ini = datetime.now().strftime("%Y-%m")
    nama_bulan = datetime.now().strftime("%B")

    nama_bulan_map = {
        'January': 'Januari', 'February': 'Februari', 'March': 'Maret',
        'April': 'April', 'May': 'Mei', 'June': 'Juni',
        'July': 'Juli', 'August': 'Agustus', 'September': 'September',
        'October': 'Oktober', 'November': 'November', 'December': 'Desember'
    }
    bulan_indo = nama_bulan_map.get(nama_bulan, nama_bulan)

    cursor.execute(
        "SELECT SUM(jumlah), COUNT(*) FROM catatan WHERE user_id=? AND tanggal LIKE ?",
        (KELUARGA_ID, f"{bulan_ini}%")
    )
    total, count = cursor.fetchone()
    total = total or 0

    if total == 0:
        update.message.reply_text(f"📭 Belum ada data keluarga bulan {bulan_indo}")
        return

    update.message.reply_text(
        f"👨‍👩‍👧‍👦 Bulan {bulan_indo}\n\n💰 Total: {format_rupiah(total)}\n📝 Transaksi: {count}"
    )

# ========== PER KATEGORI ==========
def kategori(update: Update, context: CallbackContext):
    bulan_ini = datetime.now().strftime("%Y-%m")
    nama_bulan = datetime.now().strftime("%B")

    nama_bulan_map = {
        'January': 'Januari', 'February': 'Februari', 'March': 'Maret',
        'April': 'April', 'May': 'Mei', 'June': 'Juni',
        'July': 'Juli', 'August': 'Agustus', 'September': 'September',
        'October': 'Oktober', 'November': 'November', 'December': 'Desember'
    }
    bulan_indo = nama_bulan_map.get(nama_bulan, nama_bulan)

    cursor.execute(
        "SELECT kategori, SUM(jumlah), COUNT(*) FROM catatan WHERE user_id=? AND tanggal LIKE ? GROUP BY kategori ORDER BY SUM(jumlah) DESC",
        (KELUARGA_ID, f"{bulan_ini}%")
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text(f"📭 Belum ada data kategori bulan {bulan_indo}")
        return

    total_bulan = sum(j for _, j, _ in data)
    teks = f"👨‍👩‍👧‍👦 Per Kategori - {bulan_indo}\n\n"
    for k, jml, count in data:
        persen = (jml / total_bulan) * 100 if total_bulan > 0 else 0
        teks += f"📁 {k}: {format_rupiah(jml)} ({persen:.1f}%) - {count}x\n"
    update.message.reply_text(teks)

# ========== BUDGET ==========
def budget(update: Update, context: CallbackContext):
    args = context.args

    if not args:
        bulan_ini = datetime.now().strftime("%Y-%m")
        cursor.execute("SELECT jumlah FROM budget WHERE user_id=? AND bulan=?", (KELUARGA_ID, bulan_ini))
        budget_data = cursor.fetchone()

        cursor.execute("SELECT SUM(jumlah) FROM catatan WHERE user_id=? AND tanggal LIKE ?", (KELUARGA_ID, f"{bulan_ini}%"))
        total = cursor.fetchone()[0] or 0

        if budget_data:
            sisa = budget_data[0] - total
            teks = f"👨‍👩‍👧‍👦 Budget Keluarga\n\n🎯 Target: {format_rupiah(budget_data[0])}\n💸 Pengeluaran: {format_rupiah(total)}\n📊 Sisa: {format_rupiah(sisa)}"
        else:
            teks = "👨‍👩‍👧‍👦 Belum ada budget\n\n/budget [jumlah]"

        update.message.reply_text(teks)
        return

    try:
        jumlah = int(args[0])
        bulan_ini = datetime.now().strftime("%Y-%m")
        cursor.execute(
            "INSERT OR REPLACE INTO budget (user_id, jumlah, bulan) VALUES (?, ?, ?)",
            (KELUARGA_ID, jumlah, bulan_ini)
        )
        conn.commit()
        update.message.reply_text(f"✅ Budget: {format_rupiah(jumlah)}")
    except ValueError:
        update.message.reply_text("❌ Jumlah harus angka!")

# ========== STATISTIK ==========
def statistik(update: Update, context: CallbackContext):
    cursor.execute("SELECT SUM(jumlah), COUNT(*), AVG(jumlah) FROM catatan WHERE user_id=?", (KELUARGA_ID,))
    total_all, total_transaksi, rata_all = cursor.fetchone()

    if not total_all or total_all == 0:
        update.message.reply_text("📭 Belum ada data keluarga")
        return

    cursor.execute("SELECT COUNT(DISTINCT tanggal) FROM catatan WHERE user_id=?", (KELUARGA_ID,))
    total_hari = cursor.fetchone()[0] or 1

    teks = f"👨‍👩‍👧‍👦 Statistik Keluarga\n\n💰 Total: {format_rupiah(total_all)}\n📝 Transaksi: {total_transaksi}\n📊 Rata-rata/hari: {format_rupiah(int(total_all / total_hari))}"
    update.message.reply_text(teks)

# ========== CARI ==========
def cari(update: Update, context: CallbackContext):
    args = context.args
    if not args:
        update.message.reply_text("🔍 /cari [kata]")
        return

    keyword = ' '.join(args)
    cursor.execute(
        "SELECT id, tanggal, deskripsi, jumlah, kategori, pencatat FROM catatan WHERE user_id=? AND (deskripsi LIKE ? OR kategori LIKE ?) ORDER BY id DESC LIMIT 10",
        (KELUARGA_ID, f"%{keyword}%", f"%{keyword}%")
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text(f"🔍 Tidak ditemukan: '{keyword}'")
        return

    teks = f"🔍 Hasil pencarian: '{keyword}'\n\n"
    for id_trans, tgl, d, j, k, p in data:
        teks += f"ID:{id_trans} | {tgl} | {p} | {d} - {format_rupiah(j)} [{k}]\n"
    update.message.reply_text(teks)

# ========== LIST ==========
def list_transaksi(update: Update, context: CallbackContext):
    cursor.execute(
        "SELECT id, tanggal, deskripsi, jumlah, pencatat FROM catatan WHERE user_id=? ORDER BY id DESC LIMIT 10",
        (KELUARGA_ID,)
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text("📭 Belum ada transaksi")
        return

    teks = "📋 10 Transaksi Terakhir\n\n"
    for id_trans, tgl, d, j, p in data:
        teks += f"ID:{id_trans} | {tgl} | {p} | {d} - {format_rupiah(j)}\n"
    update.message.reply_text(teks)

# ========== EDIT ==========
def edit(update: Update, context: CallbackContext):
    args = context.args
    if len(args) != 2:
        update.message.reply_text("✏️ /edit [ID] [jumlah_baru]")
        return

    try:
        id_trans = int(args[0])
        jumlah_baru = int(args[1])
        cursor.execute("UPDATE catatan SET jumlah=? WHERE id=? AND user_id=?", (jumlah_baru, id_trans, KELUARGA_ID))
        conn.commit()
        if cursor.rowcount > 0:
            update.message.reply_text(f"✅ Transaksi ID {id_trans} diubah menjadi {format_rupiah(jumlah_baru)}")
        else:
            update.message.reply_text("❌ ID tidak ditemukan")
    except ValueError:
        update.message.reply_text("❌ ID dan jumlah harus angka!")

# ========== DELETE ==========
def delete(update: Update, context: CallbackContext):
    args = context.args
    if not args:
        update.message.reply_text("🗑️ /delete [ID]")
        return

    try:
        id_trans = int(args[0])
        cursor.execute("DELETE FROM catatan WHERE id=? AND user_id=?", (id_trans, KELUARGA_ID))
        conn.commit()
        if cursor.rowcount > 0:
            update.message.reply_text(f"✅ Transaksi ID {id_trans} dihapus")
        else:
            update.message.reply_text("❌ ID tidak ditemukan")
    except ValueError:
        update.message.reply_text("❌ ID harus angka!")

# ========== TOTAL ==========
def total(update: Update, context: CallbackContext):
    cursor.execute("SELECT SUM(jumlah), COUNT(*) FROM catatan WHERE user_id=?", (KELUARGA_ID,))
    total, count = cursor.fetchone()

    if total and total > 0:
        update.message.reply_text(
            f"👨‍👩‍👧‍👦 Total Keluarga\n\n💰 Total: {format_rupiah(total)}\n📝 Transaksi: {count}"
        )
    else:
        update.message.reply_text("📭 Belum ada data")

# ========== EXPORT BULAN BERJALAN ==========
def export(update: Update, context: CallbackContext):
    now = datetime.now()
    bulan_ini = now.strftime("%Y-%m")
    nama_bulan = now.strftime("%B")
    tahun = now.strftime("%Y")

    nama_bulan_map = {
        'January': 'Januari', 'February': 'Februari', 'March': 'Maret',
        'April': 'April', 'May': 'Mei', 'June': 'Juni',
        'July': 'Juli', 'August': 'Agustus', 'September': 'September',
        'October': 'Oktober', 'November': 'November', 'December': 'Desember'
    }
    bulan_indo = nama_bulan_map.get(nama_bulan, nama_bulan)

    cursor.execute(
        "SELECT tanggal, waktu, pencatat, deskripsi, kategori, jumlah FROM catatan WHERE user_id=? AND tanggal LIKE ? ORDER BY tanggal DESC, waktu DESC",
        (KELUARGA_ID, f"{bulan_ini}%")
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text(f"📭 Belum ada data keluarga untuk bulan {bulan_indo} {tahun}")
        return

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(['=' * 80])
    writer.writerow([f'LAPORAN KEUANGAN KELUARGA - BULAN {bulan_indo.upper()} {tahun}'])
    writer.writerow(['=' * 80])
    writer.writerow([f'Tanggal Laporan: {datetime.now().strftime("%d %B %Y")}'])
    writer.writerow([f'Periode: {bulan_indo} {tahun}'])
    writer.writerow(['=' * 80])
    writer.writerow([])

    total = sum(j for _, _, _, _, _, j in data)
    unique_days = len(set(tgl for tgl, _, _, _, _, _ in data))

    writer.writerow(['RINGKASAN EKSEKUTIF'])
    writer.writerow(['-' * 80])
    writer.writerow([f'Total Pengeluaran', f'Rp{total:,}'.replace(',', '.')])
    writer.writerow([f'Total Transaksi', f'{len(data)} kali'])
    writer.writerow([f'Rata-rata per Transaksi', f'Rp{total//len(data):,}'.replace(',', '.') if data else '0'])
    writer.writerow([f'Jumlah Hari Aktif', f'{unique_days} hari'])
    writer.writerow([f'Rata-rata per Hari', f'Rp{total//unique_days:,}'.replace(',', '.') if unique_days else '0'])
    writer.writerow([])

    writer.writerow(['REKAP PER KATEGORI'])
    writer.writerow(['-' * 50])
    writer.writerow(['Kategori', 'Total (Rp)', 'Jumlah', 'Persentase'])

    kategori_data = defaultdict(lambda: {'total': 0, 'count': 0})
    for _, _, _, _, k, j in data:
        kategori_data[k]['total'] += j
        kategori_data[k]['count'] += 1

    for k, v in sorted(kategori_data.items(), key=lambda x: x[1]['total'], reverse=True):
        persen = (v['total'] / total) * 100 if total > 0 else 0
        writer.writerow([k, f"{v['total']:,}".replace(',', '.'), v['count'], f"{persen:.1f}%"])

    writer.writerow([])

    writer.writerow(['DETAIL TRANSAKSI'])
    writer.writerow(['-' * 80])
    writer.writerow(['Tanggal', 'Waktu', 'Dicatat Oleh', 'Deskripsi', 'Kategori', 'Jumlah'])

    for tgl, waktu, p, d, k, j in data:
        writer.writerow([tgl, waktu, p, d, k, f"{j:,}".replace(',', '.')])

    writer.writerow([])
    writer.writerow(['=' * 80])
    writer.writerow([f'TOTAL: Rp{total:,}'.replace(',', '.')])
    writer.writerow(['=' * 80])

    output.seek(0)
    update.message.reply_document(
        document=io.BytesIO(output.getvalue().encode('utf-8-sig')),
        filename=f"Laporan_Keluarga_{bulan_ini}.csv",
        caption=f"📊 Laporan Bulan {bulan_indo} {tahun}\n💰 Total: {format_rupiah(total)}"
    )
    output.close()

# ========== EXPORT BULAN TERTENTU ==========
def export_bulan(update: Update, context: CallbackContext):
    args = context.args

    if not args:
        update.message.reply_text(
            "📅 Export Per Bulan\n\n"
            "Gunakan: /export_bulan [YYYY-MM]\n\n"
            "📌 Contoh:\n"
            "/export_bulan 2026-05\n"
            "/export_bulan 2026-01\n\n"
            "Untuk bulan berjalan: /export"
        )
        return

    bulan_param = args[0]

    try:
        datetime.strptime(bulan_param, "%Y-%m")
    except ValueError:
        update.message.reply_text("❌ Format salah! Gunakan YYYY-MM\nContoh: /export_bulan 2026-05")
        return

    tahun, bulan = bulan_param.split("-")
    nama_bulan = datetime(int(tahun), int(bulan), 1).strftime("%B")

    nama_bulan_map = {
        'January': 'Januari', 'February': 'Februari', 'March': 'Maret',
        'April': 'April', 'May': 'Mei', 'June': 'Juni',
        'July': 'Juli', 'August': 'Agustus', 'September': 'September',
        'October': 'Oktober', 'November': 'November', 'December': 'Desember'
    }
    bulan_indo = nama_bulan_map.get(nama_bulan, nama_bulan)

    cursor.execute(
        "SELECT tanggal, waktu, pencatat, deskripsi, kategori, jumlah FROM catatan WHERE user_id=? AND tanggal LIKE ? ORDER BY tanggal DESC, waktu DESC",
        (KELUARGA_ID, f"{bulan_param}%")
    )
    data = cursor.fetchall()

    if not data:
        update.message.reply_text(f"📭 Belum ada data keluarga untuk bulan {bulan_indo} {tahun}")
        return

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(['=' * 80])
    writer.writerow([f'LAPORAN KEUANGAN KELUARGA - BULAN {bulan_indo.upper()} {tahun}'])
    writer.writerow(['=' * 80])
    writer.writerow([f'Tanggal Laporan: {datetime.now().strftime("%d %B %Y")}'])
    writer.writerow([f'Periode: {bulan_indo} {tahun}'])
    writer.writerow(['=' * 80])
    writer.writerow([])

    total = sum(j for _, _, _, _, _, j in data)
    unique_days = len(set(tgl for tgl, _, _, _, _, _ in data))

    writer.writerow(['RINGKASAN EKSEKUTIF'])
    writer.writerow(['-' * 80])
    writer.writerow([f'Total Pengeluaran', f'Rp{total:,}'.replace(',', '.')])
    writer.writerow([f'Total Transaksi', f'{len(data)} kali'])
    writer.writerow([f'Rata-rata per Transaksi', f'Rp{total//len(data):,}'.replace(',', '.') if data else '0'])
    writer.writerow([f'Jumlah Hari Aktif', f'{unique_days} hari'])
    writer.writerow([f'Rata-rata per Hari', f'Rp{total//unique_days:,}'.replace(',', '.') if unique_days else '0'])
    writer.writerow([])

    writer.writerow(['REKAP PER KATEGORI'])
    writer.writerow(['-' * 50])
    writer.writerow(['Kategori', 'Total (Rp)', 'Jumlah', 'Persentase'])

    kategori_data = defaultdict(lambda: {'total': 0, 'count': 0})
    for _, _, _, _, k, j in data:
        kategori_data[k]['total'] += j
        kategori_data[k]['count'] += 1

    for k, v in sorted(kategori_data.items(), key=lambda x: x[1]['total'], reverse=True):
        persen = (v['total'] / total) * 100 if total > 0 else 0
        writer.writerow([k, f"{v['total']:,}".replace(',', '.'), v['count'], f"{persen:.1f}%"])

    writer.writerow([])

    writer.writerow(['DETAIL TRANSAKSI'])
    writer.writerow(['-' * 80])
    writer.writerow(['Tanggal', 'Waktu', 'Dicatat Oleh', 'Deskripsi', 'Kategori', 'Jumlah'])

    for tgl, waktu, p, d, k, j in data:
        writer.writerow([tgl, waktu, p, d, k, f"{j:,}".replace(',', '.')])

    writer.writerow([])
    writer.writerow(['=' * 80])
    writer.writerow([f'TOTAL: Rp{total:,}'.replace(',', '.')])
    writer.writerow(['=' * 80])

    output.seek(0)
    update.message.reply_document(
        document=io.BytesIO(output.getvalue().encode('utf-8-sig')),
        filename=f"Laporan_{bulan_param}.csv",
        caption=f"📊 Laporan Bulan {bulan_indo} {tahun}\n💰 Total: {format_rupiah(total)}"
    )
    output.close()

# ========== BANTUAN ==========
def help_command(update: Update, context: CallbackContext):
    teks = "👨‍👩‍👧‍👦 DAFTAR PERINTAH\n\n"
    teks += "💰 Pencatatan\n/add, /today, /week, /month, /total\n\n"
    teks += "📊 Analisis\n/kategori, /statistik, /budget\n\n"
    teks += "✏️ Pengelolaan\n/cari, /list, /edit, /delete\n\n"
    teks += "📎 Export\n/export - Bulan ini\n/export_bulan YYYY-MM - Bulan tertentu\n\n"
    teks += "/start - Menu utama"
    update.message.reply_text(teks)

# ========== BUTTON HANDLER ==========
def button_handler(update: Update, context: CallbackContext):
    query = update.callback_query
    query.answer()

    if query.data == 'tambah':
        query.message.reply_text("📝 /add [deskripsi] [jumlah]")
    elif query.data == 'hari_ini':
        today(update, context)
    elif query.data == 'minggu_ini':
        week(update, context)
    elif query.data == 'bulan_ini':
        month(update, context)
    elif query.data == 'kategori':
        kategori(update, context)
    elif query.data == 'budget':
        budget(update, context)
    elif query.data == 'statistik':
        statistik(update, context)
    elif query.data == 'cari':
        query.message.reply_text("🔍 /cari [kata]")
    elif query.data == 'edit_hapus':
        query.message.reply_text("✏️ /edit [ID] [jumlah]\n🗑️ /delete [ID]")
    elif query.data == 'export':
        export(update, context)
    elif query.data == 'help':
        help_command(update, context)

# ========== MAIN ==========
def main():
    updater = Updater(TOKEN, use_context=True)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("add", add))
    dp.add_handler(CommandHandler("today", today))
    dp.add_handler(CommandHandler("week", week))
    dp.add_handler(CommandHandler("month", month))
    dp.add_handler(CommandHandler("kategori", kategori))
    dp.add_handler(CommandHandler("budget", budget))
    dp.add_handler(CommandHandler("statistik", statistik))
    dp.add_handler(CommandHandler("cari", cari))
    dp.add_handler(CommandHandler("list", list_transaksi))
    dp.add_handler(CommandHandler("edit", edit))
    dp.add_handler(CommandHandler("delete", delete))
    dp.add_handler(CommandHandler("export", export))
    dp.add_handler(CommandHandler("export_bulan", export_bulan))
    dp.add_handler(CommandHandler("total", total))
    dp.add_handler(CommandHandler("help", help_command))
    dp.add_handler(CallbackQueryHandler(button_handler))

    print("=" * 50)
    print("👨‍👩‍👧‍👦 BOT KEUANGAN KELUARGA BERJALAN!")
    print("✅ MODE: DATA BERSATU")
    print(f"📅 {datetime.now().strftime('%d %B %Y %H:%M:%S')}")
    print("=" * 50)

    updater.start_polling()
    updater.idle()

if __name__ == '__main__':
    main()