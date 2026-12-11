import os, json, base64
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI

ROOT = Path(__file__).parent
app = FastAPI(title="RIQ AI Simulation")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")

def image_data_url(raw: bytes, content_type: str) -> str:
    allowed = {"image/png", "image/jpeg", "image/webp"}
    if content_type not in allowed:
        raise HTTPException(400, "Use a PNG, JPG or WEBP chart image.")
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(400, "Each screenshot must be smaller than 8 MB.")
    return f"data:{content_type};base64," + base64.b64encode(raw).decode("ascii")

@app.post("/api/analyze")
async def analyze(
    market: str = Form(...),
    chart4h: UploadFile = File(...),
    chart1h: UploadFile = File(...)
):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(503, "AI service is not configured on the server. An administrator must set OPENAI_API_KEY securely.")
    if not market.strip():
        raise HTTPException(400, "Market name is required.")
    raw4, raw1 = await chart4h.read(), await chart1h.read()
    url4 = image_data_url(raw4, chart4h.content_type or "")
    url1 = image_data_url(raw1, chart1h.content_type or "")
    client = OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    instructions = """
You are RIQ AI, an educational chart-review assistant. This app is SIMULATION ONLY.
Review two uploaded chart screenshots: first is 4H, second is 1H. Market: {market}.
Use only the user's rulebook:
- 4H determines directional bias using visible BOS/CHOCH and confirmed structure.
- 1H is for entry analysis and FVG detection.
- Confirmed swing high/low requires two candles on each side; do not use future candles or pretend an unconfirmed swing is confirmed.
- ICC indication requires clear directional displacement plus a visible FVG.
- Correction should overlap the 50%-38.2% Fibonacci retracement zone and a valid 1H FVG.
- Entry confirmation requires a CLOSED engulfing candle that also closes beyond a previously confirmed 1H swing (BOS).
- Liquidity sweep is preferred, not mandatory.
- SL must be beyond a clearly identifiable confirmed 1H swing.
- TP must be exactly 3 times the entry-to-stop distance in the signal direction.
Strict safeguards:
1) If screenshots are blurry, price scale is unreadable, instrument/timeframe uncertain, or required conditions cannot be verified, return NO TRADE.
2) Never invent or guess a price. If entry or stop cannot be read/anchored confidently, set signal to NO TRADE and prices to null.
3) No hindsight: only use information visible at the latest completed candle; don't claim candle close if screenshot does not show it.
4) Confidence_pct is an EVIDENCE COMPLETENESS SCORE, NOT win probability, not a prediction accuracy, and not a promise. It should reflect how many rule checks are visibly supported. If NO TRADE, it can still report evidence score.
5) Return JSON only with keys:
signal (BUY|SELL|NO TRADE), confidence_pct (integer 0-100), entry (number or null), stop_loss (number or null), take_profit (number or null), risk_reward (string), summary (short string), checklist (object with keys bias_4h, displacement_fvg, fib_fvg_overlap, engulfing_bos, liquidity_sweep, structural_stop; each value PASS|FAIL|UNCLEAR).
6) If BUY: stop_loss < entry and take_profit > entry. If SELL: stop_loss > entry and take_profit < entry.
7) Do not output BUY or SELL unless all mandatory conditions pass: 4H bias, displacement+FVG, fib+FVG overlap, engulfing+BOS, identifiable structural stop, and legible prices.
"""
    prompt = instructions.format(market=market.strip())
    try:
        response = client.responses.create(
            model=model,
            input=[{
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt + "\nImage 1: 4H chart. Image 2: 1H chart."},
                    {"type": "input_image", "image_url": url4, "detail": "high"},
                    {"type": "input_image", "image_url": url1, "detail": "high"}
                ]
            }]
        )
        text = response.output_text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        data = json.loads(text)
    except Exception as exc:
        raise HTTPException(502, "The AI could not return a valid analysis. Please retry with clearer screenshots.") from exc

    allowed_signals = {"BUY", "SELL", "NO TRADE"}
    if data.get("signal") not in allowed_signals:
        raise HTTPException(502, "AI response did not contain a valid signal.")
    try:
        score = max(0, min(100, int(data.get("confidence_pct", 0))))
    except Exception:
        score = 0
    result = {
        "signal": data["signal"],
        "confidence_pct": score,
        "entry": None,
        "stop_loss": None,
        "take_profit": None,
        "risk_reward": "1:3",
        "summary": str(data.get("summary", "No additional explanation."))[:1200],
        "checklist_text": "Checklist: " + ", ".join(
            f"{k.replace('_',' ')} = {v}" for k, v in (data.get("checklist") or {}).items()
        )
    }
    if data["signal"] in {"BUY", "SELL"}:
        try:
            entry = float(data["entry"]); stop = float(data["stop_loss"])
            if entry <= 0 or stop <= 0 or entry == stop:
                raise ValueError()
            if data["signal"] == "BUY" and not stop < entry: raise ValueError()
            if data["signal"] == "SELL" and not stop > entry: raise ValueError()
            risk = abs(entry - stop)
            tp = entry + 3*risk if data["signal"] == "BUY" else entry - 3*risk
            result.update(entry=entry, stop_loss=stop, take_profit=round(tp, 10))
        except Exception:
            result.update(signal="NO TRADE", summary="The AI did not provide internally consistent, readable entry and stop prices. No signal is issued.")
    return result
