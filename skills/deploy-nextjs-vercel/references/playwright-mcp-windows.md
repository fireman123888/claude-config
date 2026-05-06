# Playwright MCP on Windows — Install & Debug Workflow

Playwright MCP gives Claude Code browser-automation tools so you can
test UI flows end-to-end (navigate, click, fill forms, take
screenshots, capture console + network). Critical for debugging:
"button doesn't respond after click", "form submits but nothing
happens", "is this page even rendering?", etc.

## Install on Windows (the working way)

The tempting `claude mcp add playwright -- npx -y @playwright/mcp@latest`
command **fails on Windows** because the npx wrapper's stdio handshake
with the MCP transport times out. You'll see:

```
playwright: npx -y @playwright/mcp@latest - ✗ Failed to connect
```

**The reliable install path**:

```bash
# 1. Install globally so we have a stable binary path
npm install -g @playwright/mcp

# 2. Find the binary
where playwright-mcp
# → C:\Users\<you>\AppData\Roaming\npm\playwright-mcp.cmd

# 3. Register MCP at USER scope (not project) so it's available everywhere
claude mcp remove playwright   # if previously added with bad config
claude mcp add --scope user playwright -- C:/Users/<you>/AppData/Roaming/npm/playwright-mcp.cmd

# 4. Verify
claude mcp list
# → playwright: <path> - ✓ Connected
```

`--scope user` is critical — without it, the MCP only loads when
Claude Code is started inside one specific project.

## After install: restart Claude Code

MCP tools are registered at session start, not dynamically. **Restart
the Claude Code session** before the playwright tools become available.

## First-use browser download

Playwright MCP downloads Chromium (~150 MB) to
`C:\Users\<you>\AppData\Local\ms-playwright\` on first tool call.
First navigation takes 1–2 minutes; subsequent calls are instant.

If you want to pre-download:
```bash
# This is finicky — the standalone playwright npx complains about
# missing @playwright/test in your project. Easiest is to just let
# Playwright MCP download on first use.
```

## Loading the tools after restart

Playwright MCP tools appear as **deferred tools** — they show up by
name in system reminders but their schemas aren't loaded. Use
`ToolSearch` to load schemas before calling:

```
ToolSearch(query="select:mcp__playwright__browser_navigate,mcp__playwright__browser_snapshot,mcp__playwright__browser_fill_form,mcp__playwright__browser_click,mcp__playwright__browser_take_screenshot,mcp__playwright__browser_console_messages,mcp__playwright__browser_network_requests,mcp__playwright__browser_close")
```

Core tools to load for most debugging:
- `browser_navigate(url)` — open page
- `browser_snapshot()` — accessibility tree (better than screenshot
  for actions; gives `[ref=e34]`-style refs)
- `browser_fill_form([{target, name, type, value, element}])` —
  fill multiple fields at once
- `browser_click({target, element})` — click by ref or selector
- `browser_take_screenshot({type: 'png'|'jpeg'})` — visual
- `browser_console_messages({level: 'error'|'warning'|'info'})` —
  catch JS errors
- `browser_network_requests({static: false, filter?: regex})` — see
  API calls
- `browser_close()` — cleanup

## Standard debug workflow

1. **navigate** to suspected page
2. **snapshot** to see accessibility tree — the `[ref=eXX]` IDs are
   what you pass to click/fill targets
3. **fill_form** + **click** to drive the flow
4. **snapshot** again to see result
5. **network_requests** with filter to verify the API call fired and
   what status it returned
6. **console_messages** if something silently broke
7. **close** when done

## When playwright is overkill (use curl instead)

For pure API-shape verification (does the endpoint exist? does it
return 200?), `curl` is faster:

```bash
curl -sI -o /dev/null -w "status: %{http_code}\n" https://mires.top/admin/claims
curl -s -X POST https://mires.top/api/auth/request-password-reset \
  -H "Content-Type: application/json" \
  -d '{"email":"...","redirectTo":"/reset-password"}' | head -c 300
```

Use playwright when the issue involves:
- JS execution / hydration
- Cookie / session state across redirects
- Form interactions (especially when `disabled` or validation hides
  the real error)
- Visual rendering ("the button is gray, why doesn't it react?")

## Driving auth flows without knowing user passwords

If you need to test as a specific user but don't know their password,
use the magic-link route + scrape the URL from Resend's API:

```bash
# 1. Trigger magic link via UI or API
curl -X POST https://mires.top/api/auth/sign-in/magic-link \
  -H "Content-Type: application/json" \
  -d '{"email":"target@example.com","callbackURL":"/"}'

# 2. Fetch the email body from Resend
RK=$RESEND_API_KEY
EID=$(curl -s "https://api.resend.com/emails?limit=1" -H "Authorization: Bearer $RK" \
  | python -c "import json,sys; print(json.load(sys.stdin)['data'][0]['id'])")
curl -s "https://api.resend.com/emails/$EID" -H "Authorization: Bearer $RK" \
  | python -c "import json,sys,re; html=json.load(sys.stdin)['html']; m=re.search(r'href=\"(https://[^\"]+)\"', html); print(m.group(1))"

# 3. Navigate to the magic-link URL with playwright → logged in
```

Don't request the user's password — use this pattern instead.

## Known issue: stdio handshake on Windows

The reason `npx -y @playwright/mcp@latest` fails as a stdio MCP
command on Windows is that npx's first-run output (downloading the
package, etc.) interferes with the JSON-RPC handshake on stdin/stdout.

The global-install workaround sidesteps npx entirely. If you ever
have the same issue with another MCP server, try the same pattern:

```bash
npm install -g <mcp-package>
where <binary-name>
claude mcp add --scope user <name> -- <full-binary-path>
```
