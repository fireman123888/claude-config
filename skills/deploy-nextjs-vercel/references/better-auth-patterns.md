# better-auth Auth Flows for Chinese Indie Sites

Captures the full auth surface for mires.top: magic-link + email-password
coexisting, email verification, forgot/reset password, set-password for
magic-link users, admin gate.

All built on `better-auth@^1.x` with `drizzleAdapter` + `magicLink` plugin.

## Coexisting magic-link + email-password

```ts
// lib/auth.ts
export const auth = betterAuth({
  baseURL: process.env.NEXT_PUBLIC_BASE_URL || "https://mires.top",
  secret: process.env.BETTER_AUTH_SECRET || "fallback-only-for-build-time",
  database: drizzleAdapter(db, { provider: "pg" }),

  user: {
    additionalFields: {
      credits: { type: "number", required: false, defaultValue: 200 },
    },
  },

  emailAndPassword: {
    enabled: true,
    requireEmailVerification: true,
    autoSignIn: false,
    minPasswordLength: 8,
    sendResetPassword: async ({ user, url }) => {
      await resend.emails.send({
        from: process.env.EMAIL_FROM,
        to: user.email,
        subject: "重置你的 Mires 密码",
        html: `... button linking to ${url} ...`,
      });
    },
  },

  emailVerification: {
    sendOnSignUp: true,
    autoSignInAfterVerification: true,
    sendVerificationEmail: async ({ user, url }) => {
      await resend.emails.send({
        from: process.env.EMAIL_FROM,
        to: user.email,
        subject: "验证你的 Mires 邮箱",
        html: `... button linking to ${url} ...`,
      });
    },
  },

  plugins: [
    magicLink({
      sendMagicLink: async ({ email, url }) => {
        await resend.emails.send({ ... subject: "登录 Mires" ... });
      },
    }),
  ],
});
```

Both flows live side-by-side. Existing magic-link users keep working.
New users can pick either at /signup.

## Schema requirements (already in better-auth standard schema)

The `account` table needs `password text` (nullable). The `user` table
needs `emailVerified boolean default false`. If you used `better-auth`'s
standard generator these are already there — verify before adding the
config:

```bash
grep -A 15 "export const user " lib/db/schema.ts
# look for emailVerified
grep "password" lib/db/schema.ts
# look for account.password
```

If missing, run `npx drizzle-kit push` after editing schema.

## Endpoint naming gotchas (real bugs hit during build)

The better-auth React client (`createAuthClient` from `better-auth/react`)
**does NOT expose `forgetPassword` or `resetPassword` as named methods**
even when emailAndPassword is enabled server-side. Calling them throws
"is not a function".

Use **direct `fetch` to the API endpoints** instead. The endpoint names
are subtle — verified by grepping `node_modules/better-auth/dist/api/index.d.mts`:

| What | Endpoint | Body |
|---|---|---|
| Request password reset | `POST /api/auth/request-password-reset` | `{ email, redirectTo }` |
| Apply reset with token | `POST /api/auth/reset-password` | `{ newPassword, token }` |
| Sign up | `POST /api/auth/sign-up/email` (or `authClient.signUp.email`) | `{ email, password, name }` |
| Sign in | `POST /api/auth/sign-in/email` (or `authClient.signIn.email`) | `{ email, password }` |
| Magic link | `authClient.signIn.magicLink({ email, callbackURL })` | works as named |
| Verify magic link | `GET /api/auth/magic-link/verify?token=...&callbackURL=...` | (browser GET) |
| Verify email | `GET /api/auth/verify-email?token=...&callbackURL=...` | (browser GET) |
| Sign out | `POST /api/auth/sign-out` (or `authClient.signOut()`) | (no body) |

If you see a 404 for `/api/auth/forget-password`, that's the wrong name
— it's `request-password-reset`.

## Suspense wrapper for useSearchParams in App Router

