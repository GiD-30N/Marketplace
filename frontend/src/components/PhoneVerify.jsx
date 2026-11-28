// A phone number box that proves the number is theirs:
//   [0803 123 4567] [Send code]  ->  [6-digit code] [Verify]  ->  ✓ Verified
//
// onVerified(phone) is called with the tidy number (08031234567) once the
// code matches, or with null if they change the number afterwards.
import { useEffect, useState } from "react";
import { formErrors, sendPhoneCode, verifyPhoneCode } from "../api.js";

export default function PhoneVerify({ phone, onPhone, verifiedPhone, onVerified, error }) {
  const [sentTo, setSentTo] = useState(null); // number the code went to
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [wait, setWait] = useState(0); // seconds before "Send again" works

  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  const digits = (text) => text.replace(/\D/g, "");
  const verified = verifiedPhone && digits(verifiedPhone).endsWith(digits(phone).slice(-10)) && digits(phone).length >= 10;

  async function send() {
    setBusy(true);
    setMessage(null);
    try {
      const result = await sendPhoneCode(phone);
      setSentTo(result.phone);
      setDevCode(result.dev_code ?? null);
      setCode("");
      setWait(60);
    } catch (err) {
      const errs = formErrors(err);
      setMessage(errs.phone ?? errs.form);
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    setBusy(true);
    setMessage(null);
    try {
      const result = await verifyPhoneCode(sentTo, code);
      onVerified(result.phone);
      setSentTo(null);
      setDevCode(null);
    } catch (err) {
      const errs = formErrors(err);
      setMessage(errs.code ?? errs.form);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="field">
      <span className="field-label">Phone number</span>
      <div className="inline-row">
        <input
          type="tel"
          inputMode="tel"
          value={phone}
          placeholder="0803 123 4567"
          autoComplete="tel"
          onChange={(e) => {
            onPhone(e.target.value);
            if (verifiedPhone) onVerified(null); // a new number needs a new check
            setSentTo(null);
          }}
          aria-describedby="phone-help"
        />
        {verified ? (
          <span className="verified-badge">✓ Verified</span>
        ) : (
          <button
            type="button"
            className="button small secondary"
            onClick={send}
            disabled={busy || digits(phone).length < 10 || wait > 0}
          >
            {wait > 0 ? `Send again in ${wait}s` : sentTo ? "Send again" : "Send code"}
          </button>
        )}
      </div>

      {sentTo && !verified && (
        <>
          <p className="field-hint">We texted a 6-digit code to {sentTo}. It works for 10 minutes.</p>
          {devCode && (
            <p className="dev-note">
              Development mode, no real SMS sent. Your code is <strong>{devCode}</strong>.
            </p>
          )}
          <div className="inline-row">
            <input
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              inputMode="numeric"
              autoComplete="one-time-code"
              placeholder="6-digit code"
              aria-label="Code from the text message"
              className="code-input"
            />
            <button type="button" className="button small" onClick={verify} disabled={busy || code.length !== 6}>
              Verify
            </button>
          </div>
        </>
      )}

      {(message || error) && <span className="field-error" role="alert">{message || error}</span>}
      <span id="phone-help" className="field-hint">
        Buyers and our team use this to reach you. We check it's yours with a text message.
      </span>
    </div>
  );
}
