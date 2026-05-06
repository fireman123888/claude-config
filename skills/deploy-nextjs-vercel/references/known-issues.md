# Known Issues — Vercel + Next.js Deployment Catalog

Every issue here was hit during the mires.top deployment. Ordered by frequency / impact.

---

## #1: FUNCTION_INVOCATION_FAILED — "Cannot find module 'next/dist/...'"

**Symptom:** Every route returns 500. Static assets (robots.txt) work. Vercel runtime logs show:
```
Cannot find module 'next/dist/compiled/source-map'
Require stack:
- /var/task/node_modules/next/dist/compiled/next-server/server.runtime.prod.js
- /var/task/___next_launcher.cjs
```
Or similar with `next/dist/server/lib/trace/tracer` etc.

**Cause:** `next.config.js` has `outputFileTracingExcludes` excluding `**/node_modules/**` and/or `**/.next/**`. This strips Next.js's own runtime modules from the function bundle.

**Fix:** Delete the `outputFileTracingExcludes` block entirely (or at least remove `**/node_modules/**` and `**/.next/**`). Vercel's auto-tracing is correct.

```js
// BEFORE (broken)
outputFileTracingExcludes: {
  '*': [
    '**/.git/**',
    '**/.next/**',          // ← strips runtime
    '**/node_modules/**',   // ← strips deps
    '**/.cache/**',
  ],
},

// AFTER (working) — just remove the whole block
```

---

## #2: Runtime defaults to nodejs24.x

**Symptom:** Vercel logs show `Runtime: nodejs24.x`. Many deps (sharp, postgres, replicate) crash on Node 24.

**Fix:** Pin in `package.json`:
```json
{
  "engines": { "node": "22.x" }
}
```
Also can set in Vercel project Settings → General → Node.js Version → 22.x. Both are safer.

---

## #3: Env var saved as empty value (type "sensitive")

**Symptom:** `vercel env pull` shows `KEY=""` even though you ran `vercel env add KEY --value foo`.

**Cause:** `vercel env add` CLI defaults `NEXT_PUBLIC_*` vars to `type: sensitive`, and `--value` flag silently fails to populate the value field.

**Fix:** Skip the CLI. Use REST API with `type: plain`:

```bash
TOKEN=$(jq -r .token ~/AppData/Roaming/com.vercel.cli/Data/auth.json)
PROJECT_ID=$(jq -r .projectId .vercel/project.json)
TEAM_ID=$(jq -r .orgId .vercel/project.json)

# Find existing entry id, delete, re-create
ENVS=$(curl -s "https://api.vercel.com/v9/projects/$PROJECT_ID/env?teamId=$TEAM_ID" -H "Authorization: Bearer $TOKEN")
ID=$(echo "$ENVS" | python -c "import sys,json;d=json.load(sys.stdin);print([e['id'] for e in d['envs'] if e['key']=='NEXT_PUBLIC_BASE_URL'][0])")
curl -X DELETE "https://api.vercel.com/v9/projects/$PROJECT_ID/env/$ID?teamId=$TEAM_ID" -H "Authorization: Bearer $TOKEN"
curl -X POST "https://api.vercel.com/v10/projects/$PROJECT_ID/env?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"key":"NEXT_PUBLIC_BASE_URL","value":"https://example.com","type":"plain","target":["production","preview"]}'
```

---

## #4: TypeError: Invalid URL with trailing whitespace

**Symptom:** Logs show:
```
TypeError: Invalid URL
input: 'https://example.com   /api/auth'
```
(note the spaces between domain and path)

**Cause:** Env var value has trailing whitespace from copy-paste. Better-auth concatenates `baseURL + path` literally, leaving spaces in the URL string.

**Fix:** Delete + re-create the env var via REST API (PATCH cannot fix sensitive type vars).

---

## #5: ERR_PNPM_OUTDATED_LOCKFILE

**Symptom:** Build fails with:
```
ERR_PNPM_OUTDATED_LOCKFILE Cannot install with "frozen-lockfile" because pnpm-lock.yaml is not up to date with package.json
```

**Cause:** Project has both `package-lock.json` and `pnpm-lock.yaml`. Vercel auto-detects pnpm and runs frozen install, but you used `npm install` locally so the pnpm lock is stale.

**Fix:** Delete `pnpm-lock.yaml`. Vercel will fall back to npm with the correct `package-lock.json`.

---

## #6: maxDuration exceeds plan limit

**Symptom:**
```
Builder returned invalid maxDuration value for Serverless Function "api/foo". Serverless Functions must have a maxDuration between 1 and 300 for plan hobby.
```

