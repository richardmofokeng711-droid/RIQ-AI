# RIQ AI v1 — simulation-only chart review

This project contains a web interface and a Python backend. Unlike the earlier standalone HTML mock-up, the AI ANALYSIS button calls `/api/analyze`, which sends the 4H and 1H screenshots to a vision-capable model through the OpenAI Responses API.

## Important limits
- Simulation / education only. There is no broker connection and no order execution.
- Screenshot interpretation can misread candles and price labels. It is not a reliable source of live prices.
- The displayed confidence is an evidence-completeness score, NOT a probability of winning.
- The backend refuses to issue a directional signal if it cannot read/anchor prices or verify the required rules.
- A screenshot does not contain future candles or guaranteed market data. Test all outputs against historical data before relying on them.
- Never use this prototype to place real-money trades.

## Run locally (computer required)
1. Install Python 3.10+.
2. In this folder run: `pip install -r requirements.txt`
3. Set `OPENAI_API_KEY` as a server environment variable. Never put it in `static/index.html`, a public repository, or a message.
4. Optional: set `OPENAI_MODEL` (default `gpt-4.1-mini`).
5. Run: `uvicorn app:app --host 127.0.0.1 --port 8000`
6. Open `http://127.0.0.1:8000` in a browser.

## Deployment
Deploy this folder to a Python hosting service that supports FastAPI. Set the secret `OPENAI_API_KEY` in the host's private environment-variable settings. Do not publish the key. The included `Procfile` is a common start command, but each host may require its own setup.

An API key and hosting may involve costs. Get help from a trusted adult before setting up paid API or hosting accounts. Do not send anyone your API key.

## What the AI expects
Upload both a clear 4H screenshot (bias) and a clear 1H screenshot (entry). The app calculates the 1:3 target from the AI-returned entry and stop, rather than accepting a separate guessed target. The model can still be wrong; this is why the app is simulation-only.
