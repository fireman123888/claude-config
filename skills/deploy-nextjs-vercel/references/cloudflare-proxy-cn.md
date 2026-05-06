# Cloudflare Free Proxy — China Speed Optimization

Adds Cloudflare's free CDN/proxy in front of an existing Vercel deployment to improve mainland China access. **Modest improvement only** — coastal provinces see 30-50% latency reduction, inland sees 10-20%. For real China speed, ICP filing + domestic cloud is required.

## When to use this

- User says "中国访问慢", "China speed", "提升 CDN", "加 Cloudflare"
- AND user does NOT want ICP filing (too slow, too much paperwork)
- AND user is OK with $0 spend

## When NOT to use this

- User needs sub-100ms latency for CN users (CF free won't get there — need CF Pro $20/mo with China Network, or Zeabur HK, or ICP)
- User is hosting on a CN cloud already (CF in front would route abroad and back, slower)
- User has GFW-blocked content (Vercel content is OK; user-uploaded might be flagged)

## Realistic latency expectations

| User location | Direct Vercel US | + CF Free | + CF Pro China Network | + ICP/CN cloud |
|---|---|---|---|---|
| 上海 / 北京 | 300-1000ms | 150-300ms | 80-120ms | 10-30ms |
| 广州 / 深圳 | 250-700ms | 130-250ms | 70-100ms | 10-30ms |
| 成都 / 重庆 | 600-1500ms | 350-700ms | 120-200ms | 20-50ms |
| 内陆三/四线 | 1000-2500ms | 500-1200ms | 150-300ms | 30-80ms |

## Prerequisites the user must do (5 minutes)

1. Sign up at https://dash.cloudflare.com/sign-up
2. **Add site** in CF dashboard: input the apex domain (e.g. `mires.top`) → choose **Free** plan → CF auto-imports existing DNS records
3. Note the two assigned nameservers (e.g. `deborah.ns.cloudflare.com`, `troy.ns.cloudflare.com`)
4. Generate a **Custom API token** at https://dash.cloudflare.com/profile/api-tokens with these permissions:
   - **Account** → Account Settings: Read
   - **Zone** → Zone: Edit
   - **Zone** → Zone Settings: Edit
   - **Zone** → DNS: Edit
   - **Zone Resources** → Include all zones from the account
5. Provide the token to the assistant

The "Edit zone DNS" prebuilt template is NOT enough — it lacks Zone Settings: Edit needed for SSL mode and other config.

## Automation steps (assistant's playbook)

```bash
CF_TOKEN="<token>"

# 1. Verify token
curl -s "https://api.cloudflare.com/client/v4/user/tokens/verify" \
  -H "Authorization: Bearer $CF_TOKEN" | jq

# 2. Get zone id (zone must already exist — user adds via web UI)
ZONE_ID=$(curl -s "https://api.cloudflare.com/client/v4/zones?name=mires.top" \
  -H "Authorization: Bearer $CF_TOKEN" | jq -r '.result[0].id')

# 3. Verify DNS records imported by CF and that proxy is on
curl -s "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
  -H "Authorization: Bearer $CF_TOKEN" | jq '.result[] | {type, name, content, proxied}'
# Confirm: A @ → 76.76.21.21 (proxied: true), CNAME www → cname.vercel-dns.com (proxied: true)

# 4. SSL mode = full (CRITICAL — default is sometimes Flexible which breaks Vercel)
curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/ssl" \
  -H "Authorization: Bearer $CF_TOKEN" -H "Content-Type: application/json" \
  -d '{"value":"full"}'

# 5. HTTPS enforcement
curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/always_use_https" \
  -H "Authorization: Bearer $CF_TOKEN" -H "Content-Type: application/json" \
  -d '{"value":"on"}'

curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/automatic_https_rewrites" \
  -H "Authorization: Bearer $CF_TOKEN" -H "Content-Type: application/json" \
  -d '{"value":"on"}'

curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/min_tls_version" \
  -H "Authorization: Bearer $CF_TOKEN" -H "Content-Type: application/json" \
  -d '{"value":"1.2"}'

# 6. Performance: Brotli, HTTP/3, 0-RTT, Early Hints
for setting in brotli http3 0rtt early_hints; do
  curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/$setting" \
    -H "Authorization: Bearer $CF_TOKEN" -H "Content-Type: application/json" \
    -d '{"value":"on"}'
done

# 7. Update Spaceship nameservers to CF's (uses Spaceship API token)
SP_KEY="..."; SP_SEC="..."
curl -X PUT "https://spaceship.dev/api/v1/domains/mires.top/nameservers" \
  -H "X-Api-Key: $SP_KEY" -H "X-Api-Secret: $SP_SEC" \
  -H "Content-Type: application/json" \
  -d '{"provider":"custom","hosts":["deborah.ns.cloudflare.com","troy.ns.cloudflare.com"]}'

# 8. Verify zone goes from "pending" to "active" (typically 5-30 min)
curl -s "https://api.cloudflare.com/client/v4/zones/$ZONE_ID" \
  -H "Authorization: Bearer $CF_TOKEN" | jq '.result | {status, name_servers}'

# 9. Verify DNS propagation via independent DoH (NOT local nslookup — proxies hijack)
curl -s "https://1.1.1.1/dns-query?name=mires.top&type=A" -H "Accept: application/dns-json" | jq
curl -s "https://dns.google/resolve?name=mires.top&type=A" | jq
# Expected: 104.21.x.x and 172.67.x.x (CF anycast IPs), NOT the original Vercel IP
```

## SSL Mode reference

Cloudflare has 4 SSL modes; using the wrong one breaks the site:

| Mode | User→CF | CF→Origin | Use case |
|---|---|---|---|
| Off | HTTP | HTTP | Plain HTTP, no SSL anywhere (insecure) |
| **Flexible** | HTTPS | **HTTP** | ❌ Breaks Vercel (Vercel only listens HTTPS) |
| **Full** | HTTPS | HTTPS (no cert verify) | ✅ Use this for Vercel — works with auto-issued cert |
| Full (strict) | HTTPS | HTTPS (cert verified) | Best practice if origin has trusted cert |

For Vercel-fronted sites, **`full` is required**. `full (strict)` would also work since Vercel uses Let's Encrypt, but is more brittle to cert renewal timing.

## Settings Cloudflare sets to wrong default for Vercel

After CF adds a zone, audit these in addition to SSL:

- **SSL/TLS encryption mode**: defaults sometimes to "Flexible" → set to "Full"
- **Always Use HTTPS**: usually OFF → turn ON (forces HTTP→HTTPS redirect at edge)
- **Automatic HTTPS Rewrites**: usually OFF → turn ON
- **Speed → Brotli**: usually ON, verify
- **Network → HTTP/3 (with QUIC)**: usually OFF → turn ON
- **Network → 0-RTT Connection Resumption**: usually OFF → turn ON

## Verification gotchas

- **Local `nslookup` lies** if user has a Clash/V2Ray/WARP proxy hijacking DNS. Always verify via:
  ```bash
  curl -s "https://1.1.1.1/dns-query?name=<domain>&type=A" -H "Accept: application/dns-json"
  curl -s "https://dns.google/resolve?name=<domain>&type=A"
  ```
- **`curl` from a system with HTTP_PROXY set** may bypass `--resolve`, going via proxy's own DNS resolution. Test from user's actual browser:
  - Open the site, F12 → Network tab → click any request → Response Headers
  - **Should see**: `cf-ray: xxxxxxx-XXX`, `server: cloudflare`
  - If absent: CF is not in path; check zone status, DNS propagation, browser DNS cache

## After everything works

Tell the user to **delete both API tokens immediately** since they were exposed in chat:
- Cloudflare: https://dash.cloudflare.com/profile/api-tokens (Delete the custom token)
- Spaceship: https://www.spaceship.com/application/api-manager/ (Delete the API key)

DNS configuration persists; deleting tokens doesn't undo the work.

## Escape hatches if CF Free isn't fast enough

1. **CF Pro + China Network** ($20/month) — same setup, just upgrade plan and enable "China Network" in Speed → Optimization. Routes via CF's PoPs inside China (via JD Cloud partnership). Real CN-grade speed.
2. **Zeabur Hong Kong region** — redeploy the same Next.js project on Zeabur HK. ~50-100ms from CN. No ICP needed. Free tier exists.
3. **ICP filing + domestic cloud** — best CN speed. 2-4 weeks paperwork. Domain must point to a CN cloud during filing window.
