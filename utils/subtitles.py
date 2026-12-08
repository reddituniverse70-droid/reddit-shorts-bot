"""Subtitle (.srt) + metadata sidecar for each finished video.

Cue timings come from the real TTS clip durations (title clip, then one clip per story chunk),
so captions line up with the voice exactly at chunk boundaries; inside a chunk, longer text is split
into short cues proportional to character count.
"""
import json
import re

MAX_WORDS_PER_CUE = 8


def _ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def _split(text: str):
    words = re.sub(r"\s+", " ", text).strip().split(" ")
    return [" ".join(words[i : i + MAX_WORDS_PER_CUE]) for i in range(0, len(words), MAX_WORDS_PER_CUE) if words[i]]


def build_srt(texts, durations) -> str:
    cues, t = [], 0.0
    for text, dur in zip(texts, durations):
        parts = _split(text) or [""]
        total = sum(len(p) for p in parts) or 1
        start = t
        for p in parts:
            end = start + dur * len(p) / total
            if p:
                cues.append((start, end, p))
            start = end
        t += dur
    return "\n".join(f"{i}\n{_ts(a)} --> {_ts(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(cues, 1))


def write_outputs(base_path: str, reddit_obj: dict, durations, background_credit: str = ""):
    """base_path = results/<sub>/<filename> (no extension). Writes .srt and .json next to the .mp4."""
    texts = [reddit_obj["thread_title"]] + list(reddit_obj.get("thread_post") or [])
    with open(base_path + ".srt", "w", encoding="utf-8") as f:
        f.write(build_srt(texts, durations))
    meta = {
        "id": reddit_obj.get("thread_id"),
        "title": reddit_obj["thread_title"],
        "subreddit": reddit_obj.get("subreddit", ""),
        "url": reddit_obj.get("post_url") or reddit_obj.get("thread_url", ""),
        "urls": reddit_obj.get("post_urls") or [],
        "duration": round(sum(durations), 2),
        "background_credit": background_credit,
    }
    make_thumbnail(f"assets/temp/{reddit_obj['thread_id']}/png/title.png", base_path + ".png")
    with open(base_path + ".json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def make_thumbnail(title_card_png: str, out_png: str):
    """1280x720 thumbnail like the channel's: the white title card, large, on a white 16:9 canvas."""
    from PIL import Image

    try:
        card = Image.open(title_card_png).convert("RGBA")
    except FileNotFoundError:
        return
    bbox = card.getchannel("A").getbbox()
    if bbox:
        card = card.crop(bbox)
    scale = min(1200 / card.width, 680 / card.height)
    card = card.resize((int(card.width * scale), int(card.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGB", (1280, 720), "white")
    canvas.paste(card, ((1280 - card.width) // 2, (720 - card.height) // 2), card)
    canvas.save(out_png)
