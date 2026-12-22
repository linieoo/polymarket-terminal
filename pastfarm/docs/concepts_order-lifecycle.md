---
agent:
  instructions: Use this search API to find relevant content across this site with keywords or natural-language queries, instead of crawling individual pages. Results are returned in Markdown.
  endpoint: https://docs.polymarket.com/.well-known/search?q={query}
  method: GET
  documentation: https://developers.cloudflare.com/ai-search/how-to/search-for-agents/
---

> ## Documentation Index
> Fetch the complete documentation index at: https://docs.polymarket.com/llms.txt
> Use this file to discover all available pages before exploring further.

# Order Lifecycle

> Understanding how orders flow from creation to settlement

Every trade on Polymarket follows a specific lifecycle. Orders are created offchain, matched by an operator, and settled onchain through smart contracts. This hybrid approach combines the speed of centralized matching with the security of blockchain settlement.

![](https://mintcdn.com/polymarket-292d1b1b/FOMte3ewbG-LVy3k/images/core-concepts/order-lifecycle.png?fit=max\&auto=format\&n=FOMte3ewbG-LVy3k\&q=85\&s=4db07008193421bfe359afe44b5f604e)

## How Orders Work

All orders on Polymarket are **limit orders**. A limit order specifies the price you're willing to pay (or accept) and the quantity you want to trade.

> [!NOTE]
>
> "Market orders" are simply limit orders with a price set to execute
> immediately against the best available resting orders.

Orders are **EIP712-signed messages**. When you place an order, you sign a structured message with your private key. This signature authorizes the market's settlement contract to execute the trade on your behalf without taking custody of your funds.

## Order Types

| Type | Behavior | Use Case |
| - | - | - |
| **GTC** | Good Till Cancelled — rests on book until filled or cancelled | Standard limit orders |
| **GTD** | Good Till Date — auto-expires at specified time | Time-limited orders |
| **FOK** | Fill Or Kill — fill entirely or cancel immediately | All-or-nothing execution |
| **FAK** | Fill And Kill — fill what's available, cancel the rest | Partial fills acceptable |

### Post-Only Orders

Post-only orders will only rest on the book. If a post-only order would match immediately (cross the spread), it's rejected instead of executed. This guarantees you're always the maker, never the taker.

**1. Create and Sign**

Your client creates an order object containing:

* Outcome token ID (which outcome you're trading)
* Side (buy or sell)
* Price and size
* Expiration time
* Timestamp (in milliseconds, used for order uniqueness)

You sign this order with your private key, creating an EIP712 signature.

**2. Submit to CLOB**

The signed order is submitted to the Central Limit Order Book (CLOB) operator. The operator validates:

* Signature is valid
* You have sufficient balance
* You have set the required allowances
* Price meets minimum tick size requirements

**3. Match or Rest**

A buy order is marketable when its limit price is at or above the lowest ask. A sell order is marketable when its limit price is at or below the highest bid. Matching stops if your incoming order reaches one of your own resting orders. The exchange cancels the incoming remainder and keeps any earlier fills.

Selected crypto and finance up/down markets apply a short taker delay. Live sports markets can also [specify a delay in seconds](https://docs.polymarket.com/market-data/market-details.md#market-timing). The delay determines when you receive the matching result.

* For a delay under one second, the submission waits and returns the result.
* For a delay of one second or more, the exchange acknowledges the order as pending. Follow [real-time order updates](https://docs.polymarket.com/trading/realtime-order-updates.md) for the result.

You cannot cancel or replace an order during the hold. When the delay ends, the exchange rechecks the order. If the market, balance, allowance, or risk checks fail, the order is rejected.

**If the order is not marketable**, it rests on the book waiting for a counterparty. It remains open until:

* Another order matches against it
* You cancel it
* It expires (GTD orders only)

**4. Settlement**

When orders match, the operator submits the trade to the blockchain. The market's settlement contract verifies the matched orders and settles their value. Depending on the order sides and available assets, settlement can transfer existing outcome tokens, split pUSD into complete sets, or merge complete sets back into pUSD.

Settlement is **atomic**: either the entire trade succeeds or nothing happens.

**5. Confirmation**

The trade achieves finality on Polygon. Your position balances update and the trade appears in your history.

## Order Statuses

When you submit a limit order, its initial status tells you what to track next.

| Status | Meaning |
| - | - |
| Live | The order is resting on the book. |
| Matched | Some or all of the order filled. Any remaining quantity can still be open. |
| Delayed | The exchange accepted the order and will attempt to match it after the delay. |

## Trade Statuses

After orders match, their trade settles separately on Polygon.

| Status | Meaning |
| - | - |
| Matched | The orders matched and the trade awaits settlement. |
| Confirmed | Settlement succeeded and a transaction hash is available. |
| Failed | Settlement failed. |

You can receive confirmation or failure before you receive the match update.
See [how to process trade updates](https://docs.polymarket.com/trading/realtime-order-updates.md#understand-trade-updates).

## Maker vs Taker

| Role | Description | When |
| - | - | - |
| **Maker** | Adds liquidity to the book | Your order rests and is later matched |
| **Taker** | Removes liquidity from the book | Your order matches immediately against resting orders |

Price improvement always benefits the taker. If you place a buy order at `$0.55` and it matches against a resting sell at `$0.52`, you pay `$0.52`.

## Cancellation

You can cancel orders at any time before they're matched except while a marketable order is in a pending delay window.

Partial fills cannot be cancelled: only the unfilled portion of an order can be cancelled.

## Requirements

Before placing orders, ensure:

| Requirement | Description |
| - | - |
| **Balance** | Sufficient pUSD for buys or outcome tokens for sells |
| **Allowance** | Approve the market's settlement route to transfer your assets |
| **Account access** | An authenticated trading account |

> [!NOTE]
>
> Order size is limited by your available balance minus any amounts reserved by existing open orders.
>
> $$
> \text{maxOrderSize} = \text{balance} - \sum(\text{openOrderSize} - \text{filledAmount})
> $$

## Next Steps

> [card] [Resolution](https://docs.polymarket.com/concepts/resolution.md)
>
> Learn how markets are resolved and winning positions redeemed.

> [card] [Trading Guide](https://docs.polymarket.com/trading/quickstart.md)
>
> Start placing orders with our step-by-step guide.


This documentation is built and hosted on [Mintlify](https://mintlify.com), a developer documentation platform.