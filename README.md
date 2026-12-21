# Base ETH → Bittensor gamma → DeepSeek

A completed mainnet proof of concept: approximately $10 of ETH on Base funded a real DeepSeek response on Bittensor subnet 53 (engy). The path was Base ETH → canonical Base TAO → ForeverMoney CCIP bridge → native Finney TAO → SN53 gamma mint and spend → hotkey-signed engy inference. No stock trade was placed.

**Presentation:** clone this repo, then serve it locally:

```sh
python3 -m http.server 8766 --bind 127.0.0.1
```

Open http://127.0.0.1:8766/. The eight-slide presentation is click-through and reads the recorded `status.json` evidence. Use Next, Arrow keys or Space, and the fullscreen button. [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md) has one speaking line per slide. [dashboard.html](dashboard.html) preserves the earlier horizontal monitor.

## Verified run

- Base funding: `0.006776307319089535 ETH`.
- Uniswap v3 swap: `0.0057 ETH` → `0.050476670352130283` Base TAO.
- ForeverMoney bridge: `0.050476670 TAO` delivered to the Finney coldkey. CCIP message: https://ccip.chain.link/msg/0xa8a890950c7e0ce021bd2a2d1edcebb944c952f19b8e6d8cbad2dec54a834462
- SN53 mint: `0.045 TAO` → `7.46961743 gamma`, with subnet alpha bought and burned.
- SN53 spend: `1 gamma` → `$1.05` engy prepaid API credit.
- Signed inference: `deepseek-v4.1-flash` via `btauth/1`; three quality-check requests used `$0.000192` in total.
- Remaining at the recorded balance check: `6.46961743 gamma` in the SN53 hotkey deposit, `$1.049808` engy credit, `0.004813624` liquid Finney TAO, and `0.000514455800144378` Base ETH.

[RESULTS.md](RESULTS.md) lists the transaction hashes, amounts, and outcome. The public PoC wallet addresses and transaction IDs are included deliberately so the run can be verified on-chain. The illustrative model response is in `status.json` and `inference_result_verified.json`.

## Code map

| File | Role |
| --- | --- |
| `index.html`, `presentation.css`, `presentation.js` | Presentation driven by recorded evidence |
| `update_status.py` | Atomic public-status writer |
| `quote_swap.py`, `swap_base.py` | Base quote and capped WETH → TAO swap |
| `bridge_base.py`, `bridge_plan.json` | Review and sign the ForeverMoney bridge steps |
| `gamma_exec.py` | SN53 mint and spend through the Bittensor SDK |
| `infer_once.py` | Hotkey-signed engy chat completion |
| `create_poc_keys.py` | Local dedicated key generation through the protected `store-private-secret` helper |

The execution scripts and plan values are scoped to this **completed run**. They are published for review, not as generic wallet automation. Do not rerun the payment commands against these addresses. A fresh run requires new keys, current quotes, and a fresh bridge plan.

## Credential boundary

No private key, mnemonic, credential file, signed request header, or environment file is in this repository. The PoC keys were stored outside the project through `store-private-secret`; only public addresses and evidence are published. No personal wallet was operated by the scripts.

## Sources

- ForeverMoney TAO bridge: https://forevermoney.ai/blog/tao-bridge-on-base
- Uniswap Base deployments: https://developers.uniswap.org/docs/protocols/v3/deployments/v3-base-deployments
- Bittensor gamma: https://www.bittensor.com/docs/guides/gamma
- engy gamma payments: https://engy.ai/docs/account-and-billing/gamma-payments
- ANT price source supplied to the model: https://stockanalysis.com/stocks/ant/history/