**Fix:** Cap at 300 in any route that has `export const maxDuration = N`:
```ts
export const maxDuration = 300  // Hobby max
```

For Pro plan, max is 900. For Enterprise, 900+.

---

## #7: TypeScript build error from upstream API drift

**Symptom:**
```
Type error: Property 'forgetPassword' does not exist on type ...
```

**Cause:** package.json pins `^1.3.27` but resolved version (1.4.5+) renamed/removed APIs.

**Fix (quick):** Skip type check during build:
```js
// next.config.js
typescript: { ignoreBuildErrors: true },
eslint: { ignoreDuringBuilds: true },
```

**Fix (proper):** Pin exact version in package.json or rewrite the affected file to match new API. The quick fix is fine for shipping; the proper fix is for long-term maintenance.

---

## #8: BetterAuthError: You are using the default secret

**Symptom:** Build log warning, runtime crashes on auth-touching pages:
```
[Error [BetterAuthError]: You are using the default secret. Please set `BETTER_AUTH_SECRET` in your environment variables or pass `secret` in your auth config.]
```

**Fix:** Generate and set:
```bash
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
```
Add as Vercel env var `BETTER_AUTH_SECRET`. Production + Preview environments.

---

## #9: TypeError: Invalid URL during static gen

**Symptom:**
```
Collecting page data ...
TypeError: Invalid URL
```

**Cause:** Some module's URL parsing runs at build time with an env var that's missing or malformed.

**Fix:** Force the affected route to be dynamic (skip static gen entirely):
```ts
// in layout.tsx or page.tsx
export const dynamic = 'force-dynamic'
```

This trades some performance (every request goes through SSR) for build stability.

---

## #10: Build completes but deployment fails (no obvious error)

**Symptom:** Build logs show "Build Completed" then "Deploying outputs..." then nothing. Vercel UI says "Deployment failed".

**Fix:** Stream runtime logs via CLI:
```bash
vercel logs <deployment-url>
```
While streaming, hit a route to provoke output. The actual stack trace will appear here — Vercel's web UI hides it in metadata.

---

## #11: NEXT_PUBLIC_API_KEY mismatch (401)

**Symptom:** API routes return 401 "Invalid API key" only after redeploy.

**Cause:** Client bundle was built with old `NEXT_PUBLIC_API_KEY` (baked at build time), server has new value. Or vice versa.

**Fix:** After changing any `NEXT_PUBLIC_*` env var, **always** redeploy (`vercel deploy --prod --yes`). Bundles bake the value at build time.

---

## #12: Database connection issues with Neon

**Symptom:** First DB query throws or hangs.

**Causes:**
- Connection string has `&channel_binding=require` — most postgres clients ignore it but some warn
- DATABASE_URL has placeholder value when build runs (no connection attempt at build, but query at request time fails)
- Schema not pushed yet (`drizzle-kit push`)

**Fix:**
- Push schema once: `npx drizzle-kit push --force` (with valid DATABASE_URL in `.env`)
- Use `postgresql://...?sslmode=require` (drop `channel_binding` if it causes issues)
- For build-time placeholder fallback, see existing pattern in `src/db/index.ts`

---

## #13: Vercel CLI's `vercel api` command rejects paths

**Symptom:**
```
Error: Invalid arguments. Use an API path starting with /, or run `vercel api` interactively.
```

**Cause:** `vercel api` is mostly broken in CLI 52.x for direct calls.

**Fix:** Use plain `curl` with the auth token from `~/AppData/Roaming/com.vercel.cli/Data/auth.json` (Windows) or `~/.local/share/com.vercel.cli/auth.json` (Linux):
```bash
TOKEN=$(jq -r .token ~/AppData/Roaming/com.vercel.cli/Data/auth.json)
curl -H "Authorization: Bearer $TOKEN" "https://api.vercel.com/..."
```

---

## #14: nslookup shows wrong IP after DNS change

**Symptom:** You configured DNS, Spaceship API confirmed it, but `nslookup` still shows old IP.

**Cause:** Local proxy/VPN (Clash, V2Ray, WARP) is intercepting DNS. The 198.18.0.x range is a strong tell.

**Fix:** Query DoH directly to bypass:
```bash
curl -s "https://1.1.1.1/dns-query?name=mires.top&type=A" -H "Accept: application/dns-json"
```
Or test the actual website with `curl https://...` — that uses HTTP-level resolution.

---

## #15: User "starts a new Vercel project" repeatedly

