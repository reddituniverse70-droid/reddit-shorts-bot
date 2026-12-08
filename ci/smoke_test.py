"""Offline test: TTS + images + final render on a sample story (no Reddit/YouTube). Needs config.toml
and background files in assets/backgrounds. Run: python ci/smoke_test.py"""
import os, sys
sys.path.insert(0, os.getcwd())
os.makedirs("video_creation/data", exist_ok=True)
if not os.path.exists("video_creation/data/videos.json"):
    open("video_creation/data/videos.json", "w").write("[]")
from pathlib import Path
from utils import settings
d = Path().absolute()
settings.check_toml(f"{d}/utils/.config.template.toml", f"{d}/config.toml")
from utils.posttextparser import posttextparser
from video_creation.voices import save_text_to_mp3
from video_creation.screenshot_downloader import get_screenshots_of_reddit_posts
body = ("I have been with my partner for five years. Last week my sister asked to move in with us. "
        "I said no because we barely have room. Now my whole family is calling me selfish. "
        "My partner supports me but my mom has stopped talking to me. So, AITA?")
obj = {"thread_url": "https://reddit.com/r/AmItheAsshole/comments/smoke1", "thread_title": "AITA for not letting my sister move in?",
       "thread_id": "smoke1", "is_nsfw": False, "comments": [], "thread_post": posttextparser(body)}
length, n = save_text_to_mp3(obj)
print("TTS length", round(length, 1), "clips", n)
get_screenshots_of_reddit_posts(obj, n)
print(sorted(os.listdir("assets/temp/smoke1/png")), sorted(os.listdir("assets/temp/smoke1/mp3")))
import math
from video_creation.background import chop_background, get_background_config
from video_creation.final_video import make_final_video
bg = {"video": get_background_config("video"), "audio": get_background_config("audio")}
obj["thread_title"] = "AITA for not letting my sister move in?"
chop_background(bg, math.ceil(length), obj)
make_final_video(n, math.ceil(length), obj, bg)
import glob; print("OUTPUT:", glob.glob("results/*/*.mp4"))
