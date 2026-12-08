"""Offline end-to-end test (no Reddit/YouTube needed): TTS -> images -> render -> .srt + .json.
Needs config.toml (python ci/make_config.py with any REDDIT_* values) and background files in
assets/backgrounds/{video,audio}. Run from the repo root:  python ci/smoke_test.py
Then check the upload metadata with:  DRY_RUN=1 python ci/upload_youtube.py
"""
import math
import os
import sys

sys.path.insert(0, os.getcwd())
os.makedirs("video_creation/data", exist_ok=True)
if not os.path.exists("video_creation/data/videos.json"):
    with open("video_creation/data/videos.json", "w") as f:
        f.write("[]")

from pathlib import Path

from utils import settings

d = Path().absolute()
settings.check_toml(f"{d}/utils/.config.template.toml", f"{d}/config.toml")

from utils.posttextparser import posttextparser
from video_creation.background import chop_background, get_background_config
from video_creation.final_video import make_final_video
from video_creation.screenshot_downloader import get_screenshots_of_reddit_posts
from video_creation.voices import save_text_to_mp3

body = (
    "I have been with my partner for five years and we live in a small two bedroom apartment. "
    "Last week my younger sister asked if she could move in with us for a few months while she looks for a job.\n\n"
    "I said no because the second bedroom is my partner's office and he works from home every single day. "
    "Now my whole family is calling me selfish and saying that family comes first.\n\n"
    "My partner supports my decision but my mom has stopped talking to me completely. "
    "I offered to help my sister pay for a room nearby but she refused. So, AITA?"
)
obj = {
    "thread_url": "https://new.reddit.com/r/AmItheAsshole/comments/smoke1/",
    "post_url": "https://www.reddit.com/r/AmItheAsshole/comments/smoke1/aita_for_not_letting_my_sister_move_in/",
    "subreddit": "AmItheAsshole",
    "thread_title": "AITA for not letting my sister move in with me and my partner?",
    "thread_id": "smoke1",
    "is_nsfw": False,
    "comments": [],
    "thread_post": posttextparser(body),
}
length, n = save_text_to_mp3(obj)
print("TTS length", round(length, 1), "s | story chunks", len(obj["thread_post"]))
get_screenshots_of_reddit_posts(obj, n)
bg = {"video": get_background_config("video"), "audio": get_background_config("audio")}
chop_background(bg, math.ceil(length), obj)
make_final_video(n, math.ceil(length), obj, bg)
import glob

print("OUTPUT:", glob.glob("results/*/*"))