**Symptom:** Vercel dashboard accumulates `mires-2qqo`, `mires-93zx`, `mires-cehn`, etc.

**Cause:** User keeps clicking "New Project" → fills env vars → hits Deploy → fails → goes back and starts ANOTHER new import.

**Fix:** Tell user to find the existing project in dashboard (sidebar list) and modify it, instead of re-importing. After first failed deploy, the project IS created — the deployment just failed. Subsequent fixes go via Settings → Environment Variables → Redeploy from Deployments tab.

---

## #16: Concurrency cap blocks the home page's own 4-panel UI

**Symptom:** Users click "Generate" and only 1 of the 4 panels gets a result. Vercel logs show 3 of 4 returning `429 user_busy` or `ip_busy`.

**Cause:** Per-IP concurrency cap (e.g. `1`) is below the natural request count of the UI (4 parallel panel calls per click).

**Fix:** The concurrency cap MUST be ≥ the parallel request count of the most demanding UX path. For the 4-panel home page:
- `perIp` ≥ 4 (recommend 6 for buffer)
- `perUser` ≥ 4 (recommend 8 to allow 4 panel + concurrent upscale)
- `global` ≥ 20 (recommend 40 to support ~10 concurrent users at full load)

In `lib/ratelimit.ts`:
```ts
export const CONCURRENCY = {
  perIp: 6,    // anonymous: 4 panel + 2 buffer
  perUser: 8,  // logged-in: 4 panel + upscale + 3 buffer
  global: 40,  // protects Pollinations
};
```

Also bump rate limits sized for "1 generate click = 4 reqs":
- IP rate: 5/min → **20/min** (5 clicks)
- User rate: 20/min → **40/min** (10 clicks)

---

## #17: Stale `.next` cache after `rm -rf .next` causes ENOENT during build

**Symptom:** Local `next build` reports `Error: ENOENT: no such file or directory, open '...\.next\server\pages-manifest.json'` even though the source files are intact.

**Cause:** `.next` was deleted while Next.js's build process was in flight, OR Windows file-system held some files that prevented full removal.

**Fix:** Don't manually `rm -rf .next` between builds. Just run `npm run build` — Next.js handles its own cache invalidation. If you must wipe, close all dev servers and editors that might hold file handles first.

A separate cause for the same error: when Vercel cloud build hits "Cannot find module for page: /optimizer/page" with `code: ENOENT`, suspect a syntax error or broken import in the page file itself, not the cache. Check the build log earlier — there's usually a real lint/type error preceding it.

---

## #18: Light-theme zinc colors leak through in dark themed sites

**Symptom:** Generation panel placeholder, model badge, or similar UI elements display as bright white squares against a dark theme background.

**Cause:** Original Vercel template (or shadcn defaults) hardcode `bg-zinc-50`, `bg-white/95`, `text-zinc-900`, `text-zinc-500` in components like `ImageDisplay.tsx` and `Stopwatch.tsx`. These are intentional for light-theme demos but clash with custom dark themes.

**Fix:** Search & replace hardcoded colors with theme tokens:
- `bg-zinc-50` → `bg-secondary/40` or `bg-card`
- `bg-white/95` → `bg-black/60 backdrop-blur-md`
- `text-zinc-900` → `text-foreground`
- `text-zinc-300/400/500` → `text-muted-foreground` (or branded gradient text for emphasis)

For loading states, use the theme's brand colors with `animate-pulse` + a `shimmer` keyframe sweep:
```css
@keyframes shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
```

---

## #19: Download button saves JPEG bytes with `.png` extension

**Symptom:** User downloads an "image.png" file but Photoshop / right-click-info reveals it's actually JPEG bytes.

**Cause:** Server returns JPEG (e.g. after sharp watermarking with `.jpeg({ quality: 92 })`), but the download helper sets `image/png` MIME and `.png` extension without re-encoding.

**Fix:** Always re-encode through Canvas before download:
```ts
const img = new Image();
await new Promise<void>((resolve, reject) => {
  img.onload = () => resolve();
  img.onerror = () => reject(new Error("Failed to decode"));
  img.src = `data:image/png;base64,${imageData}`; // browser auto-detects format
});
const canvas = document.createElement("canvas");
canvas.width = img.naturalWidth;
canvas.height = img.naturalHeight;
canvas.getContext("2d")!.drawImage(img, 0, 0);
const blob = await new Promise<Blob>((resolve, reject) => {
  canvas.toBlob(b => b ? resolve(b) : reject(new Error("encode")), "image/png");
});
// trigger download from this blob
```

