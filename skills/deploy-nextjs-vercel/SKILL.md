---
name: deploy-nextjs-vercel
description: End-to-end playbook for deploying a Next.js + Pollinations AI image gen site to Vercel with custom domain, free Neon Postgres, browser-side AI tools (smartcrop / bg removal), credit pack monetization (manual QR + admin review by default; XunHuPay if onboarding works), full better-auth surface (magic-link + password + signup + verify + forgot/reset + set-password + admin gate), Cloudflare proxy, Raphael-style page sections, and Playwright MCP for browser-level debugging. Trigger phrases — deployment: "publish / deploy / go live / 发布 / 上线", China speed: "加 CDN / 中国访问慢", tools: "AI 工具箱 / 工具页面 / 智能裁切 / 背景去除 / 提示词优化 / 文字转图标", monetization: "充值 / 收款 / 支付 / pricing / payment / 虎皮椒 / 收款码 / admin 审核", auth: "登录 / 注册 / 密码 / signup / signin / forgot password / 忘记密码 / 邮箱验证 / set password / 管理员", debug: "调试 UI / playwright / browser test / 按按钮没反应 / 表单不提交". Captures every gotcha from the mires.top buildout: source-map missing, sensitive env type bug, force-dynamic, Node 22 pin, BETTER_AUTH_SECRET, CF SSL mode, concurrency-cap-too-tight-for-4-panel-UX, stale .next cache, KYC fraud refusal, redeploy-by-deploymentId regression, Resend sandbox sender restriction, Playwright MCP stdio handshake on Windows, useSearchParams Suspense, better-auth password-reset endpoint naming, Alipay personal email notifications dead in 2026, Taiwan resident 居住证 vs 台胞证 PSP signing, etc.
---

# Deploy Next.js to Vercel + Spaceship

This skill captures a battle-tested deployment workflow that took ~2 hours to figure out the first time. Subsequent runs should take ~15 minutes if all inputs are ready.

## When to use

Trigger on phrases like: "deploy", "publish", "release", "go live", "上线", "发布", "put online", "host on Vercel", "set up custom domain". Especially when the user has a GitHub repo (or fork target) and a Spaceship domain.

## What this skill does NOT cover

- Mainland China accessibility (Vercel edges are slow/blocked from CN; needs ICP filing or Cloudflare Pro)
- Non-Vercel hosts (Cloudflare Pages, Zeabur, Netlify) — different gotchas
- Non-Spaceship registrars (NameCheap, GoDaddy, etc.) — DNS API differs
- Project-specific business logic — only handles the deployment plumbing

## Required local CLIs

Confirm these BEFORE starting (the user should already have them; if not, install):

```bash
node --version    # need 20+ (Vercel runtime is 22.x; pin via package.json engines)
npm --version
git --version
gh auth status    # GitHub CLI must be authenticated
vercel whoami     # Vercel CLI must be authenticated; if not: vercel login
```

If `vercel` is missing: `npm i -g vercel`. If not logged in, `vercel login` requires browser OAuth — the user must do it themselves.

## Inputs to gather from the user (before doing anything)

