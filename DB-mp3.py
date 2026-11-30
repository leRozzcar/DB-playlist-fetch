import os
import sqlite3
import yt_dlp
import re
import requests
import io
from mutagen.easyid3 import EasyID3
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC

DB_FILE = input("Enter file path of your database file: \n")
DOWNLOAD_DIR = input("Where do you want the files to be saved? \n")

def sanitize_filename(filename):
    return re.sub(r'[\\/*?:"<>|]', "", str(filename)).strip()

def embed_metadata_and_art(filepath, artist, title, cover_url):
    # Includes metadata
    try:
        # Title and artist metadata
        audio = MP3(filepath, ID3=EasyID3)
        audio['title'] = title
        audio['artist'] = artist
        audio.save()

        # Album Art
        if cover_url:
            try:
                response = requests.get(cover_url, timeout=10)
                if response.status_code == 200:
                    image_data = io.BytesIO(response.content)

                    # ID3 metadata tags
                    tags = ID3(filepath)
                    tags.add(
                        APIC(
                            encoding=3,       # UTF8
                            mime='image/jpeg',
                            type=3,           # 3 = front cover
                            desc=u'Cover',
                            data=response.content
                        )
                    )
                    tags.save()
            except Exception as img_e:
                print(f"   ⚠️  Cover Art error: {img_e}")

        return True
    except Exception as e:
        print(f"   ⚠️  Metadata error: {e}")
        return False

def download_with_ytdlp(url, artist, title):
    clean_artist = sanitize_filename(artist if artist else "Unknown Artist")
    clean_title = sanitize_filename(title)
    output_template = os.path.join(DOWNLOAD_DIR, f"{clean_artist} - {clean_title}.%(ext)s")

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': output_template,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'quiet': True,
        'no_warnings': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        return True
    except Exception as e:
        print(f"Error downloading: {e}")
        return False

def main():
    if not os.path.exists(DOWNLOAD_DIR):
        os.makedirs(DOWNLOAD_DIR)

    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # Cover URL
        query = "SELECT title, artist, url, cover_url FROM favorites"
        cursor.execute(query)
        rows = cursor.fetchall()

        if not rows:
            print("No favorites found.")
            return

        print(f"Found {len(rows)} items. Starting full download\n")

        for title, artist, url, cover_url in rows:
            if not url or "youtube" not in url.lower():
                continue

            clean_artist = sanitize_filename(artist if artist else "Unknown Artist")
            clean_title = sanitize_filename(title)
            expected_file = os.path.join(DOWNLOAD_DIR, f"{clean_artist} - {clean_title}.mp3")

            if os.path.exists(expected_file):
                print(f"Skipping: {clean_artist} - {clean_title}")
                continue

            print(f"Processing: {clean_artist} - {clean_title}")

            # Download
            if download_with_ytdlp(url, artist, title):
                # Tagging
                import time
                time.sleep(1)

                if embed_metadata_and_art(expected_file, artist, title, cover_url):
                    print(f"Downloaded with metadata \n")
                else:
                    print(f"Download failed \n")

        conn.close()
        print(f"\n✨ Script finished! Installed to: {os.path.abspath(DOWNLOAD_DIR)}")

    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
