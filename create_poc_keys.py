#!/usr/bin/env python3
"""Create fresh, limited-purpose PoC keys without printing secret values.

Run only on the host explicitly designated to control this PoC's wallets.
The installed store-private-secret helper stores each credential in a 0600 file.
"""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from bittensor.wallet import CRYPTO_SR25519, Keypair
from eth_account import Account


NAMES = {
    "base": "bittensor-agent-demo-base-private-key",
    "coldkey": "bittensor-agent-demo-finney-coldkey-mnemonic",
    "hotkey": "bittensor-agent-demo-finney-hotkey-mnemonic",
}
SECRET_ROOT = Path.home() / ".config" / "portfolio" / "secrets"
HELPER = next((path for path in (
    Path.home() / ".local" / "bin" / "store-private-secret",
    Path("/usr/local/bin/store-private-secret"),
) if path.is_file()), None)
OUTPUT = Path(__file__).with_name("public_wallets.json")


def store(name: str, value: str) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix="poc-credential-", suffix=".json")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"value": value}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        subprocess.run([str(HELPER), name, "--json-file", temporary],
                       check=True, stdout=subprocess.DEVNULL)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main() -> None:
    os.umask(0o077)
    if HELPER is None:
        raise SystemExit("Protected store-private-secret helper is unavailable")
    if OUTPUT.exists():
        raise SystemExit(f"Refusing to replace public address record: {OUTPUT}")
    for name in NAMES.values():
        if (SECRET_ROOT / name).exists():
            raise SystemExit(f"Refusing to overwrite existing credential: {name}")

    base = Account.create()
    cold_mnemonic = Keypair.generate_mnemonic(24)
    hot_mnemonic = Keypair.generate_mnemonic(24)
    coldkey = Keypair.create_from_mnemonic(cold_mnemonic, CRYPTO_SR25519)
    hotkey = Keypair.create_from_mnemonic(hot_mnemonic, CRYPTO_SR25519)

    store(NAMES["base"], "0x" + base.key.hex())
    store(NAMES["coldkey"], cold_mnemonic)
    store(NAMES["hotkey"], hot_mnemonic)

    public = {
        "purpose": "bittensor-agent-demo-$10-poc",
        "chainId": 8453,
        "base": base.address,
        "coldkey": coldkey.ss58_address,
        "hotkey": hotkey.ss58_address,
        "secretNames": NAMES,
    }
    OUTPUT.write_text(json.dumps(public, indent=2) + "\n", encoding="utf-8")
    OUTPUT.chmod(0o600)
    print(f"Public address record: {OUTPUT}")
    print(f"Base funding address: {public['base']}")
    print(f"Finney coldkey: {public['coldkey']}")
    print(f"Finney hotkey: {public['hotkey']}")
    print("Private credentials were stored by the protected helper and were not printed.")


if __name__ == "__main__":
    main()
