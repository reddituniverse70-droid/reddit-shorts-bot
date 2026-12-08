"""Build config.toml non-interactively from the template defaults + environment variables.

Required env: REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USERNAME, REDDIT_PASSWORD
Optional env: SUBREDDITS, TTS_VOICE, BACKGROUND_VIDEO, BACKGROUND_AUDIO, VIDEOS_PER_RUN,
              STORY_MAX_CHARS, CHANNEL_NAME, TIKTOK_SESSIONID, ELEVENLABS_API_KEY, OPENAI_API_KEY
"""
import os
import toml

TEMPLATE = "utils/.config.template.toml"


def env(name, default=""):
    v = os.environ.get(name, "")
    return v if v.strip() else default


def fill(node):
    out = {}
    for k, v in node.items():
        if isinstance(v, dict) and not any(x in v for x in ("optional", "explanation", "default", "example")):
            out[k] = fill(v)  # nested section
        else:
            out[k] = v.get("default", "") if isinstance(v, dict) else v
    return out


cfg = fill(toml.load(TEMPLATE))

r = cfg["reddit"]
for k in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USERNAME", "REDDIT_PASSWORD"):
    if not env(k):
        raise SystemExit(f"Missing secret {k} (Reddit blocks anonymous access, an API app is required)")
r["creds"].update(
    client_id=env("REDDIT_CLIENT_ID"),
    client_secret=env("REDDIT_CLIENT_SECRET"),
    username=env("REDDIT_USERNAME"),
    password=env("REDDIT_PASSWORD"),
    **{"2fa": False},
)
r["thread"].update(
    random=True,
    subreddit=env("SUBREDDITS", "AmItheAsshole+relationship_advice+entitledparents"),  # same subs as the channel
    post_id="",
    min_comments=20,
)

s = cfg["settings"]
s.update(
    allow_nsfw=False,
    theme="dark",
    times_to_run=int(env("VIDEOS_PER_RUN", "1")),
    storymode=True,  # read title + post body (matches the R3ddit-Universe style)
    opacity=1.0,
    storymodemethod=1,
    # Measured: free Google TTS speaks ~12 chars/sec (281 chars -> 23 s). Reserve ~100 chars for the title.
    storymode_max_length=int(env("STORY_MAX_CHARS", "0")) or max(200, int(env("MAX_SECONDS", "175")) * 12 - 100),
    resolution_w=1080,
    resolution_h=1920,
    channel_name=env("CHANNEL_NAME", "Reddit Universe"),
)
s["background"].update(
    background_video=env("BACKGROUND_VIDEO", "minecraft"),
    background_audio=env("BACKGROUND_AUDIO", "lofi"),
    background_audio_volume=0.1,
    enable_extra_audio=False,
    background_thumbnail=False,
)
s["tts"].update(
    voice_choice=env("TTS_VOICE", "googletranslate"),  # free, no key needed
    random_voice=False,
    tiktok_sessionid=env("TIKTOK_SESSIONID"),
    elevenlabs_api_key=env("ELEVENLABS_API_KEY"),
    openai_api_key=env("OPENAI_API_KEY"),
    no_emojis=True,
)

with open("config.toml", "w") as f:
    toml.dump(cfg, f)
print("config.toml written")
