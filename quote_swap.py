#!/usr/bin/env python3
"""Read a live Uniswap v3 WETH -> canonical TAO quote on Base; never signs.

Usage: .venv/bin/python quote_swap.py --amount-eth 0.003
"""

import argparse
import json
from decimal import Decimal

import httpx
from eth_abi import decode, encode
from eth_utils import keccak


BASE_CHAIN_ID = 8453
WETH = "0x4200000000000000000000000000000000000006"
TAO = "0xf3081494B87e8D5fb7960f066E931D1D0e6E3d67"
FACTORY = "0x33128a8fC17869897dcE68Ed026d694621f6FDfD"
QUOTER_V2 = "0x3d4e44Eb1374240CE5F1B871ab261CD16335B76a"
FEE = 3000


def rpc(client, url, method, params):
    response = client.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise RuntimeError(f"Base RPC {method}: {payload['error']}")
    return payload["result"]


def call(client, url, contract, signature, types, values):
    selector = keccak(text=signature)[:4]
    calldata = "0x" + (selector + encode(types, values)).hex()
    return bytes.fromhex(rpc(client, url, "eth_call", [{"to": contract, "data": calldata}, "latest"])[2:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--amount-eth", type=Decimal, required=True, help="Hypothetical ETH input for the quote")
    parser.add_argument("--rpc", default="https://base-rpc.publicnode.com", help="Public Base JSON-RPC URL")
    args = parser.parse_args()
    amount_wei = int(args.amount_eth * Decimal(10**18))
    if amount_wei <= 0 or Decimal(amount_wei) != args.amount_eth * Decimal(10**18):
        parser.error("--amount-eth must be positive with at most 18 decimals")

    with httpx.Client(timeout=15) as client:
        chain_id = int(rpc(client, args.rpc, "eth_chainId", []), 16)
        if chain_id != BASE_CHAIN_ID:
            raise RuntimeError(f"Expected Base chain {BASE_CHAIN_ID}, got {chain_id}")
        block = int(rpc(client, args.rpc, "eth_blockNumber", []), 16)
        pool_raw = call(client, args.rpc, FACTORY, "getPool(address,address,uint24)",
                        ["address", "address", "uint24"], [WETH, TAO, FEE])
        pool = decode(["address"], pool_raw)[0]
        if int(pool, 16) == 0:
            raise RuntimeError("The canonical WETH/TAO 0.3% pool is absent")
        quote_raw = call(client, args.rpc, QUOTER_V2,
                         "quoteExactInputSingle((address,address,uint256,uint24,uint160))",
                         ["(address,address,uint256,uint24,uint160)"],
                         [(WETH, TAO, amount_wei, FEE, 0)])
        amount_out, _, ticks_crossed, gas_estimate = decode(
            ["uint256", "uint160", "uint32", "uint256"], quote_raw)

    print(json.dumps({
        "chainId": chain_id, "block": block, "pool": pool, "feeBps": 30,
        "tokenIn": WETH, "tokenOut": TAO,
        "amountInEth": str(args.amount_eth), "amountInWei": str(amount_wei),
        "amountOutTao": str(Decimal(amount_out) / Decimal(10**18)),
        "amountOutWei": str(amount_out), "ticksCrossed": ticks_crossed,
        "quoterGasEstimate": str(gas_estimate),
        "note": "Read-only pool quote; excludes ETH wrapping, transaction gas, bridge fee, and slippage protection.",
    }, indent=2))


if __name__ == "__main__":
    main()
