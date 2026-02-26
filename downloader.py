import asyncio
import glob
import logging
import os
import re
from typing import Optional

import yt_dlp

logger = logging.getLogger(__name__)

PATTERNS = {
    "tiktok": re.compile(r"(https?://)?(www\.|vm\.|vt\.)?tiktok\.com/\S+", re.I),
    "instagram": re.compile(r"(https?://)?(www\.)?instagram\.com/\S+", re.I),
    "youtube": re.compile(
        r"(https?://)?(www\.)?(youtube\.com/shorts/|youtu\.be/)\S+", re.I
    ),
}


def detect_platform(url: str) -> Optional[str]:
    for platform, pattern in PATTERNS.items():
        if pattern.match(url):
            return platform
    return None


def _get_ydl_opts(platform: str, output_dir: str) -> dict:
    base = {
        "outtmpl": os.path.join(output_dir, "%(id)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "merge_output_format": "mp4",
    }

    if platform == "tiktok":
        base.update({
            "format": "download_addr-0/best",
            "extractor_args": {"tiktok": {"webpage_download": ["true"]}},
        })

    elif platform == "instagram":
        base.update({
            "format": "4/bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
        })

    elif platform == "youtube":
        base.update({
            "format": "bestvideo[vcodec^=avc1][height<=720]+bestaudio[ext=m4a]/bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best",
        })

    return base


async def download_video(url: str, platform: str, output_dir: str) -> Optional[str]:
    opts = _get_ydl_opts(platform, output_dir)

    def _download():
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return ydl.prepare_filename(info)

    try:
        filepath = await asyncio.to_thread(_download)

        if not os.path.exists(filepath):
            candidates = glob.glob(os.path.join(output_dir, "*.mp4"))
            if not candidates:
                candidates = glob.glob(os.path.join(output_dir, "*"))
            filepath = candidates[0] if candidates else None

        logger.info(f"Downloaded: {filepath} ({platform})")
        return filepath

    except yt_dlp.utils.DownloadError as e:
        logger.warning(f"yt-dlp DownloadError for {url}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error for {url}: {e}")
        return None
