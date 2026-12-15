"use client";

import { useId, useRef, useState } from "react";
import { Field, HONEYPOT, postRequest } from "@/components/form-parts";
import { TIMELINES, TIMELINE_LABELS } from "@/lib/report-requests/schema";

type LotKind = "builder_match" | "report_request";

type State =
  | { step: "closed" }
  | { step: "open"; kind: LotKind; errors: Record<string, string>; message?: string; sending?: boolean }
  | { step: "sent"; kind: LotKind; email: string };

const COPY: Record<LotKind, { title: string; lead: string; submit: string; sent: (email: string, address: string) => string }> = {
  builder_match: {
    title: "Get matched with a local builder",
    lead: "We send this lot’s pre-check to one or two Portland-area ADU builders who work on lots like yours. They contact you to talk through options and pricing.",
    submit: "Send to builders",
    sent: (email, address) => `We’ll email ${email} when a builder has looked at ${address}.`,
  },
  report_request: {
    title: "Get the full report",
    lead: "A person on our team reviews your lot, checks the rules that matter most, and sends you a written report you can bring to the city.",
    submit: "Send request",
    sent: (email, address) => `We’ll email ${email} about the full report for ${address}.`,
  },
};

/** Homeowner call to action on the lot page. Primary: builder match. Secondary: full report. */
export default function ReportRequestForm({
  lotId,
  address,
  allowOrder = true,
}: {
  lotId: string;
  address: string;
  allowOrder?: boolean;
}) {
  const id = useId();
  const [state, setState] = useState<State>({ step: "closed" });
  const emailRef = useRef<HTMLInputElement>(null);

  const open = (kind: LotKind) => {
    setState({ step: "open", kind, errors: {} });
    requestAnimationFrame(() => emailRef.current?.focus());
  };

  const onSubmit = async (e: React.FormEvent<HTMLFormElement>, kind: LotKind) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const email = String(form.get("email") ?? "");
    setState({ step: "open", kind, errors: {}, sending: true });
    const res = await postRequest({
      kind,
      lot_id: lotId,
      address,
      email,
      phone: String(form.get("phone") ?? ""),
      timeline: String(form.get("timeline") ?? ""),
      builder_consent: form.get("builder_consent") === "on",
      website: String(form.get("website") ?? ""),
    });
    if (res.ok) return setState({ step: "sent", kind, email });
    setState({ step: "open", kind, errors: res.fieldErrors, message: res.message });
    if (res.fieldErrors.email) emailRef.current?.focus();
  };

  const kind = state.step === "closed" ? "builder_match" : state.kind;
  const copy = COPY[kind];

  return (
    <section className="report-cta" id="get-report" aria-labelledby={`${id}-title`}>
      <div>
        <h2 id={`${id}-title`}>{copy.title}</h2>
      </div>
      <div>
        <p>{copy.lead}</p>

        {state.step === "closed" && (
          <div className="cta-row">
            <button type="button" className="btn" onClick={() => open("builder_match")}>
              Get matched with a local builder
            </button>
            {allowOrder && (
              <button type="button" className="btn secondary" onClick={() => open("report_request")}>
                Get the full report
              </button>
            )}
          </div>
        )}

        {state.step === "sent" && (
          <div className="success" role="status">
            <h3>{state.kind === "builder_match" ? "Sent to builders" : "Request sent"}</h3>
            <p>{COPY[state.kind].sent(state.email, address)}</p>
          </div>
        )}

        {state.step === "open" && (
          <form className="report-form" onSubmit={(e) => onSubmit(e, state.kind)} noValidate aria-describedby={`${id}-status`}>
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
            <div className="field consent">
              {/* FR-X5: unticked by default; without it the request is stored as "no builder contact". */}
              <input id={`${id}-consent`} name="builder_consent" type="checkbox" defaultChecked={false} />
              <label htmlFor={`${id}-consent`}>
                Yes, you may send my email, phone and this address to one or two local ADU builders (and, if I ask,
                lenders) so they can contact me. Without this box ticked we will not share my details with anyone.
              </label>
            </div>
            {HONEYPOT}
            <p id={`${id}-status`} className="field-error" role="alert">
              {state.message ?? ""}
            </p>
            <div className="cta-row">
              <button type="submit" className="btn" disabled={state.sending}>
                {state.sending ? "Sending…" : copy.submit}
              </button>
              <button type="button" className="btn secondary" onClick={() => setState({ step: "closed" })}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </div>
    </section>
  );
}
