"use client";

import { useState } from "react";

/** Copies this lot page's link so a builder can send it to the homeowner. */
export default function ShareButton() {
  const [status, setStatus] = useState("");

  const copy = async () => {
    const url = window.location.href.split("#")[0];
    try {
      await navigator.clipboard.writeText(url);
      setStatus("Link copied. Paste it into an email or text to the homeowner.");
    } catch {
      // Clipboard can be blocked (http, permissions); show the link to copy by hand.
      setStatus(`Copy this link: ${url}`);
    }
  };

  return (
    <div className="share">
      <button type="button" className="btn secondary" onClick={copy}>
        Share with homeowner
      </button>
      <p className="plan-note" role="status">
        {status}
      </p>
    </div>
  );
}
