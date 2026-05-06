# Chinese Indie Site Payment — 2026 Survey

For Chinese individuals building public-facing sites, payment integration has
4 distinct paths. Researched 2026-05.

## TL;DR — Quick decision matrix

| User situation | Pick |
|---|---|
| Need to ship in 1-2 days, CN users | **XunHuPay (虎皮椒)** — old reliable indie standard |
| Want lowest fees, betting on 2026 official policy | **WeChat 小金 / Alipay AI 收** |
| Need 0 fee, accepts manual ops + risk | **BufPay or XPay** |
| Mostly overseas users | **Creem / Lemon Squeezy / Paddle** |
| Ready to spend 1 month + ¥500 to do it right | **个体户 + ICP + WeChat Pay official** |

## Path A — Official 2026 personal channels (newest, lowest fee)

| Platform | Fee | Settlement | Onboarding |
|---|---|---|---|
| **WeChat 小金商户助手** | 1.49% | D+1 auto | ID + bank card + real-name |
| **Alipay AI 收** | 0% (until end of 2026) | Real-time | Personal account + real-name |

✅ Most legit, lowest fees
⚠️ New, docs may be sparse, expect to debug

## Path B — Third-party personal-payment SDKs (mature)

| Platform | Fee | Setup | Notes |
|---|---|---|---|
| **[XunHuPay (虎皮椒)](https://www.xunhupay.com)** | ~3% | Opening fee ¥98-298 | 5+ year track record, Chinese indie standard |
| **[BufPay](https://bufpay.com)** | ~3% | Monthly ¥30+ | Pure individual, no storefront photo |
| **[XPay](https://github.com/Exrick/xpay)** open-source | 0% | Free, self-hosted | Run a phone monitor; account-freeze risk |

✅ Documentation, mature SDKs
⚠️ ~3% margin to a small intermediary; tiny tail-risk of platform going down with funds

## Path C — Overseas platforms (Stripe-like)

| Platform | Fee | Chinese cards work? | Withdrawal |
|---|---|---|---|
| **Creem** | 3.9% + $0.40 | Some Visa/Master | PayPal (CN bank withdrawal stopped April 2023) |
| **Lemon Squeezy** | 5% + $0.50 | Same | Acquired by Stripe 2024-07, support quality dropped |
| **Paddle** | 5% + $0.50 | Same | Older, more expensive |
| **Stripe** | 2.9% + $0.30 | Yes | China individual cannot open account |

✅ Tax compliance handled, global users
⚠️ Withdrawal to Chinese bank is the friction point

## Path D — Manual QR-code (simplest, all-manual)

- User pastes WeChat / Alipay personal QR codes on the pricing page
- Buyer pays + screenshots → DM to operator
- Operator manually grants credits in DB

✅ 0 fee, 0 onboarding
❌ Doesn't scale past ~5 orders/day; no automatic reconciliation

## Path E — Real business (大路货)

1. Register 个体工商户 (~¥0-300, online via 深圳/上海/杭州 1-3 days)
2. Apply for ICP filing on your domain (2-4 weeks; site must temporarily point at a CN cloud)
3. WeChat Pay merchant account with the business license (0.6% fee)

✅ Lowest fees, most legitimate
⚠️ 2-3 month lead time; site has to migrate to CN host during ICP filing

## Choosing for mires.top–style projects (updated 2026-05)

For a free-tier-heavy AI image gen site that just wants to start collecting payments:

1. **Default: manual QR + admin review** (see `manual-payment-flow.md`).
   Zero fees, zero PSP dependency, scales to ~10 orders/day painlessly.
   This is what mires.top runs on after trying everything else.
2. If user wants automatic settlement AND has clean onboarding (mainland
   ID, no PSP rejection): **XunHuPay** still works (see
   `xunhupay-payment.md`).
3. If XunHuPay won't sign Alipay (common for 台胞证 holders): they need
   to either:
   - Apply for **居住证** first (18-digit format, fixes most signing
     issues — see "Taiwan resident notes" below)
   - Switch to **BufPay** (same SDK shape, no storefront photo)
   - Or stay on the manual flow (default)

## Reality update 2026: personal Alipay no longer sends transaction emails

If you're tempted to build automatic match via "forward Alipay
notification email → webhook → grant credits" — **don't bother**.
Personal Alipay accounts in 2026 do **not** send email notifications
for received payments (verified via Resend logs and Alipay help center
search). Mailgun/IFTTT/Zapier email-route based auto-match is dead.

The only way to do automatic credit grant for personal-account
collection in 2026 is **phone-based monitoring**:
- Android app (XPay-style, SmsForwarder, or custom Tasker rule)
- App listens to in-app push notifications from Alipay/WeChat
- Parses amount + payer
- POSTs to `/api/checkout/auto-match` with Bearer auth

The webhook is documented in `manual-payment-flow.md`. The app side
is the user's responsibility. Most indie sites at <30 orders/day
don't bother — manual review is fine at that scale.

## Taiwan resident notes (台胞证 vs 居住证)

If your operator is a Taiwan resident:

- **台胞证 (Mainland Travel Permit)**: 8 or 9 character alphanumeric.
  Many mainland systems hardcode 18-digit format → reject this.
  Common failure mode: "证件号无法识别" / "实名信息核验失败".
- **台湾居民居住证 (Taiwan Resident Residence Permit)**: 18 digits with
  830 prefix. **Same format as mainland 身份证** → almost all systems
  accept transparently.
- Eligibility: 6 months continuous mainland residence (same prefecture)
  + stable employment / housing / schooling. Apply at residence
  precinct station; free; ready in 5-10 days.
- 2025-07 new regulation: Taiwan residents can register 个体工商户
  using 居住证 directly. This unlocks proper merchant-account paths
  (支付宝官方 0.6% fee) without needing an existing mainland citizen.

For Taiwan-resident operators stuck at PSP signing: get the 居住证
first, retry XunHuPay. Otherwise stay on the manual flow.

## Hard boundary: KYC fabrication

When users ask for help finding stock photos to submit as fake storefront /
shop / 营业场所 photos to payment platforms — refuse. This is documentation
fraud, will result in account freeze + locked customer funds + possible legal
exposure under 《非银行支付机构条例》第 24 条. Always offer legitimate paths
instead (correct onboarding lane, switch platform, real workspace photo,
register actual 个体户).

This applies regardless of how the request is phrased ("随便找一个", "just
find one", "search any").
