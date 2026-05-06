# Vercel REST API — Env Vars + Domains + Deployments

The Vercel CLI has bugs around `NEXT_PUBLIC_*` env vars (always saves as `type: sensitive` with empty value, even with `--value` flag). Use the REST API directly.

## ⚠️ Critical: don't redeploy by `deploymentId` to apply env var changes

The endpoint `POST /v13/deployments` with body `{ deploymentId: "dpl_..." }`
**rebuilds from the source code of that specific old deployment**, not
from the latest git ref. If you triggered an env-var change and call
this with a stale deployment ID, you will **regress production** to
whatever code was in that older deployment.

This bit us during the mires.top buildout: `forgot-password` page
existed in `f24927e` but production was on `45a9304` (an earlier
deployment). When I "redeployed for env change" using the stale ID,
the site went back to `45a9304` and `/forgot-password` returned 404.

**Correct ways to deploy from latest git after env-var changes**:

```bash
# Option 1: deploy directly from the latest production deployment of
# the right commit (find it via the deployments-list API)
curl -X POST "https://api.vercel.com/v13/deployments" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"<project>","deploymentId":"<id-of-latest-good-commit>","target":"production"}'

# Option 2: push an empty commit to trigger Vercel's git auto-deploy
git commit --allow-empty -m "redeploy: pick up env var change" && git push

# Option 3 (if you have a deploy hook configured):
curl -X POST "https://api.vercel.com/v1/integrations/deploy/<hook-id>/<token>"
```

Always **verify after deploy** that production still has the routes you
expect:
```bash
curl -sI -o /dev/null -w "%{http_code}\n" https://<domain>/<critical-path>
```

Env vars are project-scoped and apply to ALL future builds — they don't
need a specific deployment to "pin" them. The only purpose of the
redeploy is to force a fresh build/cold-start with the new var values.

## Setup

```bash
# 1. Get the token from local CLI auth (after `vercel login`)
TOKEN=$(jq -r .token ~/AppData/Roaming/com.vercel.cli/Data/auth.json)
# Linux/Mac: ~/.local/share/com.vercel.cli/auth.json

# 2. Get project & team IDs (after `vercel link --project <name>`)
PROJECT_ID=$(jq -r .projectId .vercel/project.json)
TEAM_ID=$(jq -r .orgId .vercel/project.json)
```

All API endpoints below assume these vars are set.

## Env vars

### List all env vars
```bash
curl -s "https://api.vercel.com/v9/projects/$PROJECT_ID/env?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" | jq '.envs[] | {key, type, target, id}'
```

### Add a plain (non-sensitive) env var

Use POST with `type: "plain"` to avoid the sensitive-with-empty-value bug:

```bash
curl -X POST "https://api.vercel.com/v10/projects/$PROJECT_ID/env?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{
    "key": "NEXT_PUBLIC_BASE_URL",
    "value": "https://example.com",
    "type": "plain",
    "target": ["production", "preview"]
  }'
```

For dev environment too: add `"development"` to the target array.

### Update an existing env var (DELETE then POST)

PATCHing an existing var sometimes silently fails (especially type=sensitive). Always delete and recreate:

```bash
# Find the entry id
ID=$(curl -s "https://api.vercel.com/v9/projects/$PROJECT_ID/env?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" \
  | jq -r '.envs[] | select(.key=="NEXT_PUBLIC_BASE_URL") | .id')

# Delete
curl -X DELETE "https://api.vercel.com/v9/projects/$PROJECT_ID/env/$ID?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN"

# Re-create with new value (see "Add a plain env var" above)
```

### Bulk add from .env file

```bash
while IFS='=' read -r key value; do
  [[ -z "$key" || "$key" =~ ^# ]] && continue
  value="${value#\"}"; value="${value%\"}"  # strip quotes
  curl -s -X POST "https://api.vercel.com/v10/projects/$PROJECT_ID/env?teamId=$TEAM_ID" \
    -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -d "{\"key\":\"$key\",\"value\":\"$value\",\"type\":\"plain\",\"target\":[\"production\",\"preview\"]}" \
    > /dev/null
  echo "+ $key"
done < .env
```

## Domains

### Add a custom domain to a project
```bash
curl -X POST "https://api.vercel.com/v10/projects/$PROJECT_ID/domains?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "mires.top"}'

# Also add www subdomain
curl -X POST "https://api.vercel.com/v10/projects/$PROJECT_ID/domains?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "www.mires.top"}'
```

After this, configure DNS at the registrar. Vercel returns DNS records to add — for apex domain it's typically `A @ → 76.76.21.21`, for www it's `CNAME www → cname.vercel-dns.com`.

### Verify domain configuration
```bash
curl -s "https://api.vercel.com/v9/projects/$PROJECT_ID/domains/mires.top?teamId=$TEAM_ID" \
  -H "Authorization: Bearer $TOKEN" | jq
```

`verified: true` means Vercel sees ownership; SSL certificate is auto-issued by Let's Encrypt once DNS resolves.

## Deployments

### Trigger production deployment from local code
```bash
vercel deploy --prod --yes
```

Output includes the deployment URL. The `--prod` flag targets production env. **If the alias `<project>.vercel.app` doesn't auto-update, manually promote:**

```bash
vercel alias set mires-xxx-fireman123888s-projects.vercel.app mires.vercel.app
```

### List recent deployments
```bash
vercel ls
```

### Stream live function logs
```bash
vercel logs https://mires.vercel.app
# OR specific deployment URL
vercel logs https://mires-xxx-fireman123888s-projects.vercel.app
```

While streaming, hit the URL with curl from another terminal to provoke output. The actual stack traces appear here — the web UI hides them.

### Inspect a specific deployment
```bash
vercel inspect https://mires.vercel.app
```

Shows aliases, build duration, function bundles with sizes, regions.

## Auth token rotation

The token in `auth.json` is short-lived (~30 days) but auto-refreshes on `vercel` command use. If you see 401s from the API, run any `vercel` command (e.g., `vercel whoami`) and read the file again.

For long-running scripts, use a personal token from https://vercel.com/account/tokens (no expiry). Set `VERCEL_TOKEN` env var to use it implicitly.

## Common gotchas

- **`vercel api` CLI is mostly broken** — use plain `curl`
- **`PATCH` on sensitive type vars silently fails** — delete and re-create
- **Env var changes don't auto-redeploy** — must `vercel deploy --prod --yes` after
- **`NEXT_PUBLIC_*` env values are baked into client bundle at BUILD time** — changing them requires rebuild (redeploy), not just restart
- **Trailing whitespace in values** — copy-paste bug; the API accepts whitespace and Vercel doesn't trim. Always validate value before POST
