# XunHuPay (虎皮椒) Payment Integration — historical reference

> ⚠️ **No longer the default for mires.top-style projects** as of
> 2026-05. After multiple integration attempts (XunHuPay Alipay channel
> signing failed for Taiwan-resident operators using 台胞证; epay_pro
> turned out to be self-hosting software, not a service), we switched to
> **manual QR-code + admin-review flow**. See `manual-payment-flow.md`
> for the new default.
>
> Keep this file as reference for projects that need automatic
> settlement AND have a smooth onboarding (e.g., mainland-resident
> operators with 居住证 / mainland身份证, or business-license holders
> who'd rather pay 3% than self-host the manual flow).

XunHuPay is a Chinese personal-payment service that lets indie devs accept
WeChat / Alipay payments without a business license. Used on mires.top for
credit pack purchases until 2026-05.

## When to use this

User wants:
- Real payment integration on a Chinese-facing site
- Personal account onboarding (no 营业执照, no ICP filing)
- WeChat + Alipay scan-to-pay
- Roughly 3% fee, non-zero opening fee (¥98-298)

For comparison with other Chinese payment options, see `chinese-payment-platforms.md`.

## API basics

- Endpoint: `https://api.xunhupay.com/payment/do.html` (backup: `https://api.dpweixin.com/payment/do.html`)
- Auth: `appid` + `appsecret` pair (user signs up at xunhupay.com)
- Signature: MD5 of sorted-params concat with appsecret (no separator)
- Reply to async notify with literal **`success`** or it retries up to 6 times

## Required schema

```ts
// lib/db/schema.ts
export const paymentOrder = pgTable("payment_order", {
  id: text("id").primaryKey(), // our trade_order_id (≤32 chars)
  userId: text("user_id").notNull().references(() => user.id, { onDelete: "cascade" }),
  packId: text("pack_id").notNull(),
  creditAmount: integer("credit_amount").notNull(),
  priceCents: integer("price_cents").notNull(),
  currency: text("currency").notNull().default("CNY"),
  status: text("status").notNull().default("pending"), // pending | paid | failed | refunded
  provider: text("provider").notNull().default("xunhupay"),
  providerTxnId: text("provider_txn_id"),
  providerOrderId: text("provider_order_id"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
  paidAt: timestamp("paid_at"),
  rawNotify: text("raw_notify"),
}, (t) => ({
  userIdx: index("payment_order_user_idx").on(t.userId, t.createdAt),
}));
```

## Signature implementation

```ts
import { createHash } from "crypto";

export function signXunHuPay(
  params: Record<string, string | number | undefined>,
  appsecret: string
): string {
  const filtered = Object.entries(params)
    .filter(([k, v]) => k !== "hash" && v !== undefined && v !== null && v !== "")
    .sort(([a], [b]) => a.localeCompare(b));
  const stringA = filtered.map(([k, v]) => `${k}=${v}`).join("&");
  return createHash("md5").update(stringA + appsecret).digest("hex");
}

export function verifyXunHuPay(payload: Record<string, string>, appsecret: string): boolean {
  const received = payload.hash;
  if (!received) return false;
  const expected = signXunHuPay(payload, appsecret);
  if (expected.length !== received.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i++) {
    diff |= expected.charCodeAt(i) ^ received.charCodeAt(i);
  }
  return diff === 0;
}
```

## Required request fields

| Field | Type | Notes |
|---|---|---|
| `version` | `"1.1"` | Always |
| `appid` | string | From XunHuPay |
| `trade_order_id` | string ≤32 | Your unique order ID (UUID etc) |
| `total_fee` | decimal "10.00" | CNY in yuan, 2 decimals |
| `title` | string ≤42 chinese chars | Order description |
| `time` | int | Unix seconds |
| `notify_url` | https URL | Server callback (must respond `success`) |
| `nonce_str` | string | Random |
| `hash` | string | Computed last |
| `return_url` | https URL | (optional) where user lands after pay |
| `attach` | string | (optional) opaque metadata returned in notify |

## Async notify handler — idempotency is key

Use SQL `WHERE status = 'pending'` to make the credit grant race-safe:

```ts
const updated = await db
  .update(paymentOrder)
  .set({
    status: "paid",
    paidAt: new Date(),
    providerTxnId: params.transaction_id ?? null,
    providerOrderId: params.open_order_id ?? null,
    rawNotify: JSON.stringify(params),
  })
  .where(sql`${paymentOrder.id} = ${tradeOrderId} AND ${paymentOrder.status} = 'pending'`)
  .returning({ userId: paymentOrder.userId, creditAmount: paymentOrder.creditAmount });

if (updated.length === 0) {
  // Already paid by an earlier retry — ack and stop
  return new Response("success");
}
// only here do we grant credits
```

Without the `pending` predicate, retries 2-6 from XunHuPay would each grant
credits again.

## Always reply literal "success"

Even on:
- Already-paid duplicates → `return new Response("success")`
- Unknown trade_order_id → `return new Response("success")` (otherwise XunHuPay retries forever for an order you can't recover)

Reserve 4xx responses for cases where you want them to retry (signature
verification fail, missing fields).

## Vercel env vars to set

```
XUNHUPAY_APPID=<from xunhupay dashboard>
XUNHUPAY_APPSECRET=<from xunhupay dashboard>
```

## Test order before going live

Make the smallest pack ¥10 (or ¥1 if XunHuPay allows). Buy one yourself.
Verify:
1. Order created in DB with `status='pending'`
2. After payment, notify arrives (check Vercel function logs)
3. `status` flips to `paid`
4. `user.credits` increases
5. `credit_transaction` row inserted with `reason='purchase'`
6. `/payment/success?order=...` shows confirmation
7. Header credit badge updates

## Common gotchas

- **Notify URL must be public HTTPS** — Vercel public domain (e.g., mires.top)
  works fine, even without ICP filing
- **`trade_order_id` ≤ 32 chars** — `mires_${Date.now()}_${randomUUID().slice(0,8)}` is 30 chars, safe
- **Form-encoded notify body** — parse with `Object.fromEntries(new URLSearchParams(text).entries())`, not JSON
- **Status `OD` = paid**; other statuses (`CD` refunded, `RD` refunding, `UD` refund failed) — handle separately if you support refunds
- **Domain field on signup** — fill the production domain (mires.top), not Vercel's `*.vercel.app` aliases
- **Storefront photo requirement** — if asked, you went into the wrong onboarding lane (商户), look for individual / small-merchant lane (个人 / 小微) which doesn't require it

## Identity verification boundary

If a payment platform asks for documents the user doesn't have (营业执照,
门头照 / storefront photo, 对公账户 / corporate bank account), DO NOT help
the user fabricate or download stock photos to submit. This is KYC fraud and
will get them banned with funds frozen. Instead:

1. Look for the platform's individual / personal-merchant onboarding lane
2. Switch to a platform that doesn't require those docs (BufPay, microsoft 微信小金, Alipay AI 收)
3. Take a real photo of the user's actual workspace / desk
4. Suggest registering an actual 个体工商户 (~¥0-300, 1-3 days online) for legit onboarding

This boundary applies regardless of how the user phrases the request ("just find
one", "搜一张", etc.).

## Platform alternatives if XunHuPay doesn't fit

See `chinese-payment-platforms.md` for the full survey. Top alternatives:

- **BufPay** — pure individual, no merchant onboarding, no storefront photo
- **WeChat 小金商户助手** — official Tencent personal merchant (1.49% fee, 2026 new)
- **Alipay AI 收** — official Ant personal channel (0% through 2026)
- **XPay** — open-source self-host, 0% fee, but high account-freeze risk
