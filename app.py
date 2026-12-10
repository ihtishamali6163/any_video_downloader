from __future__ import annotations

import html
import shutil
import tempfile
from pathlib import Path

import streamlit as st

from main import _assert_public_url, _clean_error, _download_media

st.set_page_config(
    page_title="Any Video Downloader",
    page_icon="⬇️",
    layout="centered",
    initial_sidebar_state="collapsed",
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, .stApp, [class*="css"] {
    font-family: 'Plus Jakarta Sans', 'Segoe UI', system-ui, sans-serif;
}

.stApp {
    background:
        radial-gradient(1100px 620px at 10% -12%, rgba(124, 58, 237, .30), transparent 62%),
        radial-gradient(900px 540px at 98% -4%, rgba(37, 99, 235, .24), transparent 58%),
        radial-gradient(820px 520px at 50% 115%, rgba(14, 165, 233, .16), transparent 60%),
        #06080F;
    background-attachment: fixed;
}

header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer, [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stAppDeployButton"] {
    display: none !important;
}

.block-container {
    max-width: 800px;
    padding-top: 1.4rem;
    padding-bottom: 1rem;
}

/* ---------- hero ---------- */
.hero { text-align: center; padding: 1.2rem 0 1.6rem; }
.hero-badge {
    width: 86px; height: 86px; margin: 0 auto 1.35rem;
    border-radius: 26px;
    display: grid; place-items: center;
    background: linear-gradient(160deg, #A78BFA 0%, #7C3AED 55%, #4C1D95 100%);
    box-shadow:
        0 8px 0 #2E1065,
        0 28px 52px -12px rgba(124, 58, 237, .70),
        0 12px 22px -10px rgba(0, 0, 0, .60),
        inset 0 2px 1px rgba(255, 255, 255, .48),
        inset 0 -7px 14px rgba(0, 0, 0, .38);
    animation: float 5.5s ease-in-out infinite;
}
.hero-badge svg { width: 38px; height: 38px; filter: drop-shadow(0 2px 3px rgba(0, 0, 0, .45)); }
@keyframes float {
    0%, 100% { transform: translateY(0) rotate(-2deg); }
    50% { transform: translateY(-9px) rotate(2deg); }
}
.hero h1 {
    margin: 0; font-size: 2.65rem; line-height: 1.08;
    font-weight: 800; letter-spacing: -.03em; color: #F3F5FB;
    text-shadow: 0 2px 18px rgba(0, 0, 0, .45);
}
.hero h1 span {
    background: linear-gradient(92deg, #C4B5FD 0%, #8B5CF6 46%, #38BDF8 100%);
    -webkit-background-clip: text; background-clip: text;
    color: transparent;
}
.hero p {
    margin: .85rem auto 0; max-width: 48ch;
    color: #98A2B8; font-size: 1.02rem; line-height: 1.6;
}

/* ---------- glass card ---------- */
[data-testid="stVerticalBlock"].st-key-download_card {
    border: 1.6px solid transparent !important;
    background:
        linear-gradient(165deg, #12161F 0%, #0A0D14 55%, #0D111A 100%) padding-box,
        linear-gradient(135deg, #F8DE8A 0%, #C9972B 22%, #FFF0BE 45%, #A8761B 68%, #F1CE6B 88%, #B8860B 100%) border-box !important;
    border-radius: 26px;
    padding: 1.5rem 1.5rem 1.65rem;
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    box-shadow:
        0 36px 72px -28px rgba(0, 0, 0, .85),
        0 12px 30px -14px rgba(0, 0, 0, .55),
        0 0 16px -6px rgba(241, 206, 107, .20),
        inset 0 1px 0 rgba(255, 255, 255, .05);
}

/* ---------- labels ---------- */
[data-testid="stWidgetLabel"] p {
    text-transform: uppercase;
    letter-spacing: .16em;
    font-size: .7rem !important;
    font-weight: 800 !important;
    color: #8E97B0 !important;
}

/* ---------- url input (inset 3D) ---------- */
[data-testid="stTextInput"] div[data-baseweb="input"] {
    background: rgba(6, 9, 18, .78) !important;
    border: 1px solid rgba(255, 255, 255, .09) !important;
    border-radius: 15px !important;
    box-shadow:
        inset 0 2px 7px rgba(0, 0, 0, .60),
        inset 0 -1px 0 rgba(255, 255, 255, .04);
    transition: border-color .2s ease, box-shadow .2s ease;
}
[data-testid="stTextInput"] div[data-baseweb="input"]:focus-within {
    border-color: rgba(139, 92, 246, .85) !important;
    box-shadow:
        0 0 0 4px rgba(139, 92, 246, .18),
        0 10px 26px -14px rgba(124, 58, 237, .55),
        inset 0 2px 7px rgba(0, 0, 0, .60);
}
[data-testid="stTextInput"] input {
    color: #E9EDF7 !important;
    font-size: 1.02rem !important;
    padding: .78rem 1rem !important;
}
[data-testid="stTextInput"] input::placeholder { color: #5A6478 !important; }

/* ---------- segmented control (3D tabs) ---------- */
[data-testid="stButtonGroup"] { gap: .55rem; }
[data-testid="stButtonGroup"] button {
    flex: 1 1 0;
    min-height: 3.05rem;
    border-radius: 15px;
    font-weight: 700;
    font-size: .92rem;
    transition: transform .16s ease, box-shadow .16s ease, background .2s ease, color .2s ease, border-color .2s ease;
}
button[data-variant="segmented_control"] {
    background: linear-gradient(180deg, rgba(255, 255, 255, .09), rgba(255, 255, 255, .025)) !important;
    border: 2px solid #000000 !important;
    color: #A9B2C7 !important;
    box-shadow:
        0 5px 0 rgba(0, 0, 0, .45),
        0 14px 24px -10px rgba(0, 0, 0, .60),
        inset 0 1px 0 rgba(255, 255, 255, .14) !important;
}
button[data-variant="segmented_control"]:hover {
    transform: translateY(-2px);
    color: #E9EDF7 !important;
    border-color: #000000 !important;
    box-shadow:
        0 7px 0 rgba(0, 0, 0, .45),
        0 20px 32px -10px rgba(0, 0, 0, .65),
        inset 0 1px 0 rgba(255, 255, 255, .18) !important;
}
button[data-variant="segmented_control"]:active {
    transform: translateY(3px);
    box-shadow:
        0 2px 0 rgba(0, 0, 0, .45),
        0 8px 16px -10px rgba(0, 0, 0, .6),
        inset 0 1px 0 rgba(255, 255, 255, .10) !important;
}
button[data-variant="segmented_control"][aria-checked="true"] {
    background: linear-gradient(180deg, #A78BFA 0%, #7C3AED 55%, #6D28D9 100%) !important;
    border: 2px solid #000000 !important;
    color: #FFFFFF !important;
    text-shadow: 0 1px 2px rgba(0, 0, 0, .35);
    box-shadow:
        0 5px 0 #341478,
        0 18px 32px -10px rgba(124, 58, 237, .75),
        inset 0 1px 0 rgba(255, 255, 255, .45),
        inset 0 -2px 0 rgba(0, 0, 0, .25) !important;
}
button[data-variant="segmented_control"][aria-checked="true"]:hover { transform: translateY(-2px); }
button[data-variant="segmented_control"][aria-checked="true"]:active {
    transform: translateY(3px);
    box-shadow:
        0 2px 0 #341478,
        0 10px 20px -10px rgba(124, 58, 237, .70),
        inset 0 1px 0 rgba(255, 255, 255, .35) !important;
}

/* ---------- primary download button (3D) ---------- */
[data-testid="stBaseButton-primary"] {
    width: 100%;
    min-height: 3.6rem;
    border: 2px solid #000000 !important;
    border-radius: 17px;
    background: linear-gradient(180deg, #A78BFA 0%, #7C3AED 48%, #5B21B6 100%) !important;
    color: #FFFFFF !important;
    letter-spacing: .03em;
    text-shadow: 0 1px 2px rgba(0, 0, 0, .40);
    box-shadow:
        0 7px 0 #341478,
        0 28px 50px -14px rgba(124, 58, 237, .70),
        inset 0 2px 0 rgba(255, 255, 255, .45),
        inset 0 -3px 0 rgba(0, 0, 0, .28) !important;
    transition: transform .16s ease, box-shadow .16s ease, filter .16s ease;
}
[data-testid="stBaseButton-primary"] p {
    font-size: 1.08rem !important;
    font-weight: 800 !important;
    letter-spacing: .03em;
}
[data-testid="stBaseButton-primary"]:hover {
    transform: translateY(-2px);
    filter: saturate(1.12) brightness(1.05);
    box-shadow:
        0 9px 0 #341478,
        0 34px 60px -14px rgba(124, 58, 237, .80),
        inset 0 2px 0 rgba(255, 255, 255, .50),
        inset 0 -3px 0 rgba(0, 0, 0, .28) !important;
}
[data-testid="stBaseButton-primary"]:active {
    transform: translateY(5px);
    box-shadow:
        0 2px 0 #341478,
        0 12px 24px -12px rgba(124, 58, 237, .70),
        inset 0 2px 6px rgba(0, 0, 0, .25) !important;
}

/* ---------- alerts, spinner, captions ---------- */
[data-testid="stAlert"] {
    border: 1px solid rgba(255, 255, 255, .08);
    border-radius: 16px;
    backdrop-filter: blur(10px);
    box-shadow: 0 16px 34px -20px rgba(0, 0, 0, .80);
}
[data-testid="stSpinner"] { color: #A78BFA; }
[data-testid="stCaptionContainer"] { color: #6E778D; }

/* ---------- result card ---------- */
.result-card {
    margin-top: .35rem;
    border-radius: 18px;
    border: 1px solid rgba(74, 222, 128, .26);
    background: linear-gradient(160deg, rgba(74, 222, 128, .10), rgba(74, 222, 128, .03));
    box-shadow:
        0 20px 44px -24px rgba(0, 0, 0, .80),
        inset 0 1px 0 rgba(255, 255, 255, .08);
    padding: 1rem 1.15rem;
}
.result-card h4 { margin: 0 0 .55rem; color: #D6FBE3; font-size: .95rem; font-weight: 700; }
.file-pill {
    display: flex; align-items: center; gap: .55rem;
    padding: .5rem .7rem; margin-top: .45rem;
    border-radius: 12px;
    background: rgba(255, 255, 255, .05);
    border: 1px solid rgba(255, 255, 255, .08);
    color: #DDE3F0; font-size: .88rem;
    box-shadow:
        inset 0 1px 0 rgba(255, 255, 255, .06),
        0 8px 16px -10px rgba(0, 0, 0, .80);
}
.file-pill .dot {
    width: .5rem; height: .5rem; border-radius: 50%;
    background: #4ADE80;
    box-shadow: 0 0 10px rgba(74, 222, 128, .90);
    flex: 0 0 auto;
}
.file-pill .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* ---------- footer ---------- */
.foot { text-align: center; margin-top: 2rem; color: #525B70; font-size: .8rem; letter-spacing: .04em; }
.foot b { color: #8B93AB; font-weight: 600; }
</style>
"""

HERO = """
<div class="hero">
    <div class="hero-badge">
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M12 4v11m0 0 4.2-4.2M12 15l-4.2-4.2"
                  stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M5 19.5h14" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round"/>
        </svg>
    </div>
    <h1>Any <span>Video</span> Downloader</h1>
    <p>Paste a link, choose your format, and save it anywhere on your PC.
       Powered by yt-dlp and gallery-dl.</p>
</div>
"""

MODE_MAP = {
    "Video + Audio": "both",
    "Video only": "video",
    "Audio only": "audio",
}


def pick_folder() -> str:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    folder = filedialog.askdirectory(title="Select download folder")
    root.destroy()
    return folder


def move_files(files: list[Path], target: Path) -> list[Path]:
    target.mkdir(parents=True, exist_ok=True)
    moved: list[Path] = []
    for file in files:
        destination = target / file.name
        counter = 2
        while destination.exists():
            destination = target / f"{file.stem}_{counter}{file.suffix}"
            counter += 1
        shutil.move(str(file), str(destination))
        moved.append(destination)
    return moved


st.markdown(CSS, unsafe_allow_html=True)
st.markdown(HERO, unsafe_allow_html=True)

with st.container(border=True, key="download_card"):
    url = st.text_input(
        "Video URL",
        placeholder="https://www.youtube.com/watch?v=...",
    )

    mode_label = st.segmented_control(
        "Download type",
        options=list(MODE_MAP.keys()),
        default="Video + Audio",
        selection_mode="single",
        width="stretch",
    )

    clicked = st.button("Download", type="primary", width="stretch")

if clicked:
    mode_label = mode_label or "Video + Audio"
    mode = MODE_MAP[mode_label]

    if not url.strip():
        st.error("Please enter a URL.") 
        st.stop()

    folder = pick_folder()
    if not folder:
        st.warning("No folder selected.")
        st.stop()

    workdir = Path(tempfile.mkdtemp(prefix="anydown-"))
    try:
        with st.spinner("Downloading... this can take a while."):
            title, files, errors = _download_media(url.strip(), workdir, mode)

        if not files:
            st.error(errors or "No downloadable media was found at this URL.")
            st.stop()

        moved = move_files(files, Path(folder))
        st.success(f"Downloaded {len(moved)} file(s) to {folder}")

        pills = "".join(
            f'<div class="file-pill"><span class="dot"></span>'
            f'<span class="name">{html.escape(path.name)}</span></div>'
            for path in moved
        )
        st.markdown(
            f'<div class="result-card"><h4>Saved files</h4>{pills}</div>',
            unsafe_allow_html=True,
        )
        if title:
            st.caption(f"Title: {title}")
    except Exception as exc:
        st.error(f"Download failed: {_clean_error(exc)}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

st.markdown(
    '<div class="foot">Built with <b>yt-dlp</b> + <b>gallery-dl</b>'
    ' &nbsp;·&nbsp; Runs locally &nbsp;·&nbsp; Your data never leaves this machine</div>',
    unsafe_allow_html=True,
)