Pages using `useSearchParams()` (e.g., `/signin?verified=1`,
`/reset-password?token=xxx`) must wrap the inner component in `<Suspense>`
or Next.js prerender will fail with:

```
useSearchParams() should be wrapped in a suspense boundary at page "/signin"
```

Pattern:

```tsx
"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";

export default function Page() {
  return (
    <Suspense>
      <PageInner />
    </Suspense>
  );
}

function PageInner() {
  const searchParams = useSearchParams();
  // ... rest of component
}
```

## Existing magic-link user wants to add password

Use better-auth's `setPassword` (server API only — works for accounts
without an existing password):

```ts
// app/api/account/set-password/route.ts
export async function POST(req) {
  const headers = await nextHeaders();
  const session = await auth.api.getSession({ headers });
  if (!session?.user) return NextResponse.json({ error: "login_required" }, { status: 401 });

  const { newPassword } = await req.json();
  if (!newPassword || newPassword.length < 8) {
    return NextResponse.json({ error: "password_too_short" }, { status: 400 });
  }

  try {
    await auth.api.setPassword({ body: { newPassword }, headers });
    return NextResponse.json({ ok: true });
  } catch (e) {
    return NextResponse.json({ error: e.message }, { status: 400 });
  }
}
```

`setPassword` fails if the account already has a password. For "change
password" use `auth.api.changePassword({ body: { currentPassword, newPassword }, headers })`
which requires the current one.

## "User already exists" handling in signup

When a user with an already-verified email submits /signup with a new
password, better-auth returns `USER_ALREADY_EXISTS`. Don't show the
generic error — route them to forgot-password:

```tsx
const { error } = await authClient.signUp.email({ email, password, name });
if (error) {
  const code = error.code || "";
  const msg = (error.message || "").toLowerCase();
  if (code === "USER_ALREADY_EXISTS" || msg.includes("already") || msg.includes("exists")) {
    setExistingUser(true); // shows panel with [Reset password] [Sign in] buttons
  } else {
    setError(error.message);
  }
}
```

This is the canonical fix for the "magic-link user can't switch to
password" UX trap.

## Admin gate via env var

```ts
// lib/admin.ts
export function isAdminEmail(email) {
  const list = (process.env.ADMIN_EMAILS || "")
    .split(",").map(s => s.trim().toLowerCase()).filter(Boolean);
  return list.includes((email || "").toLowerCase());
}

export async function requireAdminSession() {
  const session = await auth.api.getSession({ headers: await nextHeaders() });
  if (!session?.user || !isAdminEmail(session.user.email)) return null;
  return session;
}
```

`ADMIN_EMAILS` is comma-separated. Use case-insensitive matching.
Test by signing in as a non-admin user → /admin/* should redirect to
/signin.

## "I forgot my password" flow

`/forgot-password` page → POST `/api/auth/request-password-reset` →
better-auth fires `sendResetPassword` → user clicks email link →
lands on `/reset-password?token=xxx` → POST `/api/auth/reset-password`
with `{ newPassword, token }` → redirect to `/signin?reset=1` with
green confirmation banner.

The `redirectTo` field on the request endpoint controls where the
email link points (relative to baseURL).

## UX rules learned the hard way

1. **Never disable submit button based on field validity.** Disabled
   buttons feel broken — users don't know why nothing happens. Keep
   button enabled, validate on submit, show inline error.
2. **Show clear path for "you already have an account"** in signup —
   not a wall of "USER_ALREADY_EXISTS".
3. **Verify email cookie persists across `Suspense`** — `useSearchParams`
   inside Suspense doesn't lose cookies, but if you split the component
   wrong you might lose React state on suspension.
4. **For email verification UX**: better-auth `sendOnSignUp: true` only
   triggers if the user is genuinely new. For users who already have
   `emailVerified=true` (e.g., from prior magic-link), signup silently
   adds password without re-verifying — design your "your password is
   set" UX to handle this case OR just route them to forgot-password
   (which is what we do).
