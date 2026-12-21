#!/usr/bin/env python3
"""Mint and spend SN53 gamma with only the dedicated local PoC keys."""

import argparse
import asyncio
import json
import os
from pathlib import Path

from bittensor import Client, MintGamma, SpendGamma
from bittensor.wallet import CRYPTO_SR25519, Keypair


ROOT = Path(__file__).parent
PUBLIC = json.loads((ROOT / "public_wallets.json").read_text())
SECRET_ROOT = Path.home() / ".config/portfolio/secrets"
SERVICE = "5DXSBCCKH5ENuyHFNaAvtaMfbhEEWpjSJB4rzc4mJfsc1uvJ"
MINT_TAO = "0.045"
SPEND_GAMMA = "1"


def keypair(role):
    name = PUBLIC["secretNames"][role]
    path = SECRET_ROOT / name
    if path.stat().st_mode & 0o077:
        raise SystemExit("PoC secret permissions are too broad")
    key = Keypair.create_from_mnemonic(json.loads(path.read_text())["value"], CRYPTO_SR25519)
    expected = PUBLIC["coldkey" if role == "coldkey" else "hotkey"]
    if key.ss58_address != expected:
        raise SystemExit("PoC key does not match public address")
    return key


def write(path, payload):
    os.umask(0o077)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    temporary.chmod(0o600)
    os.replace(temporary, path)


async def run(stage):
    record = ROOT / f"gamma_{stage}_result.json"
    if record.exists():
        raise SystemExit(f"{stage} record exists; inspect it before any retry")
    if stage == "mint":
        key = keypair("coldkey")
        intent = MintGamma(netuid=53, hotkey_ss58=PUBLIC["hotkey"],
                           amount_tao=MINT_TAO, rate_tolerance=0.05)
    else:
        key = keypair("hotkey")
        intent = SpendGamma(netuid=53, service_hotkey_ss58=SERVICE,
                            amount_gamma=SPEND_GAMMA)
    async with Client("finney") as client:
        if stage == "mint":
            balance = await client.balances.get(PUBLIC["coldkey"])
            if balance.tao < 0.046:
                raise SystemExit("Insufficient native TAO for 0.045 mint plus fees")
        plan = await client.plan(intent, key, shielded=False)
        preview = plan.to_dict()
        print(json.dumps(preview, indent=2, default=str), flush=True)
        if not plan.ok:
            raise SystemExit(f"{stage} preflight rejected the transaction")
        result = await client.execute(intent, key, shielded=False)
        payload = result.to_dict()
        write(record, payload)
        print(json.dumps(payload, indent=2, default=str), flush=True)
        result.raise_for_failure()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["mint", "spend"])
    asyncio.run(run(parser.parse_args().stage))


if __name__ == "__main__":
    main()
