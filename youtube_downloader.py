import os
import sys
import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import yt_dlp

# =====================================================
# 1. CONFIGURATION
# =====================================================

DOWNLOAD_DIR = Path.home() / "Downloads" / "YouTube Videos"
BROWSER = "firefox"  # "firefox", "chrome", "edge", or None
MAX_FORMATS_DISPLAYED = 100
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".webm", ".mkv"}

ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "music.youtube.com", "youtu.be",
    "youtube-nocookie.com", "www.youtube-nocookie.com",
}


# =====================================================
# 2. YOUTUBE URL VALIDATION
# =====================================================

def validate_url(url):
    try:
        parsed = urlsplit(url.strip())
        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower() in ALLOWED_HOSTS
            and not parsed.username
            and not parsed.password
            and parsed.port is None
            and bool(parsed.path)
            and parsed.path != "/"
        )
    except ValueError:
        return False


# =====================================================
# 3. FFMPEG DETECTION
# =====================================================

def find_ffmpeg():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return str(Path(ffmpeg_path).parent)

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        packages = (
            Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        )
        if packages.exists():
            for exe in packages.glob(
                "Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"
            ):
                if exe.is_file():
                    return str(exe.parent)

    for folder in (
        Path("C:/ffmpeg/bin"),
        Path("C:/Program Files/FFmpeg/bin"),
        Path("C:/Program Files (x86)/FFmpeg/bin"),
    ):
        if (folder / "ffmpeg.exe").is_file():
            return str(folder)

    return None


# =====================================================
# 4. ENSURE FFMPEG AND FFPROBE ARE AVAILABLE
# =====================================================

def ensure_ffmpeg():
    ffmpeg_path = find_ffmpeg()

    if ffmpeg_path:
        if (Path(ffmpeg_path) / "ffprobe.exe").is_file():
            print("\nFFmpeg and FFprobe detected:", ffmpeg_path)
            return ffmpeg_path
        print("FFmpeg found, but ffprobe.exe is missing.")
        return None

    print("\nFFmpeg was not found.")
    winget = shutil.which("winget")

    if not winget:
        print("Winget is unavailable. Install a full FFmpeg build manually.")
        print("https://ffmpeg.org/download.html")
        return None

    choice = input("Install FFmpeg using Winget? (y/n): ").strip().lower()
    if choice != "y":
        return None

    result = subprocess.run(
        [
            winget, "install", "--id", "Gyan.FFmpeg", "-e",
            "--accept-package-agreements",
            "--accept-source-agreements",
        ],
        check=False,
    )

    if result.returncode != 0:
        print("FFmpeg installation failed.")
        return None

    ffmpeg_path = find_ffmpeg()
    if ffmpeg_path and (Path(ffmpeg_path) / "ffprobe.exe").is_file():
        print("FFmpeg and FFprobe installed successfully.")
        return ffmpeg_path

    print("Installation completed, but tools were not detected.")
    print("Restart the terminal and run the script again.")
    return None


# =====================================================
# 5. OPTIONAL DENO JAVASCRIPT RUNTIME
# =====================================================

def get_js_options():
    if shutil.which("deno"):
        print("Deno JavaScript runtime detected.")
        return {"js_runtimes": {"deno": {}}}

    print("WARNING: Deno not found. Some YouTube formats may be unavailable.")
    return {}


# =====================================================
# 6. BROWSER COOKIE CONFIGURATION
# =====================================================

def get_cookie_options():
    if BROWSER is None:
        return {}
    return {"cookiesfrombrowser": (BROWSER,)}


# =====================================================
# 7. FILE SIZE FORMATTER
# =====================================================

def format_size(size):
    if not size:
        return "Unknown"
    return f"{size / (1024 * 1024):.2f} MB"


# =====================================================
# 8. DOWNLOAD PROGRESS
# =====================================================

