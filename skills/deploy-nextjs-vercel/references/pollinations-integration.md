# Pollinations.AI Integration — Free, Key-less Image Gen

[Pollinations.AI](https://pollinations.ai) provides free, no-API-key, China-friendly image generation backed by Flux. ~20M images/month. Use it as a drop-in replacement for paid services (Replicate, Gemini direct, ComfyUI) when budget = 0.

## API basics

```
GET https://image.pollinations.ai/prompt/{url-encoded-prompt}?width=1024&height=1024&model=flux&nologo=true&private=true&seed=42
```

Returns: image bytes (image/jpeg, occasionally image/png).

Models: `flux` (Flux schnell, default, best quality), `turbo` (faster, lower quality).

## Limitations

- **No img2img / reference image support** — text-to-image only
- **No seed determinism guarantee** — same seed sometimes produces different output
- **Width/height rounded to multiples of 8** — clamp to [64, 2048]
- **Latency 5-30s** — free shared infrastructure, can be slow under load
- **Occasional 502/503** — retry with backoff

## TypeScript drop-in for Dreamifly-like projects

If the project has a Replicate/Gemini-direct image gen file (e.g., `src/utils/nanoBananaApi.ts`), replace it wholesale with this pattern:

```ts
// src/utils/nanoBananaApi.ts (or similar)

interface ImageGenParams {
  prompt: string
  width: number
  height: number
  negative_prompt?: string
  seed?: number
  images?: string[]  // ignored — Pollinations doesn't do img2img
}

const MAX_RETRIES = 3
const RETRY_DELAY_MS = 3000

function isRetryableError(error: unknown): boolean {
  if (error instanceof Error) {
    const msg = error.message.toLowerCase()
    if (msg.includes('timeout') || msg.includes('fetch failed') || msg.includes('econnreset')) return true
    if (msg.includes('502') || msg.includes('503') || msg.includes('504') || msg.includes('unavailable')) return true
    if (msg.includes('429')) return true
  }
  return false
}

function clampDim(n: number): number {
  if (!Number.isFinite(n) || n <= 0) return 1024
  return Math.max(64, Math.min(2048, Math.round(n / 8) * 8))
}

export async function generateImage(params: ImageGenParams): Promise<string> {
  const model = process.env.POLLINATIONS_FLUX_MODEL || 'flux'
  const baseUrl = (process.env.POLLINATIONS_BASE_URL || 'https://image.pollinations.ai').replace(/\/+$/, '')

  const width = clampDim(params.width)
  const height = clampDim(params.height)

  const url = new URL(`${baseUrl}/prompt/${encodeURIComponent(params.prompt)}`)
  url.searchParams.set('width', String(width))
  url.searchParams.set('height', String(height))
  url.searchParams.set('model', model)
  url.searchParams.set('nologo', 'true')
  url.searchParams.set('private', 'true')
  if (params.seed !== undefined) url.searchParams.set('seed', String(params.seed))
  if (params.negative_prompt) url.searchParams.set('negative', params.negative_prompt)

  let lastError: unknown
  for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
    try {
      const resp = await fetch(url, {
        method: 'GET',
        headers: { Accept: 'image/*' },
        signal: AbortSignal.timeout(120_000),
      })
      if (!resp.ok) {
        const text = await resp.text().catch(() => '')
        throw new Error(`Pollinations ${resp.status}: ${text.slice(0, 300)}`)
      }
      const contentType = resp.headers.get('content-type') || 'image/jpeg'
      if (!contentType.startsWith('image/')) {
        throw new Error(`Non-image response: ${contentType}`)
      }
      const arrayBuffer = await resp.arrayBuffer()
      if (arrayBuffer.byteLength < 1024) {
        throw new Error(`Suspiciously small response: ${arrayBuffer.byteLength} bytes`)
      }
      const base64 = Buffer.from(arrayBuffer).toString('base64')
      return `data:${contentType};base64,${base64}`
    } catch (error) {
      lastError = error
      if (attempt < MAX_RETRIES && isRetryableError(error)) {
        await new Promise(r => setTimeout(r, RETRY_DELAY_MS))
        continue
      }
      throw error
    }
  }
  throw lastError ?? new Error('Pollinations request failed')
}
```

## Patches needed elsewhere

When adopting Pollinations as the image backend, also update:

1. **Model env var map** in `src/utils/modelConfig.ts` and `src/app/api/models/route.ts`:
   ```ts
   "nano-banana-2": "POLLINATIONS_FLUX_MODEL"   // was "REPLICATE_API_TOKEN"
   ```

2. **Model config flags** in `src/utils/modelConfig.ts`:
   ```ts
   {
     id: "nano-banana-2",
     // ...
     use_i2i: false,        // was true; Pollinations doesn't support img2img
     maxImages: 0,          // was 3
     requiresLogin: false,  // was true; Pollinations is anonymous-friendly
   }
   ```

3. **`/api/generate` route** — set `maxDuration` since Pollinations can take 30s:
   ```ts
   export const maxDuration = 300  // Vercel Hobby max
   ```

4. **`.env`** add:
   ```env
   POLLINATIONS_FLUX_MODEL=flux
   ```

## Why this works in China

Pollinations is hosted in Berlin with Cloudflare in front. The Cloudflare edge has reasonable mainland China connectivity (better than direct AWS). Your Vercel function calls Pollinations from US-East (iad1), which is unaffected by China's network conditions — only the final Vercel response back to the user's browser hits the slow path.

## Alternatives if Pollinations is too slow

- **SiliconFlow** (`api.siliconflow.cn/v1`): ¥14 free credit, OpenAI-compatible. Has Flux and SD3.5 endpoints. Code change: switch HTTP method to POST and adapt response parsing.
- **Replicate** (paid trial credits): mature API, supports img2img. The original Dreamifly code already handled this — just keep the upstream `nanoBananaApi.ts` and provide `REPLICATE_API_TOKEN`.
- **Self-host ComfyUI** on RunPod / your own GPU: 0 cost if you have hardware.

## Current upstream reference implementation

The reference implementation lives at `C:\Users\23126\dreamifly\src\utils\nanoBananaApi.ts` (mires.top deployment). Pull from there if you need the exact working version.
