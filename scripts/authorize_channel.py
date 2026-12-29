import argparse
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
parser = argparse.ArgumentParser()
parser.add_argument("--channel", required=True, choices=["channel_1", "channel_2", "channel_3"])
parser.add_argument("--client-secrets", default="client_secret.json")
args = parser.parse_args()

flow = InstalledAppFlow.from_client_secrets_file(args.client_secrets, SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
with open(f"{args.channel}.json", "w", encoding="utf-8") as f:
    f.write(creds.to_json())
print(f"Created {args.channel}.json; keep it secret and never commit it.")
