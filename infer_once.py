#!/usr/bin/env python3
"""Send one hotkey-signed DeepSeek request against gamma-funded engy credit."""

import argparse
import json
import os
import re
from decimal import Decimal
from pathlib import Path

import httpx
from bittensor.http_auth import sign
from bittensor.wallet import CRYPTO_SR25519, Keypair


ROOT = Path(__file__).parent
PUBLIC = json.loads((ROOT / "public_wallets.json").read_text())
SECRET = Path.home() / ".config/portfolio/secrets" / PUBLIC["secretNames"]["hotkey"]
SERVICE = "5DXSBCCKH5ENuyHFNaAvtaMfbhEEWpjSJB4rzc4mJfsc1uvJ"
API = "https://api.engy.ai"
MODEL = "deepseek-v4.1-flash"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quote-price", help="Separately verified ANT share price in USD")
    parser.add_argument("--quote-asof", help="Timestamp and source for that quote")
    parser.add_argument("--day-high", help="Verified same-day high in USD")
    parser.add_argument("--day-low", help="Verified same-day low in USD")
    parser.add_argument("--run-id", default="first", help="Short label for the evidence file")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", args.run_id):
        parser.error("--run-id must be a short lowercase label")
    result_path = ROOT / f"inference_result_{args.run_id}.json"
    if result_path.exists():
        raise SystemExit("Inference result exists; inspect before sending another request")
    if bool(args.quote_price) != bool(args.quote_asof):
        parser.error("Supply both quote price and quote source/time, or neither")
    if SECRET.stat().st_mode & 0o077:
        raise SystemExit("PoC hotkey secret permissions are too broad")
    hotkey = Keypair.create_from_mnemonic(json.loads(SECRET.read_text())["value"], CRYPTO_SR25519)
    if hotkey.ss58_address != PUBLIC["hotkey"]:
        raise SystemExit("PoC hotkey mismatch")
    with httpx.Client(timeout=60) as client:
        balance = client.get(API + "/gamma/balance", params={"hotkey": PUBLIC["hotkey"]})
        balance.raise_for_status()
        before = balance.json()
        if Decimal(str(before.get("remaining_usd", "0"))) <= 0:
            raise SystemExit("engy has not credited the PoC hotkey yet")
        models = client.get(API + "/v1/models")
        models.raise_for_status()
        catalog = models.json()
        listed = {item.get("id") for item in catalog.get("data", []) if isinstance(item, dict)}
        if MODEL not in listed:
            raise SystemExit("DeepSeek model is not in the live engy catalog")
        if args.quote_price and args.day_high and args.day_low:
            prompt = (f"At which price should I short Anthropic (NASDAQ: ANT)? "
                      f"Verified Dec 21, 2026 data: close ${args.quote_price}, high ${args.day_high}, "
                      f"low ${args.day_low}; source and timestamp: {args.quote_asof}. "
                      "Give ONE illustrative conditional short setup with a numerical trigger, "
                      "invalidation/stop, and exit level derived from these prices. For a short, "
                      "the stop MUST be above the entry and the profit target MUST be below the entry. "
                      "Check the arithmetic before answering and show risk and reward per share. "
                      "Do not assert that Anthropic is private; the cited NASDAQ ANT listing is the "
                      "identity assumed for this exercise. Explain missing data. Keep the whole "
                      "answer under 180 words. Do not claim a trade was placed.")
        elif args.quote_price:
            prompt = (f"At which price should I short Anthropic (NASDAQ: ANT)? "
                      f"A separately verified quote is ${args.quote_price} as of {args.quote_asof}. "
                      "Give a conditional entry, invalidation level, and exit scenario. "
                      "Explain assumptions and missing data. Do not claim a trade was placed.")
        else:
            prompt = ("At which price should I short Anthropic (NASDAQ: ANT)? "
                      "You have no live share quote. Give a conditional framework and state "
                      "what current price data is needed for an absolute level. Do not invent a quote or claim a trade was placed.")
        body = json.dumps({"model": MODEL, "max_tokens": 650,
                           "messages": [{"role": "user", "content": prompt}]},
                          separators=(",", ":")).encode()
        headers = sign(hotkey, method="POST", path="/v1/chat/completions",
                       body=body, receiver_ss58=SERVICE)
        response = client.post(API + "/v1/chat/completions", content=body,
                               headers={**headers, "Content-Type": "application/json"})
        response.raise_for_status()
        payload = response.json()
        after_response = client.get(API + "/gamma/balance", params={"hotkey": PUBLIC["hotkey"]})
        after_response.raise_for_status()
        record = {"model": payload.get("model", MODEL), "prompt": prompt,
                  "response": payload["choices"][0]["message"]["content"],
                  "usage": payload.get("usage"), "balanceBefore": before,
                  "balanceAfter": after_response.json(),
                  "chargedMicro": response.headers.get("x-engy-charged-micro"),
                  "requestId": response.headers.get("x-request-id", "")}
        os.umask(0o077)
        temporary = result_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        temporary.chmod(0o600)
        os.replace(temporary, result_path)
        print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
