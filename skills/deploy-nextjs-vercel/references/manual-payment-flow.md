# Manual QR-Code Payment Flow (Default)

For Chinese indie sites in 2026, this is the **recommended default** for
collecting payments. After trying every alternative on mires.top
(XunHuPay, epay_pro, Mailgun-based auto-match) we landed here.

For background on **why** the alternatives fail in 2026 see
`chinese-payment-platforms.md`. Short version:
- Third-party PSPs (虎皮椒/BufPay) often reject Alipay signing for
  Taiwan-resident operators (台胞证 format issues; 居住证 fixes most)
- epay_pro / cccyun-style aggregators are software you self-host —
  running one is unlicensed payment intermediation under
  《非银行支付机构条例》, **don't help with this path**
- Personal Alipay accounts **no longer send transaction email
  notifications** in 2026, so email-forward → webhook auto-match is
  permanently dead. Phone-based monitoring (XPay-style Android app) is
  the only path to "automatic" personal-account credit grant.

## Architecture

```
User flow:
  /pricing  → click pack
            → modal: 支付宝/微信 tabs + QR + (screenshot upload) + (note)
            → "我已付款" → POST /api/checkout/manual-claim
            → success: "已提交，等待核对"

Admin flow:
  Resend email "[Mires] 新订单待确认" → ADMIN_EMAILS recipients
  /admin/claims (gated by ADMIN_EMAILS env)
            → see pending_review orders + screenshot preview
            → "通过并发放积分" → POST /api/admin/grant
            → race-safe SQL flip + credit grant + transaction log

Optional (for future): /api/checkout/auto-match webhook
  Accepts JSON {amount, source, payerName?, externalId?}
  Bearer-auth via AUTO_MATCH_SECRET
  Same match+grant logic, but the source side (XPay Android app or
  similar) is the user's responsibility to wire up.
```

## DB schema (no migration if reusing payment_order)

Reuse the existing `payment_order` table. New status value
`pending_review`, provider `manual`. Stuff details into rawNotify JSON
to avoid migrations:

```ts
{
  paymentMethod: "alipay" | "wechat",
  note: string,                 // user's text note
  screenshotUrl: string | null, // Vercel Blob URL
  claimedAt: ISO,
  userEmail: string,
  // Added by approveAndGrant():
  approvedBy: "admin@..." | "auto:alipay",
  approvedAt: ISO,
  // Added by auto-match path only:
  autoMatchedAt, autoMatchedSource, payerName, externalId
}
```

## Key files

```
lib/admin.ts              isAdminEmail(email) + requireAdminSession()
lib/grant-claim.ts        approveAndGrant() — shared race-safe logic
lib/auto-match.ts         tryAutoMatch() — for webhook path
app/pricing/page.tsx      modal with QR display + claim form
app/api/checkout/manual-claim/route.ts   user submission + admin email
app/api/upload-screenshot/route.ts        Vercel Blob signed upload
app/admin/claims/page.tsx + ClaimActions.tsx   admin review UI
app/api/admin/grant/route.ts              admin approve/reject
app/api/checkout/auto-match/route.ts      JSON webhook (Bearer auth)
public/qr-alipay.{png,jpg}                user-supplied QR
public/qr-wechat.{png,jpg}                user-supplied QR
```

## Critical: race-safe grant via SQL predicate

Both manual admin grant AND auto-match converge on `approveAndGrant()`
in `lib/grant-claim.ts`. The race-safety comes from the SQL update:

```ts
const updated = await db
  .update(paymentOrder)
  .set({ status: "paid", paidAt: new Date(), rawNotify: mergedRaw })
  .where(sql`${paymentOrder.id} = ${orderId} AND ${paymentOrder.status} = 'pending_review'`)
  .returning({ userId: ..., creditAmount: ... });

if (updated.length === 0) {
  // Either order doesn't exist OR status was already changed.
  // DO NOT grant credits.
  return { ok: false, reason: "not_pending" };
}
// Only here do we add credits.
```

Without the `AND status = 'pending_review'` predicate, two parallel
admin clicks on the same order (or admin click + auto-match webhook
firing simultaneously) would each grant credits.

## Admin gate pattern

