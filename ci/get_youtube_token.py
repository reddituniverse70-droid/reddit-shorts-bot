"""Run ONCE on your own computer to get a YouTube refresh token.

1. Google Cloud console -> new project -> enable "YouTube Data API v3".
2. OAuth consent screen: External, add your Google account as a test user, then click
   "PUBLISH APP" (In production) so the refresh token doesn't expire after 7 days.
3. Credentials -> Create OAuth client ID -> "Desktop app" -> download JSON as client_secret.json
   into this folder.
4. python ci/get_youtube_token.py  -> log in with the channel's Google account.
Copy the three printed values into GitHub repo secrets.
"""
import json

from google_auth_oauthlib.flow import InstalledAppFlow

# upload = post videos; force-ssl = add subtitle tracks
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", scopes=SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
client = json.load(open("client_secret.json"))["installed"]
print("\nAdd these as GitHub secrets:\n")
print("YT_CLIENT_ID     =", client["client_id"])
print("YT_CLIENT_SECRET =", client["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
