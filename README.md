# Any Video Downloader

A local, privacy-friendly media downloader with two interfaces: a polished **Streamlit** web app for desktop use and a **FastAPI** service for programmatic downloads. Paste a public URL and save video, audio, images, or whole posts to your machine.

Powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [gallery-dl](https://github.com/mikf/gallery-dl).

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.68-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat&logo=fastapi&logoColor=white)

## Screenshots

<p align="center">
  <img src="D:\MY_PROJECTS\anyvideo downloader\screenshot\image.png" alt="Any Video Downloader home screen" width="800">
</p>

## Features

- Download **video + audio**, **video only**, or **audio only** (MP3 at 192 kbps when FFmpeg is available).
- Supports video platforms via yt-dlp and image/gallery sites via gallery-dl.
- Automatic engine selection: gallery-first for Instagram, X/Twitter, TikTok, Pinterest, Tumblr, Flickr, Pixiv, Bluesky, DeviantArt, ArtStation, Weibo, and more.
- Automatic fallback between engines when one finds nothing.
- Downloads a single file directly or bundles multiple files into a ZIP archive (API).
- Desktop folder picker in the Streamlit app; downloads are moved to your chosen folder with collision-safe names.
- Local-first: media is processed on your machine and temporary files are cleaned up.
- Built-in SSRF protection: blocks localhost/private networks, credentials in URLs, and non-standard ports.
- Configurable limits for file count, file size, and download timeout.
- Optional cookies file for sites that require authentication, and optional Node.js runtime for yt-dlp signature handling.

## Tech Stack

| Layer | Technology |
| --- | --- |
| UI | Streamlit (custom CSS, dark glass theme) |
| API | FastAPI + Uvicorn |
| Video/audio | yt-dlp |
| Galleries/images | gallery-dl |
| Validation | Pydantic |
| Config | python-dotenv / environment variables |

## Project Structure

```text
anyvideo downloader/
├── app.py                  # Streamlit desktop UI
├── main.py                 # FastAPI service + shared download logic
├── requirements.txt        # Python dependencies
├── .streamlit/
│   └── config.toml         # Streamlit dark theme config
├── screenshots/
│   └── home.png            # README screenshot
└── README.md
```

## Requirements

- Python **3.10+**
- [FFmpeg](https://ffmpeg.org/) on `PATH` (recommended, needed for MP3 extraction and some merges)
- [Node.js](https://nodejs.org/) on `PATH` (optional, improves yt-dlp support for some sites)

## Installation

```bash
git clone https://github.com/ihtishamali6163/any_video_downloader.git
cd any_video_downloader

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Usage

### Streamlit app (desktop)

```bash
streamlit run app.py
```

Open `http://localhost:8501`, paste a URL, choose the download type, and click **Download**. A native folder picker asks where to save the files.

> The folder picker uses Tkinter, so the Streamlit app is intended for local desktop use. For headless or server deployments, use the API.

### FastAPI service

```bash
uvicorn main:app --reload
```

- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

#### Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Service metadata and links |
| `GET` | `/health` | Health check |
| `POST` | `/download` | Download media from a public URL |

#### Download request

```json
{
  "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "mode": "both"
}
```

`mode` accepts:

- `both` – video with audio (default)
- `video` – video only
- `audio` – audio only

The response is the downloaded file, or a ZIP archive when the post contains multiple files. The `X-Media-Count` response header reports how many files were included.

#### Examples

```bash
# Save the result to a file
curl -X POST http://localhost:8000/download \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "mode": "audio"}' \
  -o media
```

```powershell
# PowerShell
Invoke-WebRequest -Uri "http://localhost:8000/download" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ","mode":"both"}' `
  -OutFile "media"
```

#### Error responses

| Status | Meaning |
| --- | --- |
| `400` | Invalid URL, private/local address, or disallowed port |
| `422` | No downloadable media found |
| `500` | Unexpected internal error |
| `504` | Download timed out |

## Configuration

All settings are optional environment variables (a `.env` file is supported):

| Variable | Default | Description |
| --- | --- | --- |
| `MAX_FILES` | `20` | Maximum number of files/downloads per request |
| `MAX_FILE_SIZE_MB` | `500` | Maximum size per file in MB |
| `DOWNLOAD_TIMEOUT_SECONDS` | `600` | Timeout for gallery-dl subprocess downloads |
| `COOKIES_FILE` | *(unset)* | Path to a Netscape-format cookies file |
| `CORS_ORIGINS` | `*` | Comma-separated allowed origins |

Example `.env`:

```env
MAX_FILES=25
MAX_FILE_SIZE_MB=750
DOWNLOAD_TIMEOUT_SECONDS=900
CORS_ORIGINS=http://localhost:3000,http://localhost:8501
```

## How It Works

1. The URL is validated (scheme, host, credentials, port).
2. The API verifies the host resolves to a public IP address.
3. The downloader picks an engine order:
   - Gallery-first domains → gallery-dl, then yt-dlp
   - Everything else → yt-dlp, then gallery-dl
4. yt-dlp downloads to MP4 (falling back to MKV if merging fails); audio mode extracts MP3 when FFmpeg is present.
5. If the first engine yields no files, the second engine is tried.
6. Temporary junk files (`.part`, `.json`, subtitles, etc.) are filtered out.
7. The Streamlit app moves results to your selected folder; the API streams a file or ZIP and cleans up the temporary directory.

## Security and Privacy

- Media is downloaded and processed locally; nothing is uploaded to a third party.
- Private, loopback, link-local, and reserved IP addresses are rejected to prevent SSRF.
- URLs containing credentials are rejected.
- Only ports `80` and `443` are allowed.
- Downloaded files are sanitized for Windows filenames and reserved names.
- Temporary working directories are removed after each request.

## Limitations

- Only publicly accessible URLs are supported; login-protected content may require a cookies file.
- Some sites change frequently and may require an up-to-date yt-dlp/gallery-dl (`pip install -U yt-dlp gallery-dl`).
- FFmpeg is required for audio extraction and some video merges.
- The Streamlit folder picker only works on a local desktop session.

## Disclaimer

This project is intended for downloading content you own or have permission to download. Respect the terms of service of each website and applicable copyright laws. The authors are not responsible for misuse.

## Acknowledgements

- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [gallery-dl](https://github.com/mikf/gallery-dl)
- [Streamlit](https://streamlit.io/)
- [FastAPI](https://fastapi.tiangolo.com/)
