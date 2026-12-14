"use client";

import { useId, useRef, useState } from "react";
import { TIMELINES, TIMELINE_LABELS } from "@/lib/report-requests/schema";

type State =
  | { kind: "closed" }
  | { kind: "open"; errors: Record<string, string>; message?: string; sending?: boolean }
  | { kind: "sent"; email: string };

export default function ReportRequestForm({ lotId, address }: { lotId: string; address: string }) {
  const id = useId();
  const [state, setState] = useState<State>({ kind: "closed" });
  const emailRef = useRef<HTMLInputElement>(null);

  const open = () => {
    setState({ kind: "open", errors: {} });
    // Move focus into the form once it renders.
    requestAnimationFrame(() => emailRef.current?.focus());
  };

  const onSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const body = {
      lot_id: lotId,
      address,
      email: String(form.get("email") ?? ""),
      phone: String(form.get("phone") ?? ""),
      timeline: String(form.get("timeline") ?? ""),
      website: String(form.get("website") ?? ""),
    };
    setState({ kind: "open", errors: {}, sending: true });
    try {
      const res = await fetch("/api/report-requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = (await res.json().catch(() => ({}))) as { error?: string; fieldErrors?: Record<string, string> };
      if (res.ok) {
        setState({ kind: "sent", email: body.email });
        return;
      }
      setState({ kind: "open", errors: data.fieldErrors ?? {}, message: data.error ?? "Your request was not sent." });
      if (data.fieldErrors?.email) emailRef.current?.focus();
    } catch {
      setState({ kind: "open", errors: {}, message: "Your request was not sent. Check your connection and try again." });
    }
  };

  return (
    <section className="report-cta" aria-labelledby={`${id}-title`}>
      <div>
        <h2 id={`${id}-title`}>Get the full report</h2>
      </div>
      <div>
        <p>
          A person on our team reviews your lot, checks the rules that matter most, and sends you a written report you
          can bring to the city.
        </p>

        {state.kind === "closed" && (
          <button type="button" className="btn" onClick={open}>
            Get the full report
          </button>
        )}

        {state.kind === "sent" && (
          <div className="success" role="status">
            <h3>Request sent</h3>
            <p>We’ll email {state.email} about the full report for {address}.</p>
          </div>
        )}

        {state.kind === "open" && (
          <form className="report-form" onSubmit={onSubmit} noValidate aria-describedby={`${id}-status`}>
            <Field id={`${id}-email`} label="Email" error={state.errors.email}>
              <input
                ref={emailRef}
                id={`${id}-email`}
                name="email"
                type="email"
                autoComplete="email"
                required
                aria-invalid={Boolean(state.errors.email)}
                aria-describedby={state.errors.email ? `${id}-email-error` : undefined}
              />
            </Field>
            <Field id={`${id}-phone`} label="Phone (optional)" hint="Only if you’d like a call." error={state.errors.phone}>
              <input
                id={`${id}-phone`}
                name="phone"
                type="tel"
                autoComplete="tel"
                aria-invalid={Boolean(state.errors.phone)}
                aria-describedby={`${id}-phone-hint${state.errors.phone ? ` ${id}-phone-error` : ""}`}
              />
            </Field>
            <Field id={`${id}-timeline`} label="When are you thinking of building? (optional)" error={state.errors.timeline}>
              <select id={`${id}-timeline`} name="timeline" defaultValue="">
                <option value="">Choose one</option>
                {TIMELINES.map((t) => (
                  <option key={t} value={t}>
                    {TIMELINE_LABELS[t]}
                  </option>
                ))}
              </select>
            </Field>
            {/* Honeypot for bots; hidden from people and assistive tech. */}
            <div aria-hidden="true" style={{ position: "absolute", left: "-10000px" }}>
              <label>
                Website <input name="website" tabIndex={-1} autoComplete="off" />
              </label>
            </div>
            <p id={`${id}-status`} className="field-error" role="alert">
              {state.message ?? ""}
            </p>
            <button type="submit" className="btn" disabled={state.sending}>
              {state.sending ? "Sending request…" : "Send request"}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}

function Field({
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
  children: React.ReactNode;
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
