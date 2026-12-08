"""Upload every finished video in results/ that hasn't been uploaded yet to YouTube.

Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (from ci/get_youtube_token.py)
Optional: YT_PRIVACY (public|unlisted|private, default public), YT_TAGS (comma separated)
"""
import glob
import json
import os
import sys

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

DATA = "video_creation/data/videos.json"
UPLOADED = "video_creation/data/uploaded.json"


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def main():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    meta = {v["filename"]: v for v in load(DATA, [])}
    uploaded = load(UPLOADED, [])
    privacy = os.environ.get("YT_PRIVACY", "public") or "public"
    tags = [t.strip() for t in os.environ.get("YT_TAGS", "reddit,reddit stories,aita,shorts").split(",") if t.strip()]

    videos = [p for p in glob.glob("results/*/*.mp4")]
    if not videos:
        print("No videos found in results/ - nothing to upload")
        sys.exit(1)

    for path in sorted(videos, key=os.path.getmtime):
        name = os.path.basename(path)
        info = meta.get(name, {})
        rid = info.get("id", name)
        if rid in uploaded:
            continue
        title = (info.get("reddit_title") or os.path.splitext(name)[0]).strip()
        yt_title = (title[:90] + " #shorts") if len(title) <= 90 else (title[:87] + "... #shorts")
        desc = (
            f"{title}\n\nr/{info.get('subreddit', 'reddit')}\n"
            f"Background: {info.get('background_credit', '')}\n\n#reddit #redditstories #shorts"
        )
        body = {
            "snippet": {"title": yt_title, "description": desc, "tags": tags, "categoryId": "24"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
        }
        print(f"Uploading: {yt_title}")
        req = yt.videos().insert(
            part="snippet,status",
            body=body,
            media_body=MediaFileUpload(path, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4"),
        )
        resp = None
        while resp is None:
            status, resp = req.next_chunk()
            if status:
                print(f"  {int(status.progress() * 100)}%")
        print(f"  done: https://youtube.com/shorts/{resp['id']}")
        uploaded.append(rid)
        with open(UPLOADED, "w", encoding="utf-8") as f:
            json.dump(uploaded, f, indent=2)


if __name__ == "__main__":
    main()
