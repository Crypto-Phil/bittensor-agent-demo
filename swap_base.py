#!/usr/bin/env python3
"""One-shot, budget-capped Base ETH -> canonical TAO swap for this PoC.

Signs only WETH deposit, exact WETH approval, and Uniswap v3 exact-input swap.
The dedicated PoC key is loaded inside the process and never printed.
"""

import json
import os
import time
from decimal import Decimal
from pathlib import Path

import httpx
from eth_abi import decode, encode
from eth_account import Account
from eth_utils import keccak

from quote_swap import BASE_CHAIN_ID, FACTORY, FEE, QUOTER_V2, TAO, WETH, call, rpc


ROOT = Path(__file__).parent
PUBLIC = json.loads((ROOT / "public_wallets.json").read_text())
ADDRESS = PUBLIC["base"]
ROUTER = "0x2626664c2603336E57B271c5C0b26F421741e481"
RPC = "https://base-rpc.publicnode.com"
SWAP_WEI = 5_700_000_000_000_000
MIN_BRIDGE_RESERVE_WEI = 800_000_000_000_000
JOURNAL = ROOT / "swap_receipts.json"
SECRET = Path.home() / ".config/portfolio/secrets/bittensor-agent-demo-base-private-key"


def tx_data(signature, types=(), values=()):
    return "0x" + (keccak(text=signature)[:4] + encode(types, values)).hex()


def integer_rpc(client, method, params):
    return int(rpc(client, RPC, method, params), 16)


def token_uint(client, token, signature, types=(), values=()):
    raw = rpc(client, RPC, "eth_call", [{"to": token, "data": tx_data(signature, types, values)}, "latest"])
    return decode(["uint256"], bytes.fromhex(raw[2:]))[0]


def receipt(client, hash_):
    for _ in range(90):
        result = rpc(client, RPC, "eth_getTransactionReceipt", [hash_])
        if result is not None:
            if int(result["status"], 16) != 1:
                raise RuntimeError(f"Transaction reverted: {hash_}")
            return result
        time.sleep(2)
    raise RuntimeError(f"Receipt pending for {hash_}; inspect it before any retry")


def save(records):
    temporary = JOURNAL.with_suffix(".tmp")
    temporary.write_text(json.dumps(records, indent=2) + "\n")
    temporary.chmod(0o600)
    os.replace(temporary, JOURNAL)


