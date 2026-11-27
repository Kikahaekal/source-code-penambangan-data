import os
import pandas as pd
import re
import emoji

# Cari file CSV yang ada
files = [f for f in os.listdir('.') if f.endswith('.csv')]
print("Files ditemukan:", files)

# Baca file berlabel sebelumnya
df = pd.read_csv('komentar_karhutla_berlabel.csv')
print("Jumlah baris awal:", len(df))

# 1. Hapus missing values pada isi_komentar
df = df.dropna(subset=['isi_komentar'])

# 2. Hapus duplikat berdasarkan isi_komentar
df = df.drop_duplicates(subset=['isi_komentar'], keep='first')

# Fungsi cleaning teks untuk Transformer
def clean_text(text):
    if pd.isna(text):
        return ""
    
    # Normalisasi Unicode (menghapus karakter aneh seperti \u200b)
    text = re.sub(r'[\u200b\u200c\u200d\uFEFF]', '', str(text))
    
    # Konversi emoji menjadi deskripsi teks (opsional tapi bagus untuk mempertahankan konteks emosi)
    # Menggunakan demojize dengan bahasa Indonesia atau Inggris standar
    text = emoji.demojize(text, language='id') # Jika tidak support bahasa id, gunakan default / en
    
    # Hapus URL
    text = re.sub(r'http\S+|www\S+|https\S+', '', text, flags=re.MULTILINE)
    
    # Hapus mention (@username)
    text = re.sub(r'@\w+', '', text)
    
    # Hapus hashtag (#tag) - opsional, tapi bisa dibersihkan simbol # nya saja atau dibiarkan
    text = re.sub(r'#', '', text)
    
    # Tangani elongasi karakter berulang (misal: "mantappp" -> "mantap")
    # Mengubah huruf yang diulang 3x atau lebih menjadi maksimal 2x
    text = re.sub(r'(.)\1{2,}', r'\1\1', text)
    
    # Rapikan spasi berlebih, newline, tab
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text

# Terapkan fungsi cleaning
df['isi_komentar_clean'] = df['isi_komentar'].apply(clean_text)

# Hapus baris yang teksnya jadi kosong setelah cleaning
df = df[df['isi_komentar_clean'].str.len() > 0]

# Pilih kolom yang relevan saja untuk pemodelan Transformer
df_final = df[['isi_komentar_clean', 'label_sentimen']].rename(columns={'isi_komentar_clean': 'text', 'label_sentimen': 'label'})

# Simpan ke file CSV baru siap pakai
output_file = 'komentar_karhutla_cleaned.csv'
df_final.to_csv(output_file, index=False, encoding='utf-8')

print("Jumlah baris setelah cleaning:", len(df_final))
print("Distribusi label setelah cleaning:")
print(df_final['label'].value_counts())
print(f"File berhasil disimpan sebagai {output_file}")