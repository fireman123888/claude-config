# Spaceship DNS Automation via REST API

Spaceship has no official CLI but exposes a REST API at `https://spaceship.dev/api`.

## Setup

User generates API credentials at: **https://www.spaceship.com/application/api-manager/**
- Click **New API key**
- Permission: **DNS records: read + write** (minimum)
- Save BOTH the API Key and API Secret (secret only shown once)

```bash
SP_KEY="..."
SP_SEC="..."
DOMAIN="mires.top"
```

⚠️ **After deployment, delete the API key** at the same URL. Don't leave it lingering.

## API auth

Both headers must be set on every request:
```
X-Api-Key: <key>
X-Api-Secret: <secret>
```

## Common operations

### List current DNS records
```bash
curl -s "https://spaceship.dev/api/v1/dns/records/$DOMAIN?take=100&skip=0" \
  -H "X-Api-Key: $SP_KEY" -H "X-Api-Secret: $SP_SEC" | jq
```

### Get domain info (nameservers, status, expiry)
```bash
curl -s "https://spaceship.dev/api/v1/domains/$DOMAIN" \
  -H "X-Api-Key: $SP_KEY" -H "X-Api-Secret: $SP_SEC" | jq
```

Confirm `nameservers.provider` is `"basic"` (Spaceship's own DNS) — that's what you want for managing records via this API. If it's `"custom"` with external NS like Cloudflare's, you must change DNS at the actual NS provider, not Spaceship.

### Replace all records (PUT) — idempotent

PUT replaces the entire zone. Use with `force: true` to bypass the conflict checker.

```bash
cat > /tmp/dns.json <<'EOF'
{
  "force": true,
  "items": [
    {"type": "A", "name": "@", "address": "76.76.21.21", "ttl": 3600},
    {"type": "CNAME", "name": "www", "cname": "cname.vercel-dns.com", "ttl": 3600}
  ]
}
EOF

curl -X PUT "https://spaceship.dev/api/v1/dns/records/$DOMAIN" \
  -H "X-Api-Key: $SP_KEY" -H "X-Api-Secret: $SP_SEC" -H "Content-Type: application/json" \
  --data-binary @/tmp/dns.json
# Success: HTTP 204 (no content)
```

## Record type → field mapping

Different record types use different field names for the value:

| Type | Field name | Example |
|------|-----------|---------|
| A | `address` | `"address": "76.76.21.21"` |
| AAAA | `address` | `"address": "::1"` |
| CNAME | `cname` | `"cname": "target.example.com"` (no trailing dot) |
| MX | `exchange` + `preference` | `"exchange": "mail.example.com", "preference": 10` |
| TXT | `value` | `"value": "v=spf1 ..."` |
| NS | `nameserver` | |

Each item must also have `name` (use `"@"` for apex) and `ttl` (in seconds; 3600 = 1h is fine).

## Vercel-specific record sets

For Vercel custom domains:

```json
{
  "force": true,
  "items": [
    {"type": "A", "name": "@", "address": "76.76.21.21", "ttl": 3600},
    {"type": "CNAME", "name": "www", "cname": "cname.vercel-dns.com", "ttl": 3600}
  ]
}
```

If the project also uses Cloudflare in front:
```json
{
  "force": true,
  "items": [
    {"type": "CNAME", "name": "@", "cname": "your-zone.cloudflare.com", "ttl": 3600},
    {"type": "CNAME", "name": "www", "cname": "your-zone.cloudflare.com", "ttl": 3600}
  ]
}
```

(Apex CNAME is technically non-standard but works on most modern DNS providers including Spaceship.)

## Verify DNS propagation

**Don't trust local `nslookup`** — proxies/VPNs (Clash, V2Ray, WARP) often hijack DNS and return cached/wrong results. Use DoH (DNS over HTTPS) directly:

```bash
# Cloudflare's public resolver
curl -s "https://1.1.1.1/dns-query?name=$DOMAIN&type=A" -H "Accept: application/dns-json" | jq '.Answer'

# Google's
curl -s "https://dns.google/resolve?name=$DOMAIN&type=A" | jq '.Answer'
```

Expected output for a working A record:
```json
[
  {"name": "mires.top", "type": 1, "TTL": 3600, "data": "76.76.21.21"}
]
```

DNS typically propagates within 5 minutes via DoH; up to 24h for stubborn ISP caches but Vercel only needs DoH-level resolution to validate ownership.

## End-to-end smoke test after DNS is live

```bash
# 1. SSL cert auto-issued by Let's Encrypt within minutes after DNS resolves
curl -sI "https://$DOMAIN" --max-time 30 | head -5

# 2. Should return 200 once site is live (will be 526/525 during cert provisioning)
curl -sL -o /dev/null -w "%{http_code}\n" "https://$DOMAIN"

# 3. API smoke test
curl -s "https://$DOMAIN/api/time" --max-time 10
```

If `https://` shows SSL errors for >5 minutes after DNS is confirmed, check Vercel project Domains tab — there's usually a status indicator showing what's missing.
