# Browser-Side AI Tools (No Server, No API Key)

Two libraries that fill the gaps Pollinations can't:

| Tool | Library | Bundle cost | Quality |
|---|---|---|---|
| Smart crop / detection | `smartcrop` | ~20KB JS, no model | Heuristic (edge + skin tone), good enough for most photos |
| Background removal | `@imgly/background-removal` | ~5MB WASM model | Real ML, comparable to remove.bg |

Both run **entirely in the browser** — image never uploads, no server cost,
no API quota, no CORS, perfect privacy story.

## Pattern: lazy import to keep first paint fast

```tsx
const handleProcess = async () => {
  setProcessing(true);
  try {
    // Import only when the user clicks the button
    const { removeBackground } = await import("@imgly/background-removal");
    const blob = await removeBackground(file, {
      progress: (key, current, total) => {
        if (total > 0) setProgress(Math.round((current / total) * 100));
      },
    });
    setResultUrl(URL.createObjectURL(blob));
  } finally {
    setProcessing(false);
  }
};
```

The `await import("...")` line is the magic — Next.js code-splits this into a
separate chunk that only downloads when this code path runs. Without it, every
visit to ANY page on the site would have to download 5MB of WASM.

## Pattern: smartcrop with multiple ratios at once

```tsx
const cropAll = async () => {
  const smartcrop = (await import("smartcrop")).default;
  const RATIOS = [
    { id: "1x1",  w: 1080, h: 1080 },
    { id: "9x16", w: 1080, h: 1920 },
    { id: "16x9", w: 1920, h: 1080 },
    { id: "4x5",  w: 1080, h: 1350 },
  ];

  const out = [];
  for (const r of RATIOS) {
    const result = await smartcrop.crop(originalImg, { width: r.w, height: r.h });
    const c = result.topCrop;
    const canvas = document.createElement("canvas");
    canvas.width = r.w;
    canvas.height = r.h;
    const ctx = canvas.getContext("2d")!;
    ctx.drawImage(originalImg, c.x, c.y, c.width, c.height, 0, 0, r.w, r.h);
    out.push({ ratioId: r.id, dataUrl: canvas.toDataURL("image/jpeg", 0.92) });
  }
  setResults(out);
};
```

`smartcrop.crop` takes an `HTMLImageElement` (already loaded) and returns
`{ topCrop: { x, y, width, height } }` in source-image pixel space. Then draw
to a target canvas at the desired output size.

## File upload UX checklist

For both `/erase` and `/crop` pages, the same UX pattern works:

```tsx
const [originalUrl, setOriginalUrl] = useState<string | null>(null);
const [originalFile, setOriginalFile] = useState<File | null>(null);
const [dragOver, setDragOver] = useState(false);
const fileRef = useRef<HTMLInputElement>(null);

const loadFile = (file: File) => {
  if (!file.type.startsWith("image/")) { setError("not an image"); return; }
  if (file.size > 15 * 1024 * 1024) { setError("over 15MB"); return; }
  setOriginalFile(file);
  if (originalUrl) URL.revokeObjectURL(originalUrl);
  setOriginalUrl(URL.createObjectURL(file));
};

return (
  <button
    onClick={() => fileRef.current?.click()}
    onDrop={e => { e.preventDefault(); setDragOver(false); const f = e.dataTransfer.files?.[0]; if (f) loadFile(f); }}
    onDragOver={e => { e.preventDefault(); setDragOver(true); }}
    onDragLeave={() => setDragOver(false)}
    className={cn("border-2 border-dashed", dragOver && "border-primary bg-primary/5")}
  >
    Click or drop
    <input ref={fileRef} type="file" accept="image/*" onChange={e => e.target.files?.[0] && loadFile(e.target.files[0])} className="hidden" />
  </button>
);
```

**Don't forget** `URL.revokeObjectURL` on cleanup — otherwise large images leak
memory across uploads.

## Showing transparent PNG correctly

For background-removal output, render against a checkerboard so users can see
the transparency:

```tsx
<div
  className="relative w-full aspect-square overflow-hidden rounded-lg"
  style={{
    backgroundImage:
      "linear-gradient(45deg, #2a2a2a 25%, transparent 25%), linear-gradient(-45deg, #2a2a2a 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #2a2a2a 75%), linear-gradient(-45deg, transparent 75%, #2a2a2a 75%)",
    backgroundSize: "20px 20px",
    backgroundPosition: "0 0, 0 10px, 10px -10px, 10px 0",
  }}
>
  <img src={resultUrl} alt="Result" />
</div>
```

## Limits

- **smartcrop.js** is heuristic only — no semantic understanding, no face
  detection (technically). For people-focused images you might want a face-aware
  alternative, but smartcrop's saliency edge detection works well enough.
- **@imgly/background-removal** uses a 12MB model loaded once and cached. First
  use is slow (download); subsequent use is fast.
- These are NOT a replacement for paid APIs in production-grade photo editing.
  For studio-quality results you still want remove.bg / Topaz / etc.