```ts
// lib/admin.ts
export function isAdminEmail(email) {
  const list = (process.env.ADMIN_EMAILS || "")
    .split(",").map(s => s.trim().toLowerCase()).filter(Boolean);
  return list.includes((email || "").toLowerCase());
}

export async function requireAdminSession() {
  const session = await auth.api.getSession({ headers: await nextHeaders() });
  if (!session?.user || !isAdminEmail(session.user.email)) return null;
  return session;
}
```

Used by:
- `/admin/claims/page.tsx` — `if (!session) redirect("/signin")`
- `/api/admin/grant/route.ts` — `if (!session) return 403`

`ADMIN_EMAILS` env var: comma-separated. Case-insensitive. Don't
hardcode emails in code.

## Screenshot upload via Vercel Blob

Frontend uses `@vercel/blob/client` `upload()` which calls the server
endpoint twice (token issuance + completion). Server endpoint:

```ts
// app/api/upload-screenshot/route.ts
import { handleUpload } from "@vercel/blob/client";

export async function POST(req) {
  const session = await getSession(...);
  if (!session?.user) return NextResponse.json({ error: "login_required" }, { status: 401 });

  const result = await handleUpload({
    body: await req.json(),
    request: req,
    onBeforeGenerateToken: async () => ({
      allowedContentTypes: ["image/jpeg", "image/png", "image/webp"],
      maximumSizeInBytes: 5 * 1024 * 1024,
      addRandomSuffix: true,
      tokenPayload: JSON.stringify({ userId: session.user.id }),
    }),
    onUploadCompleted: async ({ blob }) => { console.log(blob.url); },
  });
  return NextResponse.json(result);
}
```

Frontend:
```tsx
import { upload } from "@vercel/blob/client";
const blob = await upload(`screenshots/${Date.now()}-${file.name}`, file, {
  access: "public",
  handleUploadUrl: "/api/upload-screenshot",
  contentType: file.type,
});
// blob.url is the public URL — store in claim's rawNotify
```

**Manual-claim must validate the URL is a Vercel Blob URL** (defense in
depth — prevents user from claiming an attacker-hosted image is their
screenshot):
```ts
const screenshotUrl = typeof body.screenshotUrl === "string" &&
  /^https:\/\/[a-z0-9-]+\.public\.blob\.vercel-storage\.com\//i.test(body.screenshotUrl)
    ? body.screenshotUrl : null;
```

## Required env vars

| Var | Source | Purpose |
|---|---|---|
| `ADMIN_EMAILS` | manual | comma-separated admin email list |
| `BLOB_READ_WRITE_TOKEN` | Vercel auto-injects when Blob enabled | screenshot upload |
| `RESEND_API_KEY` | already set for auth emails | admin notifications |
| `EMAIL_FROM` | already set | admin notifications |
| `AUTO_MATCH_SECRET` | optional | only if wiring up auto-match webhook |

## Setup checklist for a fresh project

1. Add `payment_order` table to schema (or repurpose existing)
2. `npm i @vercel/blob resend`
3. Copy the 7 files above
4. Add QR images to `public/qr-{alipay,wechat}.{png,jpg}`
5. Set `ADMIN_EMAILS` env var on Vercel (and elsewhere)
6. Enable Vercel Blob in Storage tab → auto-injects `BLOB_READ_WRITE_TOKEN`
7. Test: log in as admin, submit fake order via /pricing, approve at /admin/claims, verify credit increment via /api/me/credits

## UX gotcha: UserBadge doesn't refresh on grant

The buyer's header credit badge in their own browser only updates on
page refresh / navigation. This is fine for the production flow (admin
approves, buyer sees update on their next visit) but feels sluggish if
testing as the same user (admin approves their own order). Don't try
to "fix" it — just refresh.

If you really want real-time updates: 30-second poll on UserBadge OR
WebSocket push. Both are overkill for manual approval flow that runs
at <30 orders/day.

## Known limit: scaling

- Manual admin review caps practical throughput at ~10 orders/day
  (1 minute per order including bank-records cross-check)
- Personal收款码 has WeChat/Alipay account-freeze risk above
  ~¥50k/month volume (treated as 经营性收款 by the platform's risk
  engine). For higher volume, register an actual 个体工商户 + apply
  for proper merchant account (0.6% fee, fully legal).