def progress_hook(data):
    status = data.get("status")

    if status == "downloading":
        downloaded = data.get("downloaded_bytes", 0)
        total = data.get("total_bytes") or data.get("total_bytes_estimate")
        speed = data.get("speed")

        speed_text = (
            f"{speed / (1024 * 1024):.2f} MB/s"
            if speed else "Calculating..."
        )

        if total:
            percentage = downloaded / total * 100
            sys.stdout.write(
                f"\rProgress: {percentage:.1f}% | Speed: {speed_text}"
            )
        else:
            sys.stdout.write(
                f"\rDownloaded: {format_size(downloaded)} | Speed: {speed_text}"
            )
        sys.stdout.flush()

    elif status == "finished":
        print("\nStream downloaded. Processing...")


# =====================================================
# 9. FETCH VIDEO INFORMATION
# =====================================================

def get_video_information(url):
    options = {
        "quiet": True,
        "no_warnings": False,
        "noplaylist": True,
        "ignoreerrors": False,
        "socket_timeout": 30,
        **get_cookie_options(),
        **get_js_options(),
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        return ydl.extract_info(url, download=False)


# =====================================================
# 10. DISPLAY AVAILABLE VIDEO QUALITIES
# =====================================================

def display_formats(formats):
    video_formats = [
        f for f in formats
        if f.get("height")
        and f.get("vcodec")
        and f.get("vcodec") not in ("none", "images")
    ]

    video_formats.sort(
        key=lambda f: (
            f.get("height") or 0,
            f.get("fps") or 0,
            f.get("tbr") or 0,
        ),
        reverse=True,
    )

    unique_formats = {}
    for fmt in video_formats:
        unique_formats[fmt["format_id"]] = fmt

    video_formats = list(unique_formats.values())

    if not video_formats:
        print("\nNo suitable video formats found.")
        return []

    print("\n" + "=" * 100)
    print("AVAILABLE VIDEO QUALITIES")
    print("=" * 100)
    print(
        f"{'ID':<10}{'QUALITY':<12}{'FPS':<8}{'EXT':<9}"
        f"{'VIDEO CODEC':<18}{'AUDIO':<9}{'SIZE':<12}"
    )
    print("-" * 100)

    for fmt in video_formats[:MAX_FORMATS_DISPLAYED]:
        has_audio = bool(fmt.get("acodec") and fmt.get("acodec") != "none")
        print(
            f"{str(fmt['format_id']):<10}"
            f"{str(fmt.get('height')) + 'p':<12}"
            f"{str(fmt.get('fps') or '-'):<8}"
            f"{str(fmt.get('ext') or '-'):<9}"
            f"{str(fmt.get('vcodec') or '-')[:17]:<18}"
            f"{('Yes' if has_audio else 'No'):<9}"
            f"{format_size(fmt.get('filesize') or fmt.get('filesize_approx')):<12}"
        )

    print("-" * 100)
    if len(video_formats) > MAX_FORMATS_DISPLAYED:
        print(f"Showing first {MAX_FORMATS_DISPLAYED} formats.")

    return video_formats[:MAX_FORMATS_DISPLAYED]


# =====================================================
# 11. BINARY SIGNATURE / MAGIC-BYTE VALIDATION
# =====================================================

def validate_file_signature(file_path):
    file_path = Path(file_path)

    with file_path.open("rb") as file:
        header = file.read(32)

    extension = file_path.suffix.lower()

    # Reject common executable and archive file signatures.
    blocked_signatures = {
        "Windows executable": b"MZ",
        "Linux executable": b"\x7fELF",
        "ZIP archive": b"PK\x03\x04",
        "RAR archive": b"Rar!\x1a\x07",
        "7-Zip archive": b"7z\xbc\xaf\x27\x1c",
        "GZIP archive": b"\x1f\x8b",
        "PDF document": b"%PDF-",
    }

    for file_type, signature in blocked_signatures.items():
        if header.startswith(signature):
            raise RuntimeError(
                f"SECURITY ALERT: File has a {file_type} signature."
            )

    if extension == ".mp4":
        # Common MP4 files have the 'ftyp' box marker at bytes 4-7.
        if len(header) < 8 or header[4:8] != b"ftyp":
            raise RuntimeError("SECURITY ALERT: Invalid MP4 signature.")

    elif extension in (".webm", ".mkv"):
        # WebM and Matroska both use the EBML signature.
        if not header.startswith(b"\x1A\x45\xDF\xA3"):
            raise RuntimeError("SECURITY ALERT: Invalid EBML signature.")

    else:
        raise RuntimeError("SECURITY ALERT: Unsupported file extension.")

    print("Binary signature validation successful.")
    return True


# =====================================================
# 12. DOWNLOADED MEDIA VALIDATION
# =====================================================

def validate_downloaded_file(file_path, ffmpeg_path):
    file_path = Path(file_path)

    if not file_path.is_file():
        raise RuntimeError("Downloaded file does not exist.")

    if file_path.stat().st_size == 0:
        raise RuntimeError("Downloaded file is empty.")

    if file_path.suffix.lower() not in ALLOWED_VIDEO_EXTENSIONS:
        raise RuntimeError(
            f"Blocked: Unsupported file extension: {file_path.suffix}"
        )

    # First inspect the file's initial binary signature.
    validate_file_signature(file_path)

    ffprobe_path = Path(ffmpeg_path) / "ffprobe.exe"
    if not ffprobe_path.is_file():
        raise RuntimeError("FFprobe was not found.")

    try:
        result = subprocess.run(
            [
                str(ffprobe_path),
                "-v", "error",
                "-show_entries", "stream=codec_type",
                "-of", "json",
                str(file_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Media validation timed out.")

    if result.returncode != 0:
        raise RuntimeError(
            "File failed media validation. It may be damaged or unsupported."
        )

    try:
        media_info = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("FFprobe returned invalid media information.")

    stream_types = {
        stream.get("codec_type")
        for stream in media_info.get("streams", [])
    }

    if "video" not in stream_types:
        raise RuntimeError("Blocked: No video stream found.")

    if "audio" not in stream_types:
        raise RuntimeError("Blocked: No audio stream found.")

    print("FFprobe validation successful.")
    print("Video stream: Verified")
    print("Audio stream: Verified")
    return True


# =====================================================
# 13. FIND FINAL DOWNLOADED FILE
# =====================================================

def find_downloaded_file(ydl, result):
    candidates = []

    if result.get("filepath"):
        candidates.append(Path(result["filepath"]))

    try:
        prepared_path = Path(ydl.prepare_filename(result))
        candidates.append(prepared_path)
        for extension in ALLOWED_VIDEO_EXTENSIONS:
            candidates.append(prepared_path.with_suffix(extension))
    except Exception:
        pass

    video_id = result.get("id")
    if video_id:
        for extension in ALLOWED_VIDEO_EXTENSIONS:
            candidates.append(DOWNLOAD_DIR / f"{video_id}{extension}")

    seen = set()
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate in seen:
            continue
        seen.add(candidate)
        if candidate.is_file():
            return candidate

    if video_id:
        for candidate in DOWNLOAD_DIR.glob(f"{video_id}.*"):
            if candidate.is_file():
                return candidate

    return None


# =====================================================
# 14. DOWNLOAD VIDEO WITH AUDIO
# =====================================================

def download_video(url, selected_format):
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    selected_id = selected_format["format_id"]
    has_audio = bool(
        selected_format.get("acodec")
        and selected_format.get("acodec") != "none"
    )

    if has_audio:
        format_selector = selected_id
    else:
        format_selector = (
            f"{selected_id}+bestaudio[ext=m4a]/"
            f"{selected_id}+bestaudio"
        )

    # FFmpeg/FFprobe are required even for formats that already contain audio,
    # because FFprobe performs the final media inspection.
    ffmpeg_path = ensure_ffmpeg()
    if not ffmpeg_path:
        raise RuntimeError(
            "FFmpeg and FFprobe are required for media validation."
        )

    options = {
        "format": format_selector,
        "outtmpl": str(DOWNLOAD_DIR / "%(id)s.%(ext)s"),
        "merge_output_format": "mp4",
        "ffmpeg_location": ffmpeg_path,
        "noplaylist": True,
        "nooverwrites": True,
        "continuedl": True,
        "restrictfilenames": True,
        "windowsfilenames": True,
        "writesubtitles": False,
        "writeautomaticsub": False,
        "writethumbnail": False,
        "socket_timeout": 30,
        "progress_hooks": [progress_hook],
        "quiet": True,
        "no_warnings": False,
        **get_cookie_options(),
        **get_js_options(),
    }

    print("\n" + "=" * 55)
    print("STARTING VIDEO DOWNLOAD")
    print("=" * 55)
    print("Selected quality:", selected_format.get("height"), "p")
    print("Selected format:", selected_id)
    print("Audio:", "Included" if has_audio else "Downloading separately")
    print("Output: MP4 preferred")
    print("Save location:", DOWNLOAD_DIR)

    with yt_dlp.YoutubeDL(options) as ydl:
        result = ydl.extract_info(url, download=True)
        if not result:
            raise RuntimeError("Download failed. No video information returned.")
        downloaded_file = find_downloaded_file(ydl, result)

    if downloaded_file is None:
        raise RuntimeError("Could not locate the final downloaded video file.")

    validate_downloaded_file(downloaded_file, ffmpeg_path)

    print("\nDownload completed and validated successfully!")
    print("Downloaded file:", downloaded_file)


# =====================================================
# 15. MAIN PROGRAM
# =====================================================

def main():
    print("\n" + "=" * 60)
    print("             YOUTUBE VIDEO DOWNLOADER")
    print("=" * 60)
    print("\nSupported website: YouTube")
    print("Audio: Automatically included")
    print("Output: MP4 preferred")
    print("Binary signature validation: Enabled")
    print("Media stream validation: Enabled")
    print("Browser:", BROWSER or "No browser cookies")

    url = input("\nEnter YouTube Video URL: ").strip()

    if not validate_url(url):
        print("\nERROR: Invalid YouTube URL.")
        print("Please enter a valid HTTPS YouTube URL.")
        return

    try:
        print("\nFetching video information...")
        info = get_video_information(url)

        if not info:
            raise RuntimeError("Could not retrieve video information.")

        print("\n" + "=" * 55)
        print("VIDEO INFORMATION")
        print("=" * 55)
        print("Title:", info.get("title", "Unknown"))
        print("Channel:", info.get("uploader", "Unknown"))

        duration = info.get("duration")
        if duration:
            minutes, seconds = divmod(int(duration), 60)
            print(f"Duration: {minutes} minutes {seconds} seconds")

        formats = display_formats(info.get("formats", []))
        if not formats:
            return

        selected_id = input(
            "\nEnter your preferred FORMAT ID: "
        ).strip()

        selected_format = next(
            (fmt for fmt in formats if fmt["format_id"] == selected_id),
            None,
        )

        if not selected_format:
            print("\nERROR: Invalid format ID.")
            return

        print("\n" + "=" * 45)
        print("YOUR SELECTION")
        print("=" * 45)
        print("Resolution:", selected_format.get("height"), "p")
        print("Extension:", selected_format.get("ext"))
        print("FPS:", selected_format.get("fps") or "Unknown")
        print(
            "Estimated video size:",
            format_size(
                selected_format.get("filesize")
                or selected_format.get("filesize_approx")
            ),
        )

        confirmation = input(
            "\nDownload this video with audio? (y/n): "
        ).strip().lower()

        if confirmation != "y":
            print("\nDownload cancelled.")
            return

        download_video(url, selected_format)

        print("\n" + "=" * 55)
        print("DOWNLOAD SUCCESSFUL")
        print("=" * 55)
        print("\nSaved in:")
        print(DOWNLOAD_DIR)

    except KeyboardInterrupt:
        print("\n\nDownload interrupted by user.")

    except Exception as error:
        print("\n" + "=" * 55)
        print("DOWNLOAD ERROR")
        print("=" * 55)
        print(error)
        print("\nTroubleshooting:")
        print("1. Check your internet connection.")
        print("2. Check browser authentication.")
        print("3. Update yt-dlp.")
        print("4. Verify FFmpeg and FFprobe installation.")
        print("5. Check YouTube verification requirements.")
        print("6. Keep Microsoft Defender real-time protection enabled.")


# =====================================================
# 16. PROGRAM ENTRY POINT
# =====================================================

if __name__ == "__main__":
    main()