Also: avoid `navigator.share` first if you want predictable download behavior — it pops a system share sheet on mobile. Just go straight to `<a download>`.

---

## #20: Better-auth warns "BETTER_AUTH_SECRET appears low-entropy"

**Symptom:** Vercel build log shows: `[Better Auth]: Warning: your BETTER_AUTH_SECRET appears low-entropy. Use a randomly generated secret for production.`

**Fix:** Generate a real 32-byte hex secret and set it in Vercel env:
```bash
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
```
Update via REST API (CLI's `--value` may silently fail — see Issue #3).

This is a warning, not an error — but on a production site it's worth fixing because a low-entropy secret means session tokens are easier to forge.

---

## #21: Resend domain verification fails with "Domain not started"

**Symptom:** After adding a domain via Resend API, `GET /domains/{id}` returns `status: "not_started"` even after 30+ minutes of waiting.

**Cause:** Resend doesn't auto-trigger DNS verification — you have to ask.

**Fix:** Hit the verify endpoint:
```bash
curl -X POST "https://api.resend.com/domains/$DOMAIN_ID/verify" \
  -H "Authorization: Bearer $RESEND_API_KEY"
```
Verification typically completes in <60 seconds after this nudge.

Also: a "send-only" Resend API key cannot manage domains. You need a **full-access** key for the initial domain registration step. After domain is verified, you can switch back to a send-only key for runtime to limit blast radius.

---

## #22: Adding sections requires keeping translation keys clean

**Symptom:** You replace `// FAQ\n  "faq.title": "..."` with a new block containing testimonials. The new build fails with `t("faq.title")` rendering an empty string in the FAQ section header.

**Cause:** The Edit replacement consumed the FAQ section's leading key. Easy to do because section comments are good replacement anchors.

**Fix:**
1. When adding sections to messages.ts, never use the FIRST line of an existing section as the `old_string` anchor. Use the LAST line of the previous section.
2. After every Edit on messages.ts, grep the file for the keys used by all neighboring components to confirm none vanished:
   ```bash
   grep -n '"faq\.\|"testimonials\.\|"footer\.' lib/messages.ts
   ```
3. The build won't fail (Next falls back to the key string), but the UI will show "faq.title" instead of "常见问题". Easy to spot if you smoke-test.

---

## #23: Redeploy by deploymentId regresses production

**Symptom:** You add an env var on Vercel, trigger redeploy via API
using the latest deployment's ID, and afterwards a page that existed
yesterday returns 404. Confused.

**Cause:** `POST /v13/deployments` with `deploymentId` rebuilds from
THAT deployment's source code, not from the latest git ref. If the ID
was from an older commit, you've effectively rolled back.

**Fix:** Deploy from the correct commit's deployment ID, or push an
empty commit to trigger Vercel's git auto-deploy. See
`vercel-env-api.md` "Critical" section for the verified options.

**Prevention:** Always `git log --oneline -5` before triggering a
redeploy and pick the deployment whose commit matches what you
actually want live.

---

## #24: better-auth React client doesn't expose forgetPassword/resetPassword

**Symptom:** `authClient.forgetPassword({ email })` throws "is not a
function" at build time even though emailAndPassword is enabled.
`authClient.resetPassword({...})` same.

**Cause:** The React client (`createAuthClient` from `better-auth/react`)
exposes named methods only for plugins. Even though emailAndPassword is
core functionality, password-reset endpoints aren't on the client SDK.

**Fix:** Use direct `fetch` to the API endpoints. Note the surprising
endpoint names (verified by grepping
`node_modules/better-auth/dist/api/index.d.mts`):
- `POST /api/auth/request-password-reset` (NOT `forget-password`)
- `POST /api/auth/reset-password`

```ts
const r = await fetch("/api/auth/request-password-reset", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ email, redirectTo: "/reset-password" }),
});
```

---

## #25: useSearchParams needs Suspense in App Router pages

**Symptom:** Build fails with `useSearchParams() should be wrapped in
a suspense boundary at page "/signin". Read more: ...missing-suspense...`.

**Cause:** Next.js App Router prerenders pages at build time. Hooks
like `useSearchParams` can suspend during prerender; without a
`<Suspense>` boundary, the prerender bails out fatally.

**Fix:** Split the page into a wrapper that returns `<Suspense><Inner /></Suspense>`
and an inner component that uses the hook:

```tsx
"use client";
import { Suspense } from "react";

export default function Page() {
  return <Suspense><Inner /></Suspense>;
}

function Inner() {
  const params = useSearchParams();
  // ...
}
```

---

## #26: Personal Alipay no longer sends transaction emails (2026)

**Symptom:** You set up Mailgun inbound routes + DNS + a forwarding
webhook to auto-match Alipay payments via email parsing. No emails
ever arrive at the webhook. Alipay help center has no "email
notification" toggle anywhere.

**Cause:** Personal Alipay accounts in 2026 don't have email
notifications for received payments. Verified by:
- Searching Alipay's official help center
- Checking that all major personal-collection-monitoring tools
  (BufPay, XPay, apppay/pay) use phone-based scraping, NOT email

**Fix:** Don't build email-based auto-match. Either:
- Stay on manual review (default for <30 orders/day)
- Use phone-based monitoring (XPay-style Android app POSTs to the
  generic `/api/checkout/auto-match` JSON webhook with Bearer auth)

The Mailgun setup wasn't wasted — keep the DNS records (free, inert)
in case Alipay ever revives email notifications.

---

## #27: Resend `onboarding@resend.dev` only sends to account owner

**Symptom:** Magic-link / verification emails from `Mires <onboarding@resend.dev>`
deliver fine to your own admin email, but never arrive for other users
(e.g., 2312670816@qq.com). Resend dashboard shows them as "delivered"
but the recipient doesn't see them.

**Cause:** Resend's `onboarding@resend.dev` is a sandbox sender —
**only delivers to the email address you signed up to Resend with**.
All other recipients get silently dropped.

**Fix:** Verify a custom domain on Resend (e.g., `mires.top`):
1. Resend dashboard → Domains → Add Domain (use apex or subdomain)
2. Add the SPF + DKIM CNAME records (Mailgun-style — `pdk1._domainkey`,
   `pdk2._domainkey` and SPF TXT) to Cloudflare
3. Wait for verification to turn green
4. Update Vercel `EMAIL_FROM` env var to `Mires <noreply@yourdomain>`
5. Redeploy

Verify by sending to a non-account-owner address and checking Resend's
`/emails` API for `last_event: "delivered"`.

---

## #28: Vercel API token expires in 24h

**Symptom:** Yesterday's `vca_*` token returns
`{"error":{"code":"forbidden","invalidToken":true}}`. You haven't done
anything.

**Cause:** Vercel CLI tokens (vca_*) have a 24-hour TTL by default.
Account-level tokens (vcp_*) created via the dashboard can have
longer TTL but you have to choose explicitly.

**Fix:**
- For one-shot work: ask user to `https://vercel.com/account/tokens`
  → Create Token → Full Account → 24h → paste it
- For longer-lived: ask for a 30-day or "no expiration" token
- Always **revoke after use** (same dashboard page → ...
  → Delete) — this is hygiene, not paranoia

The `vca_` prefix indicates CLI-issued; `vcp_` indicates
account-page-issued.

---

## #29: Playwright MCP fails with `npx -y` on Windows

**Symptom:** After `claude mcp add playwright -- npx -y @playwright/mcp@latest`,
`claude mcp list` shows `playwright: ✗ Failed to connect`.

**Cause:** npx's first-run output (downloading the package, etc.)
interferes with the JSON-RPC stdio handshake that MCP uses. The
package is fine; the npx wrapper is the problem.

**Fix:** Install the MCP package globally and use its binary path:
```bash
npm install -g @playwright/mcp
where playwright-mcp
# → C:\Users\<you>\AppData\Roaming\npm\playwright-mcp.cmd
claude mcp remove playwright
claude mcp add --scope user playwright -- C:/Users/<you>/AppData/Roaming/npm/playwright-mcp.cmd
```

`--scope user` is critical — without it the MCP only registers in the
project where you ran the add command. Restart Claude Code after.

---

## #30: ADMIN_EMAILS env var must be set or admin pages redirect everyone

**Symptom:** You log in as the email you expected to be admin,
navigate to `/admin/claims`, and get redirected to `/signin` — with no
visible error.

**Cause:** `requireAdminSession()` checks `ADMIN_EMAILS` env var; if
the var is unset/empty, the list is empty and no email matches.
Returns null → page redirects.

**Fix:** Set `ADMIN_EMAILS` on Vercel as a comma-separated list:
```
ADMIN_EMAILS=you@example.com,backup@example.com
```
Then redeploy (env vars don't apply to existing deployments without a
new build / cold-start).

**Detect early:** in dev, log `process.env.ADMIN_EMAILS` once at boot
so silent misconfiguration is obvious.
