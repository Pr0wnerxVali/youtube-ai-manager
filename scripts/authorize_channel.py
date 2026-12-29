import argparse
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--channel", required=True, choices=["channel_1", "channel_2"])
parser.add_argument("--client-secrets", default=str(ROOT / "client_secret.json"))
args = parser.parse_args()

flow = InstalledAppFlow.from_client_secrets_file(args.client_secrets, SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

token_dir = ROOT / "tokens"
token_dir.mkdir(exist_ok=True)
token_path = token_dir / f"{args.channel}.json"
token_path.write_text(creds.to_json(), encoding="utf-8")
print(f"Created {token_path}. Keep it secret and never commit it.")
