# Building Standalone Tool Pages on Pollinations

Pattern proven on mires.top: turn a generic image generator into a Raphael-style
tool box by making each "card" in /tools its own dedicated page that pre-bakes a
prompt template + UI specific to that use case. All pages share the same
`/api/generate-images` backend (Pollinations) so there's no extra infra.

## When this applies

User says things like:
- "AI 工具箱" / "tool box"
- "文字转图标" / "logo generator"
- "风格迁移" / "style transfer"
- "提示词优化" / "prompt optimizer"
- Wants more cards in a Raphael-clone tools page

## Key insight

A "tool" = home page restricted to ONE use case + smart prompt prefix/suffix:

| Tool page | What's special |
|---|---|
| `/optimizer` | Calls `/api/optimize-prompt` (Pollinations text endpoint), shows before→after, "use now" link |
| `/icon` | Calls `/api/generate-images` 4× in parallel; prepends "minimalist line icon, vector, white background, app icon style" |
| `/style` | Calls `/api/generate-images` 1×; user picks 1 of 12 art styles via chip selector; suffix = `, ${style.suffix}` |

Each page is a single-file `app/<name>/page.tsx` (~150-200 lines).

## Skeleton

```tsx
"use client";
import { useState } from "react";
import { Header } from "@/components/Header";
import { Spinner } from "@/components/ui/spinner";
import { useT } from "@/components/I18nProvider";

const STYLES = [
  { id: "watercolor", label: "水彩", suffix: "watercolor painting style, ..." },
  // ...
];

export default function Page() {
  const { t } = useT();
  const [input, setInput] = useState("");
  const [styleId, setStyleId] = useState(STYLES[0].id);
  const [result, setResult] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!input.trim() || loading) return;
    setLoading(true);
    const style = STYLES.find(s => s.id === styleId)!;
    const r = await fetch("/api/generate-images", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt: `${input.trim()}, ${style.suffix}`,
        provider: "replicate",
        modelId: "flux",
      }),
    });
    const d = await r.json();
    if (r.ok) setResult(d.image);
    setLoading(false);
  };

  return (
    <div className="min-h-screen bg-background py-6 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto">
        <Header />
        {/* Hero with chromatic glow */}
        {/* Input + style chips */}
        {/* Result with download button */}
      </div>
    </div>
  );
}
```

## Generating 4 variations in parallel (the /icon pattern)

For tools that benefit from showing multiple outputs at once, call all 4 provider
keys with different Pollinations model presets:

```ts
const providers = ["replicate", "vertex", "openai", "fireworks"] as const;
const models: Record<string, string> = {
  replicate: "flux",
  vertex: "flux-realism",
  openai: "flux-anime",
  fireworks: "turbo",
};
const promises = providers.map(p =>
  fetch("/api/generate-images", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      prompt: fullPrompt,
      provider: p,
      modelId: models[p],
    }),
  }).then(r => r.json()).then(d => d.image as string | undefined).catch(() => undefined)
);
const results = (await Promise.all(promises)).filter(Boolean) as string[];
```

This reuses the existing rate-limit / credit / concurrency middleware on
`/api/generate-images` for free.

## Hooking into /tools page

Update `MODEL_ENV_MAP` style array in `app/tools/page.tsx`:

```tsx
const TOOLS = [
  { icon: ImageIcon, key: "t1", href: "/",          available: true },
  { icon: Wand2,     key: "t2", href: "/editor",    available: false },
  { icon: Film,      key: "t3", href: "/video",     available: false },
  { icon: Eraser,    key: "t4", href: "/erase",     available: true },  // ← was false
  { icon: Layers,    key: "t5", href: "/",          available: false }, // points to home upscale btn
  { icon: Crop,      key: "t6", href: "/crop",      available: true },  // ← was false
  { icon: Type,      key: "t7", href: "/icon",      available: true },  // ← was false
  { icon: Palette,   key: "t8", href: "/style",     available: true },  // ← was false
  { icon: Sparkles,  key: "t9", href: "/optimizer", available: true },  // ← was false
];
```

## What can NOT be done with Pollinations alone

- **Image editing (img2img)** — Pollinations doesn't accept input images for Flux
- **Video generation** — no video endpoint
- **Background removal / inpainting** — needs separate model

For these, see `browser-side-tools.md` (browser-side ML) or accept "coming soon".
