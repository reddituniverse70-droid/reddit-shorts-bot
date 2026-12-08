"""Optional: pre-place background video/audio from a direct link (e.g. a GitHub Release asset,
Dropbox ?dl=1, etc.). Use this if YouTube blocks yt-dlp on GitHub's servers ("Sign in to confirm
you're not a bot"). Env: BACKGROUND_VIDEO_URL, BACKGROUND_AUDIO_URL (both optional)."""
import json
import os
import urllib.request
from pathlib import Path


def place(kind, key, url):
    if not url:
        return
    opts = json.load(open(f"utils/background_{kind}s.json"))
    entry = opts[key]
    target = Path(f"assets/backgrounds/{kind}/{entry[2]}-{entry[1]}")
    if target.is_file():
        print(f"{target} already present")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {kind} -> {target}")
    urllib.request.urlretrieve(url, target)


place("video", os.environ.get("BACKGROUND_VIDEO") or "minecraft", os.environ.get("BACKGROUND_VIDEO_URL", ""))
place("audio", os.environ.get("BACKGROUND_AUDIO") or "lofi", os.environ.get("BACKGROUND_AUDIO_URL", ""))
