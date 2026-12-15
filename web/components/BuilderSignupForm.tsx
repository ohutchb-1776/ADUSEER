"use client";

import { useId, useRef, useState } from "react";
import { Field, HONEYPOT, postRequest } from "@/components/form-parts";
import { BUILDER_TYPES, BUILDER_TYPE_LABELS } from "@/lib/report-requests/schema";

type State = { errors: Record<string, string>; message?: string; sending?: boolean; sentTo?: string };

/** "Start a free trial": saved as kind "builder_signup" through the report-request store. */
export default function BuilderSignupForm() {
  const id = useId();
  const [state, setState] = useState<State>({ errors: {} });
  const firstRef = useRef<HTMLInputElement>(null);

  const onSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const get = (k: string) => String(f.get(k) ?? "");
    setState({ errors: {}, sending: true });
    const res = await postRequest({
      kind: "builder_signup",
      name: get("name"),
      company: get("company"),
      builder_type: get("builder_type"),
      email: get("email"),
      phone: get("phone"),
      website: get("website"),
    });
    if (res.ok) return setState({ errors: {}, sentTo: get("email") });
    setState({ errors: res.fieldErrors, message: res.message });
    firstRef.current?.focus();
  };

  if (state.sentTo) {
    return (
      <div className="success" role="status">
        <h3>Trial started</h3>
        <p>We’ll email {state.sentTo} within one business day to set up your 5 free pre-checks.</p>
      </div>
    );
  }

  const err = state.errors;
  const described = (name: string) => (err[name] ? `${id}-${name}-error` : undefined);
  return (
    <form className="report-form" onSubmit={onSubmit} noValidate aria-describedby={`${id}-status`}>
      <Field id={`${id}-name`} label="Your name" error={err.name}>
        <input ref={firstRef} id={`${id}-name`} name="name" autoComplete="name" required aria-invalid={Boolean(err.name)} aria-describedby={described("name")} />
      </Field>
      <Field id={`${id}-company`} label="Company" error={err.company}>
        <input id={`${id}-company`} name="company" autoComplete="organization" required aria-invalid={Boolean(err.company)} aria-describedby={described("company")} />
      </Field>
      <Field id={`${id}-builder_type`} label="What do you do? (optional)" error={err.builder_type}>
        <select id={`${id}-builder_type`} name="builder_type" defaultValue="">
          <option value="">Choose one</option>
          {BUILDER_TYPES.map((t) => (
            <option key={t} value={t}>
              {BUILDER_TYPE_LABELS[t]}
            </option>
          ))}
        </select>
      </Field>
      <Field id={`${id}-email`} label="Work email" error={err.email}>
        <input id={`${id}-email`} name="email" type="email" autoComplete="email" required aria-invalid={Boolean(err.email)} aria-describedby={described("email")} />
      </Field>
      <Field id={`${id}-phone`} label="Phone (optional)" error={err.phone}>
        <input id={`${id}-phone`} name="phone" type="tel" autoComplete="tel" aria-invalid={Boolean(err.phone)} aria-describedby={described("phone")} />
      </Field>
      {HONEYPOT}
      <p id={`${id}-status`} className="field-error" role="alert">
        {state.message ?? ""}
      </p>
      <button type="submit" className="btn" disabled={state.sending}>
        {state.sending ? "Starting…" : "Start my free trial"}
      </button>
    </form>
  );
}
