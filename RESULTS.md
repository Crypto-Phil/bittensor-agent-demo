# Live PoC evidence

Run date: 2026-12-21 UTC. Budget: approximately $10 of Base ETH.

## Wallets

- Dedicated Base sender: `0x59221172aFdEe45cA45B2B719dC9D96Ec994D4Cb`
- Finney coldkey destination: `5HGN6vbBN4y1nYpHLFNocyc3Pygro8ERCWyZzpyoVWbUQFYK`
- Finney hotkey / engy API signer: `5FeyULjRHraZH5RfiM5miAZh9waUd7mijzPj64qEfmLXgwF4`
- Starting Base ETH: `0.006776307319089535`

## Base swap

- Input: `0.0057 ETH`; read-only quote and 1% minimum output were checked immediately before execution.
- Wrap: `0xafd3eba5d4a3268edf4e89e54e94bdf5c47ced3ff791202f7e0c19f3ec494bed`
- Exact WETH approval: `0xba2945fd26b8d93feec2d0474080ed842a9a9cfca38f5f8e9792f7cde11b1cfb`
- Uniswap v3 swap: `0xed164c7410828cb1769bdfd70c03d30b74a5aee790872789ab84c6b95cacbe0a`
- Actual Base TAO received: `0.050476670352130283`
- ETH after swap: `0.001074437838909656`

## ForeverMoney Base → Finney bridge

- Canonical Base TAO: `0xf3081494B87e8D5fb7960f066E931D1D0e6E3d67`
- Amount: `0.050476670 TAO` (whole rao; token dust remains on Base)
- Exact network fee quote: `0.000555572609436441 ETH`; bridge transaction value: `0.000566684061625170 ETH`
- Exact TAO approval: `0xea384a1083a281ebe8d0eb900180768ff5c04cfcb915b6f7d18c1c5afe57b1eb`
- Destination checkpoint: Finney block `9773791`
- Source transaction: `0x18bdc68a491048d4e6a7ddd3f1122a4938f7c4484814ccd5c6fc9e4fe4acacc2`
- Canonical CCIP message ID: `0xa8a890950c7e0ce021bd2a2d1edcebb944c952f19b8e6d8cbad2dec54a834462`
- CCIP explorer: https://ccip.chain.link/msg/0xa8a890950c7e0ce021bd2a2d1edcebb944c952f19b8e6d8cbad2dec54a834462
- Source status: confirmed. Destination status: **waiting** at last check.
- Base ETH after bridge: `0.000514455800144378`

## SN53 gamma and engy

- Finney delivery: **success**. Coldkey received `0.050476670 TAO`.
- Mint quote immediately before execution: `7.469135431 gamma` for `0.045 TAO`.
- Mint extrinsic: `9773886-0013`; actual `7.46961743 gamma` minted; `1.642458454` alpha burned; fee `0.000663046 TAO`.
- Coldkey free TAO after mint: `0.004813624`.
- SN53 on-chain service hotkey: `5DXSBCCKH5ENuyHFNaAvtaMfbhEEWpjSJB4rzc4mJfsc1uvJ`.
- Spend extrinsic: `9773891-0014`; `1 gamma` spent at engy. `gamma-spent` read-back returned `1` and hotkey deposit now holds `6.46961743 gamma`.
- Engy credited the hotkey `$1.05` from the 1 gamma spend.

## Signed DeepSeek inference

- Model: `deepseek-v4.1-flash`; endpoint: `https://api.engy.ai/v1/chat/completions`.
- Each request used the dedicated hotkey's `btauth/1` signature and engy's published service hotkey as receiver.
- The final selected response is in `inference_result_verified.json` and `status.json`. It used the separately verified Dec 21 close `$148.50`, day high `$150.71`, and day low `$136.66` from https://stockanalysis.com/stocks/ant/history/.
- Conditional model output: entry `$150.20` after a failed retest; stop `$152.20`; target `$138.00`; risk `$2.00` and reward `$12.20` per share. No trade was placed.
- Final selected request: `181` prompt tokens, `200` completion tokens, `$0.000059` charged.
- Three signed quality-check requests consumed `$0.000192` in total. Engy credit remaining: `$1.049808`.
- The first response was cut off by a 320-token limit. The second had an inconsistent target above its short entry. Both are preserved as `inference_result.json` and `inference_result_complete.json`; the final coherent response is `inference_result_verified.json`.
