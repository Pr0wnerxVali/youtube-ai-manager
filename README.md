# YouTube AI Manager — three-channel GitLab starter

This repository now includes a starter pipeline for three separately authorized YouTube channels. It creates original scripts, synthetic narration and simple text-card Shorts, then uploads them using the YouTube Data API.

## Setup
1. Replace the three sample topics in `channels/config.yaml`.
2. Create or use three existing YouTube channels. This project does not create Google accounts.
3. In Google Cloud, enable YouTube Data API v3 and create an OAuth client (Desktop app).
4. Locally install dependencies and authorize each channel:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python scripts/authorize_channel.py --channel channel_1
   python scripts/authorize_channel.py --channel channel_2
   python scripts/authorize_channel.py --channel channel_3
   ```
5. Add masked GitLab CI/CD variables: `OPENAI_API_KEY`, `YT_CHANNEL_1_TOKEN_B64`, `YT_CHANNEL_2_TOKEN_B64`, `YT_CHANNEL_3_TOKEN_B64`. Each token value is the base64 encoding of its corresponding OAuth JSON file.
6. Import this GitHub repository into GitLab (or mirror it) and run a manual pipeline. Upload privacy defaults to **private**.
7. Verify each upload in YouTube Studio. Only then consider enabling public publishing and create a GitLab pipeline schedule.

## Important
This is an MVP: it produces simple text-card Shorts with narration, not cinematic footage. Review all content for accuracy and originality. Follow YouTube policies for spam/repetitive content, copyright, synthetic media disclosure and monetization. Never commit OAuth tokens, client secrets, or API keys. Begin with private uploads and inspect outputs.
