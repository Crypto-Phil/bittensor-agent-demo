#!/usr/bin/env python3
"""Sign the two reviewed ForeverMoney Base bridge steps with the PoC key only."""

import argparse
import json
import os
import time
from pathlib import Path

import httpx
from eth_abi import decode
from eth_account import Account

from quote_swap import BASE_CHAIN_ID, TAO, rpc


ROOT = Path(__file__).parent
PUBLIC = json.loads((ROOT / "public_wallets.json").read_text())
PLAN = json.loads((ROOT / "bridge_plan.json").read_text())
JOURNAL = ROOT / "bridge_receipts.json"
CHECKPOINT = ROOT / "bridge_checkpoint.json"
SECRET = Path.home() / ".config/portfolio/secrets/bittensor-agent-demo-base-private-key"
RPC = "https://base-rpc.publicnode.com"
GATEWAY = "0x1da2415229b614C787e145D1d7346eb496319C52"
AMOUNT = 50_476_670_000_000_000


def integer_rpc(client, method, params):
    return int(rpc(client, RPC, method, params), 16)


def token_uint(client, signature, args):
    from eth_abi import encode
    from eth_utils import keccak
    data = "0x" + (keccak(text=signature)[:4] + encode(["address"] * len(args), args)).hex()
    result = rpc(client, RPC, "eth_call", [{"to": TAO, "data": data}, "latest"])
    return decode(["uint256"], bytes.fromhex(result[2:]))[0]


def save(records):
    os.umask(0o077)
    temporary = JOURNAL.with_suffix(".tmp")
    temporary.write_text(json.dumps(records, indent=2) + "\n")
    temporary.chmod(0o600)
    os.replace(temporary, JOURNAL)


def validate():
    if PLAN["plan"]["action"] != "bridge.base-to-subtensor" or PLAN["plan"]["deploymentVersion"] != "1.10.0":
        raise SystemExit("Unexpected bridge plan")
    if int(PLAN["exactNetworkFeeWei"]) > 800_000_000_000_000:
        raise SystemExit("Bridge network fee exceeds PoC cap")
    if int(PLAN["transactionValueWei"]) > 800_000_000_000_000:
        raise SystemExit("Bridge transaction value exceeds PoC cap")
    approval, bridge = [step["transaction"] for step in PLAN["plan"]["steps"]]
    if any(tx["chainId"] != BASE_CHAIN_ID or tx["from"].lower() != PUBLIC["base"].lower() for tx in (approval, bridge)):
        raise SystemExit("Bridge plan sender or chain mismatch")
    if approval["to"].lower() != TAO.lower() or bridge["to"].lower() != GATEWAY.lower():
        raise SystemExit("Bridge plan contract mismatch")
    if approval["data"][:10] != "0x095ea7b3" or bridge["data"][:10] != "0xb005e4cf":
        raise SystemExit("Bridge plan call selector mismatch")
    spender, amount = decode(["address", "uint256"], bytes.fromhex(approval["data"][10:]))
    if spender.lower() != GATEWAY.lower() or amount != AMOUNT:
        raise SystemExit("Bridge approval amount or spender mismatch")
    if int(bridge["value"]) != int(PLAN["transactionValueWei"]):
        raise SystemExit("Bridge transaction value mismatch")
    if hex(AMOUNT)[2:].zfill(64) not in bridge["data"].lower():
        raise SystemExit("Bridge amount missing from calldata")
    return approval, bridge


def send(client, account, records, step, transaction):
    if integer_rpc(client, "eth_chainId", []) != BASE_CHAIN_ID:
        raise SystemExit("Wrong RPC chain")
    nonce = integer_rpc(client, "eth_getTransactionCount", [PUBLIC["base"], "pending"])
    gas_price = integer_rpc(client, "eth_gasPrice", []) * 3 // 2
    value = int(transaction["value"])
    draft = {"from": PUBLIC["base"], "to": transaction["to"], "data": transaction["data"], "value": hex(value)}
    estimate = integer_rpc(client, "eth_estimateGas", [draft])
    gas_limit = max(estimate * 13 // 10, estimate + 10000)
    balance = integer_rpc(client, "eth_getBalance", [PUBLIC["base"], "latest"])
    if balance < value + gas_limit * gas_price + 100_000_000_000_000:
        raise SystemExit("ETH reserve insufficient for bridge and gas")
    tx = {"chainId": BASE_CHAIN_ID, "nonce": nonce, "to": transaction["to"],
          "data": transaction["data"], "value": value, "gas": gas_limit, "gasPrice": gas_price}
    signed = Account.sign_transaction(tx, account.key)
    hash_ = rpc(client, RPC, "eth_sendRawTransaction", ["0x" + signed.raw_transaction.hex()])
    print(f"{step}: {hash_}", flush=True)
    records[step] = {"hash": hash_, "status": "broadcast"}
    save(records)
    for _ in range(90):
        result = rpc(client, RPC, "eth_getTransactionReceipt", [hash_])
        if result is not None:
            if int(result["status"], 16) != 1:
                raise RuntimeError(f"Bridge {step} reverted: {hash_}")
            records[step].update(status="confirmed", block=int(result["blockNumber"], 16),
                                 gasUsed=int(result["gasUsed"], 16), gasPriceWei=gas_price)
            save(records)
            return
        time.sleep(2)
    raise RuntimeError(f"Receipt pending for {hash_}; inspect before retrying")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["approve", "send"])
    args = parser.parse_args()
    approval, bridge = validate()
    if SECRET.stat().st_mode & 0o077:
        raise SystemExit("PoC key file permissions are too broad")
    account = Account.from_key(json.loads(SECRET.read_text())["value"])
    if account.address.lower() != PUBLIC["base"].lower():
        raise SystemExit("PoC key mismatch")
    records = json.loads(JOURNAL.read_text()) if JOURNAL.exists() else {"planHash": PLAN["plan"]["hash"]}
    if records.get("planHash") != PLAN["plan"]["hash"]:
        raise SystemExit("Bridge journal plan mismatch")
    if args.stage in records:
        raise SystemExit(f"Bridge {args.stage} already broadcast; inspect the receipt")
    with httpx.Client(timeout=20) as client:
        if args.stage == "approve":
            if token_uint(client, "balanceOf(address)", [PUBLIC["base"]]) < AMOUNT:
                raise SystemExit("Insufficient Base TAO")
            send(client, account, records, "approve", approval)
        else:
            if records.get("approve", {}).get("status") != "confirmed":
                raise SystemExit("Bridge approval has not confirmed")
            if not CHECKPOINT.exists():
                raise SystemExit("Capture destination checkpoint immediately before bridge broadcast")
            checkpoint = json.loads(CHECKPOINT.read_text())
            if checkpoint.get("direction") != "base-to-subtensor" or not isinstance(checkpoint.get("fromBlock"), int):
                raise SystemExit("Invalid destination checkpoint")
            if token_uint(client, "allowance(address,address)", [PUBLIC["base"], GATEWAY]) < AMOUNT:
                raise SystemExit("Bridge allowance too small")
            send(client, account, records, "send", bridge)


if __name__ == "__main__":
    main()
