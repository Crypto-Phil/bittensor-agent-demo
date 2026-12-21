#!/usr/bin/env python3
"""Record public PoC evidence in status.json with an atomic replace.

This tool records observations. It never reads wallet files or signs transactions.
"""

import argparse
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path


STAGES = ("wallet", "swap", "bridge", "mint", "spend", "inference")
STATUSES = ("pending", "active", "complete", "failed")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=Path(__file__).with_name("status.json"))
    commands = parser.add_subparsers(dest="command", required=True)

    wallets = commands.add_parser("wallets", help="Set dedicated public wallet addresses")
    wallets.add_argument("--base", required=True, help="Base sender 0x address")
    wallets.add_argument("--coldkey", required=True, help="Finney bridge destination SS58")
    wallets.add_argument("--hotkey", required=True, help="Finney gamma and API signer SS58")

    holdings = commands.add_parser("holdings", help="Record verified public balances")
    for name in ("base-eth", "base-tao", "finney-tao", "gamma", "engy-credit-usd",
                 "engy-credited-usd", "engy-used-usd"):
        holdings.add_argument(f"--{name}")

    stage = commands.add_parser("stage", help="Record a verified stage event")
    stage.add_argument("name", choices=STAGES)
    stage.add_argument("--status", choices=STATUSES, required=True)
    for name in ("summary", "amount", "tx-hash", "tx-url", "message-id", "details"):
        stage.add_argument(f"--{name}")

    output = commands.add_parser("output", help="Record the measured model response")
    output.add_argument("--prompt-file", type=Path, required=True)
    output.add_argument("--response-file", type=Path, required=True)
    output.add_argument("--model", required=True)
    output.add_argument("--cost-usd", required=True)
    output.add_argument("--request-id", default="")

    answer = commands.add_parser("answer", help="Record a checked, illustrative answer for the presentation")
    for name in ("entry", "stop", "target"):
        answer.add_argument(f"--{name}", type=float, required=True)
    answer.add_argument("--condition", required=True)

    args = parser.parse_args()
    data = json.loads(args.file.read_text(encoding="utf-8"))
    if args.command == "wallets":
        if not re.fullmatch(r"0x[a-fA-F0-9]{40}", args.base):
            parser.error("--base must be a full 0x address")
        for name in ("coldkey", "hotkey"):
            if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{47,49}", getattr(args, name)):
                parser.error(f"--{name} must look like a full SS58 public address")
        data["wallets"].update(base=args.base, coldkey=args.coldkey, hotkey=args.hotkey)
    elif args.command == "holdings":
        updates = {"baseEth": args.base_eth, "baseTao": args.base_tao,
                   "finneyTao": args.finney_tao, "gamma": args.gamma,
                   "engyCreditUsd": args.engy_credit_usd,
                   "engyCreditedUsd": args.engy_credited_usd,
                   "engyUsedUsd": args.engy_used_usd}
        for key, value in updates.items():
            if value is not None:
                data.setdefault("holdings", {})[key] = value
        data.setdefault("holdings", {})["checkedAt"] = now()
    elif args.command == "stage":
        entry = data["stages"][args.name]
        entry["status"] = args.status
        for key, value in (("summary", args.summary), ("amount", args.amount),
                           ("txHash", args.tx_hash), ("txUrl", args.tx_url),
                           ("messageId", args.message_id), ("details", args.details)):
            if value is not None:
                entry[key] = value
        entry["at"] = now()
    elif args.command == "output":
        data["output"].update(prompt=args.prompt_file.read_text(encoding="utf-8").strip(),
                              text=args.response_file.read_text(encoding="utf-8").strip(),
                              model=args.model, costUsd=args.cost_usd, requestId=args.request_id)
    else:
        if not (args.stop > args.entry > args.target > 0):
            parser.error("A short setup must have stop > entry > target > 0")
        data["output"]["answer"] = {
            "entry": f"{args.entry:.2f}", "stop": f"{args.stop:.2f}",
            "target": f"{args.target:.2f}", "condition": args.condition.strip(),
        }
    data["demo"] = False
    data["updatedAt"] = now()
    save_atomic(args.file, data)
    print(f"Updated {args.file} ({args.command})")


if __name__ == "__main__":
    main()
