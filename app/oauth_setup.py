"""Run locally once to authorize the YouTube channel and print a token JSON for secure storage."""
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]

def main():
    path = Path("client_secret.json")
    if not path.exists():
        raise SystemExit("Download your Google OAuth Desktop client JSON and save it as client_secret.json in this folder.")
    flow = InstalledAppFlow.from_client_secrets_file(str(path), SCOPES)
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print("\nCopy the JSON below into the YOUTUBE_TOKEN_JSON secret in GitHub Actions. Never commit it.\n")
    print(credentials.to_json())

if __name__ == "__main__":
    main()