def send(client, account, records, step, label, to, data, value=0):
    chain_id = integer_rpc(client, "eth_chainId", [])
    if chain_id != BASE_CHAIN_ID:
        raise RuntimeError(f"Wrong chain {chain_id}")
    nonce = integer_rpc(client, "eth_getTransactionCount", [ADDRESS, "pending"])
    gas_price = integer_rpc(client, "eth_gasPrice", []) * 3 // 2
    draft = {"from": ADDRESS, "to": to, "data": data, "value": hex(value)}
    estimated = integer_rpc(client, "eth_estimateGas", [draft])
    gas_limit = max(estimated * 13 // 10, estimated + 10000)
    balance = integer_rpc(client, "eth_getBalance", [ADDRESS, "latest"])
    if balance < value + gas_limit * gas_price:
        raise RuntimeError(f"Insufficient ETH for {label}")
    transaction = {"chainId": BASE_CHAIN_ID, "nonce": nonce, "to": to,
                   "data": data, "value": value, "gas": gas_limit,
                   "gasPrice": gas_price}
    signed = Account.sign_transaction(transaction, account.key)
    hash_ = rpc(client, RPC, "eth_sendRawTransaction", ["0x" + signed.raw_transaction.hex()])
    print(f"{label}: {hash_}", flush=True)
    records["transactions"][step] = {"hash": hash_, "status": "broadcast"}
    save(records)
    result = receipt(client, hash_)
    records["transactions"][step] = {"hash": hash_, "status": "confirmed",
        "block": int(result["blockNumber"], 16), "gasUsed": int(result["gasUsed"], 16),
        "gasPriceWei": gas_price}
    save(records)


def main():
    if JOURNAL.exists():
        raise SystemExit("Swap journal already exists; inspect it before any new swap")
    if SECRET.stat().st_mode & 0o077:
        raise SystemExit("PoC secret file permissions are too broad")
    account = Account.from_key(json.loads(SECRET.read_text())["value"])
    if account.address.lower() != ADDRESS.lower():
        raise SystemExit("PoC key does not match the public Base address")
    os.umask(0o077)
    with httpx.Client(timeout=20) as client:
        if integer_rpc(client, "eth_chainId", []) != BASE_CHAIN_ID:
            raise SystemExit("RPC is not Base mainnet")
        eth_before = integer_rpc(client, "eth_getBalance", [ADDRESS, "latest"])
        weth_before = token_uint(client, WETH, "balanceOf(address)", ["address"], [ADDRESS])
        tao_before = token_uint(client, TAO, "balanceOf(address)", ["address"], [ADDRESS])
        if tao_before != 0 or weth_before != 0:
            raise SystemExit("Unexpected existing WETH or TAO balance; inspect before swapping")
        if eth_before < SWAP_WEI + MIN_BRIDGE_RESERVE_WEI:
            raise SystemExit("Base ETH does not cover swap and bridge reserve")
        pool_raw = call(client, RPC, FACTORY, "getPool(address,address,uint24)",
                        ["address", "address", "uint24"], [WETH, TAO, FEE])
        pool = decode(["address"], pool_raw)[0]
        if pool.lower() != "0x82dd34c6631c286cdd1db16f2c232f60e402dd5a":
            raise SystemExit("Canonical WETH/TAO pool changed")
        quote_raw = call(client, RPC, QUOTER_V2,
                         "quoteExactInputSingle((address,address,uint256,uint24,uint160))",
                         ["(address,address,uint256,uint24,uint160)"],
                         [(WETH, TAO, SWAP_WEI, FEE, 0)])
        quoted = decode(["uint256", "uint160", "uint32", "uint256"], quote_raw)[0]
        minimum = quoted * 99 // 100
        if minimum < 10**16:
            raise SystemExit("Swap output falls below bridge minimum")
        print(f"Swapping 0.0057 ETH; quote {Decimal(quoted)/10**18} TAO; minimum {Decimal(minimum)/10**18} TAO", flush=True)
        records = {"inputWei": SWAP_WEI, "quotedOutWei": quoted, "minimumOutWei": minimum,
                   "ethBeforeWei": eth_before, "transactions": {}}
        send(client, account, records, "wrap", "Wrap ETH", WETH, tx_data("deposit()"), SWAP_WEI)
        send(client, account, records, "approve", "Approve exact WETH", WETH,
             tx_data("approve(address,uint256)", ["address", "uint256"], [ROUTER, SWAP_WEI]))
        swap_data = tx_data("exactInputSingle((address,address,uint24,address,uint256,uint256,uint160))",
            ["(address,address,uint24,address,uint256,uint256,uint160)"],
            [(WETH, TAO, FEE, ADDRESS, SWAP_WEI, minimum, 0)])
        send(client, account, records, "swap", "Swap WETH for TAO", ROUTER, swap_data)
        records["taoAfterWei"] = token_uint(client, TAO, "balanceOf(address)", ["address"], [ADDRESS])
        records["ethAfterWei"] = integer_rpc(client, "eth_getBalance", [ADDRESS, "latest"])
        records["wethAfterWei"] = token_uint(client, WETH, "balanceOf(address)", ["address"], [ADDRESS])
        if records["taoAfterWei"] < minimum:
            raise RuntimeError("Swap receipt succeeded but TAO balance below minimum")
        save(records)
        print(f"Received {Decimal(records['taoAfterWei'])/10**18} TAO; ETH remaining {Decimal(records['ethAfterWei'])/10**18}")


if __name__ == "__main__":
    main()
