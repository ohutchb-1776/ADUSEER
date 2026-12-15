import type { ReactNode } from "react";

/** Honeypot for bots; hidden from people and assistive tech. */
export const HONEYPOT = (
  <div aria-hidden="true" style={{ position: "absolute", left: "-10000px" }}>
    <label>
      Website <input name="website" tabIndex={-1} autoComplete="off" />
    </label>
  </div>
);

export type PostResult = { ok: true } | { ok: false; fieldErrors: Record<string, string>; message: string };

/** POST to /api/report-requests (all lead kinds go through the same store). */
export async function postRequest(body: Record<string, string | boolean>): Promise<PostResult> {
  try {
    const res = await fetch("/api/report-requests", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (res.ok) return { ok: true };
    const data = (await res.json().catch(() => ({}))) as { error?: string; fieldErrors?: Record<string, string> };
    return { ok: false, fieldErrors: data.fieldErrors ?? {}, message: data.error ?? "Your request was not sent." };
  } catch {
    return { ok: false, fieldErrors: {}, message: "Your request was not sent. Check your connection and try again." };
  }
}

export function Field({
  id,
  label,
  hint,
  error,
  children,
}: {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  children: ReactNode;
}) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {hint && (
        <span className="hint" id={`${id}-hint`}>
          {hint}
        </span>
      )}
      {children}
      {error && (
        <p className="field-error" id={`${id}-error`}>
          {error}
        </p>
      )}
    </div>
  );
}