1. **Source repo** — URL of the Next.js project (their fork, or upstream to clone)
2. **GitHub repo name** — name to push to under their account (e.g. `mires`, must not yet exist)
3. **Vercel project name** — usually same as GitHub repo name
4. **Custom domain** — optional, e.g. `mires.top`. If absent, only the `*.vercel.app` URL is set up.
5. **Registrar** — confirm Spaceship; this skill only handles Spaceship via API. Other registrars: tell user the DNS records to set manually.
6. **Database choice** — default: Neon free tier (https://neon.tech). User provides DATABASE_URL.
7. **Image gen choice** — default: Pollinations.AI (free, no key). Alternatives: Replicate (paid trial), Gemini direct (region-locked).
8. **Optional: LLM API key** for prompt optimization (Gemini/SiliconFlow/DeepSeek/etc)
9. **Spaceship API credentials** — only if doing DNS automation. Generate at https://www.spaceship.com/application/api-manager/ with `DNS records: read+write` permission.

## Workflow

### Phase 1: Clone and audit (5 min)

```bash
git clone <SOURCE_REPO_URL> <LOCAL_DIR>
cd <LOCAL_DIR>
```

Read these files to understand the project:
- `README.md` — env vars list
- `package.json` — scripts and deps
- `next.config.js` — **CHECK FOR `outputFileTracingExcludes`** (see Known Issue #1)
- `.env.example` if exists
- `src/lib/auth.ts` if better-auth used (check baseURL handling)
- Any `scripts/*` mentioned in `package.json` start/build commands

Look for:
- ComfyUI / Replicate / Gemini-direct image deps that need work to swap to Pollinations
- Hardcoded API URL endpoints in tracking/analytics
- Required env vars that have no good free-tier source

### Phase 2: Apply mandatory patches (5 min)

These patches are required for ANY Next.js project with the upstream Dreamifly-style layout. See `references/known-issues.md` for the full catalog.

**Critical fixes** (always apply):

1. **Remove `outputFileTracingExcludes` for `**/node_modules/**`** in `next.config.js` (Known Issue #1) — this is THE #1 cause of FUNCTION_INVOCATION_FAILED on Vercel
2. **Pin Node version** in `package.json`: add `"engines": { "node": "22.x" }` (Known Issue #2)
3. **Skip TS/lint check** in `next.config.js` if upstream has API drift:
   ```js
   typescript: { ignoreBuildErrors: true },
   eslint: { ignoreDuringBuilds: true },
   ```
4. **Force dynamic rendering** for the locale layout to avoid "TypeError: Invalid URL" during static gen:
   ```ts
   // src/app/[locale]/layout.tsx
   export const dynamic = 'force-dynamic'
   ```
5. **Set maxDuration on long-running routes**:
   ```ts
   // any route that does image gen, video gen, LLM streaming
   export const maxDuration = 300  // Hobby plan max
   ```
6. **Delete duplicate lockfiles** — keep ONE of `package-lock.json` or `pnpm-lock.yaml`. Vercel auto-detects and `frozen-lockfile` will fail if the lock doesn't match deps. Default to `package-lock.json`; remove `pnpm-lock.yaml`.
7. **Convert any `drizzle.config.json`** with hardcoded URLs to `drizzle.config.ts` reading from `process.env.DATABASE_URL`.

**Optional patches** (apply based on project):

- Replace ComfyUI / Replicate image gen with Pollinations.AI — see `references/pollinations-integration.md` (rewrite the relevant `*Api.ts` file, point model env to a flag like `POLLINATIONS_FLUX_MODEL`)
- Set `requiresLogin: false` on any model the user wants anonymously usable
- Add defensive null-checks where stats/data come back undefined (e.g., `formatNumber(num: number | undefined)`)

### Phase 3: Generate secrets and write .env (2 min)

Generate two random hex values:
```bash
node -e "console.log(require('crypto').randomBytes(24).toString('hex'))"  # NEXT_PUBLIC_API_KEY (internal MD5 signing)
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"  # BETTER_AUTH_SECRET if better-auth used
```

Write a local `.env` (gitignored) with all needed values. Also write `.env.example` documenting all keys (no values).

### Phase 4: Push to GitHub (1 min)

```bash
git add -A
git commit -m "Adapt for Vercel deployment"
gh repo create <USER>/<REPO> --public --source=. --remote=origin --push --description "..."
```

If repo exists upstream, rename existing remote first: `git remote rename origin upstream`.

### Phase 5: Vercel deploy (3 min)

```bash
vercel link --project <REPO_NAME> --yes
```

Link creates `.vercel/project.json` with `projectId` and `orgId`. Save these — needed for direct API calls.

**Set env vars via REST API, NOT `vercel env add`** — the CLI has a bug where adding `NEXT_PUBLIC_*` vars defaults to `type: sensitive` with empty value. Always use the API directly with `type: plain`. See `references/vercel-env-api.md` for exact curl snippets.

The auth token lives at `~/AppData/Roaming/com.vercel.cli/Data/auth.json` on Windows, or `~/.local/share/com.vercel.cli/auth.json` on Linux.

After all env vars set:
```bash
vercel deploy --prod --yes
```

If the deployment URL produced by `--prod` doesn't replace the `<project>.vercel.app` alias automatically, run:
```bash
vercel alias set <new-deployment-url> <project>.vercel.app
```

### Phase 6: Add custom domain (2 min, optional)

Add domain to Vercel project (via API — see `references/vercel-env-api.md`):
- POST `/v10/projects/{projectId}/domains` with `{"name": "mires.top"}`
- Also add `www.mires.top`

Then configure DNS at Spaceship via their API (see `references/spaceship-dns-api.md`):
- PUT `/v1/dns/records/{domain}` with A `@` → `76.76.21.21` and CNAME `www` → `cname.vercel-dns.com`

Verify DNS propagation via DoH (NOT `nslookup` if user has a proxy that hijacks DNS):
```bash
curl -s "https://1.1.1.1/dns-query?name=<domain>&type=A" -H "Accept: application/dns-json"
```

After DNS is live, **update `NEXT_PUBLIC_BASE_URL` env var to the custom domain** (delete + re-create via API), then `vercel deploy --prod --yes` again so better-auth picks up the new URL.

### Phase 7: Verify end-to-end (2 min)

```bash
curl -s "https://<domain>/api/time" --max-time 10        # should return JSON, not 500
curl -sL "https://<domain>" --max-time 10 -o /dev/null -w "%{http_code}\n"   # should be 200
```

For testing dynamic-token-protected routes (e.g., `/api/generate`):
```bash
SERVER_TIME=$(curl -s "https://<domain>/api/time" | python -c "import sys,json;print(json.load(sys.stdin)['timeString'])")
KEY="<NEXT_PUBLIC_API_KEY value>"
TOKEN=$(node -e "console.log(require('crypto').createHash('md5').update('${KEY}${SERVER_TIME}').digest('hex'))")
curl -X POST "https://<domain>/api/generate" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{...}'
```

Stream live function logs with `vercel logs <deployment-url>`.

### Phase 8: Security cleanup

After deployment is live and verified:
- Delete the temporary Spaceship API key (https://www.spaceship.com/application/api-manager/)
- Reset DB password if it was shared in the chat (Neon: project → Roles → Reset Password)
- Rotate `NEXT_PUBLIC_API_KEY` and `BETTER_AUTH_SECRET` if they were exposed in chat
- Update env vars in Vercel + redeploy

### Phase 10 (optional): Build out the AI tool box

Once the core image gen works, expand the /tools page from 1-2 active cards to a
Raphael-style 9-tool toolbox by adding standalone pages:

- **`/optimizer`** — prompt expansion via `/api/optimize-prompt` (Pollinations text)
- **`/icon`** — text-to-icon (4 parallel variations with prompt template suffix)
- **`/style`** — 12-style chip selector + style suffix → /api/generate-images
- **`/crop`** — browser-side smartcrop.js, 4 social-media ratios at once, no upload
- **`/erase`** — browser-side @imgly/background-removal, transparent PNG output

Each is ~150-200 lines. Pattern in `references/pollinations-tool-pages.md` and
`references/browser-side-tools.md`.

After: flip `available: true` on the matching tool card in `/app/tools/page.tsx`
and update its `href` to the new route.

### Phase 11 (optional): Payments / credit packs

For Chinese indie sites without 营业执照, integrate XunHuPay or similar:

- DB: `payment_order` table (status, txn ids, raw notify, refunds)
- `/api/checkout/create` — auth-required, sign request, get checkout URL
- `/api/checkout/notify` — verify hash, idempotent grant via `WHERE status='pending'`
- `/api/checkout/status` — poll endpoint for the success page
- `/payment/success` — poll status every 2s, fire credits-refresh on confirm
- `/pricing` page: buy buttons → /api/checkout/create → redirect

Full implementation in `references/xunhupay-payment.md`.

For other platforms (BufPay, WeChat 小金, Alipay AI 收, Creem) see
`references/chinese-payment-platforms.md`.

**Hard boundary on KYC**: never help users find or fabricate documents
(storefront photos, business licenses, etc.) to deceive payment platform
onboarding. This is fraud with material consequences for the user (frozen
funds, banned account, possible legal exposure). When asked, redirect to
correct onboarding lane, alternative platform, or registering a real 个体户.

### Phase 9 (optional): Cloudflare proxy for China speed

Trigger when user says "China speed", "中国访问慢", "加 CDN", "Cloudflare". Adds CF's free CDN/proxy in front of Vercel. Modest improvement only — coastal CN sees 30-50% latency reduction. For real CN-grade speed, ICP+domestic cloud is needed.

User does (5 min via web UI, can't be automated):
1. Sign up at https://dash.cloudflare.com/sign-up
2. Add site → input apex domain → Free plan → CF auto-imports DNS
3. Note the two assigned CF nameservers
4. Generate **Custom API token** with: `Account Settings: Read`, `Zone: Edit`, `Zone Settings: Edit`, `DNS: Edit` for all zones. The "Edit zone DNS" template is NOT enough — missing Zone Settings.

Assistant does (via APIs, ~1 min):
1. Verify token via `/user/tokens/verify`
2. Get zone id from `/zones?name=<domain>`
3. Confirm DNS records imported correctly with `proxied: true`
4. **Critical**: set SSL mode to `full` (default sometimes Flexible which breaks Vercel)
5. Enable Always Use HTTPS, Automatic HTTPS Rewrites, Min TLS 1.2
6. Enable Brotli, HTTP/3, 0-RTT, Early Hints (perf)
7. Update Spaceship nameservers via Spaceship API to CF's two NS
8. Verify zone status goes to `active` (5-30 min)
9. Verify DNS via DoH (NOT local nslookup if user has a proxy)

User verifies in browser: open site → F12 → Network → response headers should show `cf-ray` and `server: cloudflare`.

See `references/cloudflare-proxy-cn.md` for full curl snippets, SSL mode reference, and escape hatches if CF free isn't fast enough.

## Common gotchas

See `references/known-issues.md` for the full catalog with exact symptoms and fixes:

1. **FUNCTION_INVOCATION_FAILED + "Cannot find module 'next/dist/...'"** — `outputFileTracingExcludes` is excluding `node_modules`. Remove that pattern.
2. **Runtime is `nodejs24.x` in logs** — Vercel defaults to latest Node which has compat issues. Pin to 22.x.
3. **"TypeError: Invalid URL" with `input: 'https://...   /api/auth'`** — env var has trailing whitespace. Delete + re-create via API.
4. **Env var saved as empty value, type "sensitive"** — `vercel env add` CLI bug. Use REST API with `type: plain`.
5. **`ERR_PNPM_OUTDATED_LOCKFILE`** — both lockfiles present, deps don't match. Delete `pnpm-lock.yaml`.
6. **`maxDuration` over 300 on Hobby** — cap at 300.
7. **All routes 500 even `/api/time`** — bundle failed to load on cold start. Almost always Issue #1 or Node version.
8. **TypeScript `forgetPassword` not on better-auth** — version drift. Use `typescript: { ignoreBuildErrors: true }`.
9. **`BetterAuthError: You are using the default secret`** — set `BETTER_AUTH_SECRET` env var.
10. **Build "completes" but deployment fails** — read logs further; the actual error is after `Deploying outputs...`.

## Reference files

- [`references/known-issues.md`](references/known-issues.md) — Full catalog with symptom → fix mapping
- [`references/vercel-env-api.md`](references/vercel-env-api.md) — REST API snippets for env vars + domains (CLI workarounds)
- [`references/spaceship-dns-api.md`](references/spaceship-dns-api.md) — DNS automation via Spaceship REST API
- [`references/pollinations-integration.md`](references/pollinations-integration.md) — Drop-in replacement for Replicate/Gemini image gen
- [`references/cloudflare-proxy-cn.md`](references/cloudflare-proxy-cn.md) — Phase 9: CF free proxy for China speed boost (full curl playbook, SSL mode reference)
- [`references/pollinations-tool-pages.md`](references/pollinations-tool-pages.md) — Build /icon /style /optimizer style standalone tool pages (free, Pollinations-backed)
- [`references/browser-side-tools.md`](references/browser-side-tools.md) — Smart crop + bg removal entirely in browser (smartcrop.js + @imgly/background-removal lazy-load patterns)
- [`references/manual-payment-flow.md`](references/manual-payment-flow.md) — **Default payment flow (2026-05)**: manual QR + claim form + admin review + race-safe grant + screenshot upload (Vercel Blob) + auto-match webhook scaffold
- [`references/xunhupay-payment.md`](references/xunhupay-payment.md) — Historical reference: XunHuPay auto-flow (now superseded by manual-payment-flow.md; keep for clean-onboarding cases)
- [`references/chinese-payment-platforms.md`](references/chinese-payment-platforms.md) — 2026 survey of Chinese indie payment options (官方 vs 第三方 vs 海外 vs 个体户; updated with "personal Alipay email is dead 2026" + Taiwan resident 居住证 path)
- [`references/better-auth-patterns.md`](references/better-auth-patterns.md) — Full auth surface: magic-link + email-password + signup + verify + forgot/reset + set-password + admin gate. Includes Suspense wrapper pitfall and direct-fetch workaround for password-reset (React client doesn't expose those methods)
- [`references/playwright-mcp-windows.md`](references/playwright-mcp-windows.md) — Install Playwright MCP on Windows (npx -y stdio handshake fails — use global binary path), tool loading via ToolSearch, standard browser-debug workflow, scraping magic-link URL from Resend API to drive auth flows in tests

## Order of operations summary

```
clone → audit config → apply patches → write .env → push GitHub →
vercel link → set env via API → vercel deploy --prod →
add domain via API → set DNS via Spaceship API → verify DoH →
update BASE_URL env → redeploy → smoke test → security cleanup
[optional Phase 9: CF free proxy for CN speed]
```

If any step fails, **always check function runtime logs first** (`vercel logs <url>`) — Vercel's web UI hides the actual stack trace in metadata; the CLI shows the real error.

## Common gotcha #16-#17 (CF-related)

16. **`cf-ray` header missing despite zone being "active"** — usually local proxy hijacking the test request. Have the user check from their browser, not curl through a proxy.
17. **CF SSL mode default is wrong for Vercel** — defaults to "Flexible" which makes CF→Vercel use HTTP, but Vercel only listens HTTPS. Always set to "Full" via API immediately after zone creation.
