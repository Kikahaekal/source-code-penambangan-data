import os
from datetime import datetime, timezone

import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# ====================== PENGATURAN ======================
API_KEY = os.environ.get("YT_API_KEY", "AIzaSyDodZ0YzvCo_NljlH7x_aQU3a0tLZq3Tp4")

KEYWORDS = [
    "kebakaran hutan",
    "karhutla",
    "kabut asap karhutla",
    "kebakaran hutan dan lahan",
]

# Video yang diunggah sejak tanggal ini (format RFC 3339, UTC)
PUBLISHED_AFTER = "2026-07-01T00:00:00Z"

REGION_CODE = "ID"
RELEVANCE_LANGUAGE = "id"

# Maksimal video per kata kunci (tiap 50 video = 1 halaman pencarian = 100 unit kuota)
MAX_VIDEOS_PER_KEYWORD = 100

# Maksimal komentar utama per video (None = ambil semua)
MAX_COMMENTS_PER_VIDEO = 1000

# Ambil juga balasan komentar?
INCLUDE_REPLIES = True

OUTPUT_CSV = "komentar_karhutla_mentah.csv"
OUTPUT_XLSX = "komentar_karhutla_mentah.xlsx"
# ========================================================

youtube = build("youtube", "v3", developerKey=API_KEY)

# Waktu scraping dicatat sekali di awal, sama untuk semua baris pada satu kali run
SCRAPED_AT = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def cari_video():
    """Cari video berdasarkan kata kunci, kembalikan dict {video_id: info}."""
    videos = {}
    for kw in KEYWORDS:
        print(f"[CARI] '{kw}'")
        token = None
        diambil = 0
        while diambil < MAX_VIDEOS_PER_KEYWORD:
            try:
                res = youtube.search().list(
                    q=kw,
                    part="snippet",
                    type="video",
                    publishedAfter=PUBLISHED_AFTER,
                    regionCode=REGION_CODE,
                    relevanceLanguage=RELEVANCE_LANGUAGE,
                    order="relevance",
                    maxResults=50,
                    pageToken=token,
                ).execute()
            except HttpError as e:
                print(f"  ! Error pencarian: {e}")
                break

            for item in res.get("items", []):
                vid = item["id"]["videoId"]
                if vid not in videos:  # hindari duplikat antar kata kunci
                    sn = item["snippet"]
                    videos[vid] = {
                        "video_id": vid,
                        "judul_video": sn["title"],
                        "channel": sn["channelTitle"],
                        "tanggal_video_diunggah": sn["publishedAt"],
                        "kata_kunci_pencarian": kw,
                    }
                diambil += 1

            token = res.get("nextPageToken")
            if not token:
                break
    print(f"[CARI] Total video unik: {len(videos)}")
    return videos


def ambil_komentar(info_video):
    """Ambil semua komentar (dan balasan) dari satu video."""
    vid = info_video["video_id"]
    rows = []
    token = None
    jumlah_utama = 0

    while True:
        try:
            res = youtube.commentThreads().list(
                part="snippet,replies" if INCLUDE_REPLIES else "snippet",
                videoId=vid,
                maxResults=100,
                pageToken=token,
                textFormat="plainText",
                order="time",
            ).execute()
        except HttpError as e:
            alasan = str(e)
            if "commentsDisabled" in alasan:
                print("   - komentar dinonaktifkan")
            elif "quotaExceeded" in alasan:
                print("   ! KUOTA HABIS, berhenti. Coba lagi besok.")
                raise
            else:
                print(f"   ! Error: {alasan[:120]}")
            break

        for thread in res.get("items", []):
            top = thread["snippet"]["topLevelComment"]
            rows.append(buat_baris(info_video, top, tipe="komentar", id_induk=None))
            jumlah_utama += 1

            if INCLUDE_REPLIES and "replies" in thread:
                for rep in thread["replies"]["comments"]:
                    rows.append(buat_baris(info_video, rep, tipe="balasan", id_induk=top["id"]))

        if MAX_COMMENTS_PER_VIDEO and jumlah_utama >= MAX_COMMENTS_PER_VIDEO:
            break
        token = res.get("nextPageToken")
        if not token:
            break

    return rows


def buat_baris(info_video, komentar, tipe, id_induk):
    sn = komentar["snippet"]
    return {
        "judul_video": info_video["judul_video"],
        "video_id": info_video["video_id"],
        "channel": info_video["channel"],
        "tanggal_video_diunggah": info_video["tanggal_video_diunggah"],
        "kata_kunci_pencarian": info_video["kata_kunci_pencarian"],
        "comment_id": komentar["id"],
        "tipe": tipe,
        "id_komentar_induk": id_induk,
        "nama_penulis": sn.get("authorDisplayName"),
        "isi_komentar": sn.get("textDisplay"),
        "jumlah_like": sn.get("likeCount"),
        "tanggal_komentar": sn.get("publishedAt"),
        "tanggal_komentar_diedit": sn.get("updatedAt"),
        "tanggal_scraping": SCRAPED_AT,
    }


def main():
    videos = cari_video()
    semua = []
    try:
        for i, info in enumerate(videos.values(), 1):
            print(f"[{i}/{len(videos)}] {info['judul_video'][:70]}")
            baris = ambil_komentar(info)
            print(f"   -> {len(baris)} komentar")
            semua.extend(baris)
    except HttpError:
        print("Proses dihentikan lebih awal, data yang sudah terkumpul tetap disimpan.")

    if not semua:
        print("Tidak ada komentar yang terkumpul.")
        return

    df = pd.DataFrame(semua).drop_duplicates(subset="comment_id")
    # utf-8-sig supaya emoji dan huruf dibaca benar saat dibuka di Excel
    df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    df.to_excel(OUTPUT_XLSX, index=False)
    print(f"\nSelesai. {len(df)} komentar dari {df['video_id'].nunique()} video.")
    print(f"Tersimpan: {OUTPUT_CSV} dan {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()