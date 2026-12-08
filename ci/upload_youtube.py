"""Upload every finished video in results/ that hasn't been uploaded yet, in the
@R3ddit-Universe format (title, description, tags, category, language), plus English
subtitles generated from the post text.

Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (from ci/get_youtube_token.py)
Optional: YT_PRIVACY (public|unlisted|private, default public), CHANNEL_NAME (default "Reddit Universe"),
          DRY_RUN=1 (print the metadata that would be sent, no API calls)
"""
import glob
import json
import os
import sys

DATA = "video_creation/data/videos.json"
UPLOADED = "video_creation/data/uploaded.json"
DASHES = "-" * 98

# Same tags / hashtags the channel already uses per subreddit.
BASE_TAGS = ["reddituniverse", "reddit", "redditstories"]
SUB_STYLE = {
    "amitheasshole": (["amitheasshole", "aita"], "#amitheasshole #aita"),
    "aitah": (["aitah", "aita"], "#aitah #aita"),
    "relationship_advice": (["relationship advice"], "#relationshipadvice"),
    "entitledparents": (["entitledparents", "parents"], "#entitledpeople #parents #entitledparents"),
    "trueoffmychest": (["trueoffmychest"], "#trueoffmychest"),
}


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def yt_title(title: str) -> str:
    """Channel style: the post title as-is; cut with ' ...' if over YouTube's 100-char limit."""
    title = " ".join(title.replace("<", "").replace(">", "").split())
    return title if len(title) <= 100 else title[:96].rsplit(" ", 1)[0] + " ..."


def build_metadata(meta: dict, channel: str) -> dict:
    sub = (meta.get("subreddit") or "").strip()
    extra_tags, extra_hash = SUB_STYLE.get(sub.lower(), ([sub.lower()] if sub else [], f"#{sub.lower()}" if sub else ""))
    title = meta["title"].strip()
    urls = meta.get("urls") or []
    if len(urls) > 1:  # multi-part [Full Story]
        links = "Link to posts: This complete story consists of these posts:\n" + "\n".join(
            f"Part {i}: {u}" for i, u in enumerate(urls, 1)
        )
    else:
        links = f"Link to post: {meta.get('url', '')}"
    desc = (
        f"{title} ... {channel}\n\n{DASHES}\n\n"
        f"{links}\n\n{DASHES}\n\n"
        f"#reddituniverse #reddit #redditstories {extra_hash}".strip()
    )
    desc = desc.replace("<", "").replace(">", "")[:4900]  # YouTube rejects < > and >5000 chars
    return {
        "snippet": {
            "title": yt_title(title),
            "description": desc,
            "tags": BASE_TAGS + extra_tags,
            "categoryId": "22",  # People & Blogs (same as existing uploads)
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": os.environ.get("YT_PRIVACY") or "public",
            "selfDeclaredMadeForKids": False,
        },
    }


def pending_videos():
    done = {v["filename"]: v for v in load(DATA, [])}
    uploaded = set(load(UPLOADED, []))
    for path in sorted(glob.glob("results/*/*.mp4"), key=os.path.getmtime):
        base = path[:-4]
        meta = load(base + ".json", None)
        if meta is None:  # fallback for videos rendered without the sidecar
            v = done.get(os.path.basename(path), {})
            meta = {"id": v.get("id", base), "title": v.get("reddit_title") or os.path.basename(base), "subreddit": "", "url": ""}
        if meta["id"] in uploaded:
            continue
        yield path, base + ".srt", meta


def main():
    channel = os.environ.get("CHANNEL_NAME") or "Reddit Universe"
    todo = list(pending_videos())
    if not todo:
        print("No new videos in results/ - nothing to upload")
        sys.exit(1)

    if os.environ.get("DRY_RUN"):
        for path, srt, meta in todo:
            thumb = path[:-4] + ".png"
            print(json.dumps({"file": path, "subtitles": srt if os.path.exists(srt) else None,
                              "thumbnail": thumb if os.path.exists(thumb) else None,
                              **build_metadata(meta, channel)}, indent=2, ensure_ascii=False))
        return

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    uploaded = load(UPLOADED, [])

    for path, srt, meta in todo:
        body = build_metadata(meta, channel)
        print(f"Uploading: {body['snippet']['title']}")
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
        vid = resp["id"]
        print(f"  uploaded: https://www.youtube.com/watch?v={vid}")
        uploaded.append(meta["id"])
        with open(UPLOADED, "w", encoding="utf-8") as f:
            json.dump(uploaded, f, indent=2)

        thumb = path[:-4] + ".png"
        if os.path.exists(thumb):
            try:  # needs a phone-verified channel; Shorts feed may still show a frame instead
                yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb, mimetype="image/png")).execute()
                print("  thumbnail set")
            except HttpError as e:
                print(f"  WARNING: thumbnail not set (verify your channel by phone to allow it): {e}")

        if os.path.exists(srt):
            try:
                yt.captions().insert(
                    part="snippet",
                    body={"snippet": {"videoId": vid, "language": "en", "name": "English", "isDraft": False}},
                    media_body=MediaFileUpload(srt, mimetype="application/octet-stream"),
                ).execute()
                print("  subtitles added")
            except HttpError as e:  # video stays up even if captions fail
                print(f"  WARNING: subtitles not added: {e}")


if __name__ == "__main__":
    main()
