// /help: Help & support. Common questions, ways to contact us, a form to
// report a case (logged in), and the user's cases with our replies.
// The support team answers cases in the admin panel (accounts/admin.py).
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { createSupportCase, formErrors, getMyOrders, getSupportCases } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import {
  AUTO_RELEASE_DAYS, REPLY_WORKING_DAYS, SUPPORT_EMAIL,
} from "../policies/buyerProtection.js";
import { Field } from "./AuthPage.jsx";

// Optional: a WhatsApp number for "Chat with us", in international format
// without "+", e.g. 2348031234567 (VITE_SUPPORT_WHATSAPP in .env.local).
const WHATSAPP = (import.meta.env.VITE_SUPPORT_WHATSAPP || "").replace(/\D/g, "");

const TOPICS = [
  { value: "order", label: "An order" },
  { value: "payment", label: "A payment or refund" },
  { value: "account", label: "My account" },
  { value: "selling", label: "Selling on Marketplace" },
  { value: "other", label: "Something else" },
];

// Answers match how the site works (see policies/buyerProtection.js).
const FAQS = [
  {
    q: "How do I pay?",
    a: "At checkout you pay on Paystack's secure page, by card, bank transfer or USSD. We never see your card details.",
  },
  {
    q: "When does the seller get my money?",
    a: `We hold it until you've received your order: when you give the seller your delivery code, tap "I've received it", or ${AUTO_RELEASE_DAYS} days after the order was sent if you haven't reported a problem.`,
  },
  {
    q: "What is my delivery code?",
    a: "A 6-digit code on your orders page. Give it to the seller or rider only once the order is in your hands and you've checked it. Never read it out over the phone.",
  },
  {
    q: "Something is wrong with my order",
    a: "Before you confirm delivery, open My orders and tap \"Report a problem\" on that order. The seller's payment is paused while we look into it.",
  },
  {
    q: "How do I become a seller?",
    a: "Choose \"Become a seller\" in your account menu and fill in the application. A person reviews it, and approval opens your store.",
  },
  {
    q: "How do I change my password or delivery address?",
    a: "Open Settings from your account menu. If you signed up with Google, you can set a password there too.",
  },
];

const formatDate = (iso) =>
  new Date(iso).toLocaleDateString("en-NG", { day: "numeric", month: "short", year: "numeric" });

function ReportCase({ onSent }) {
  const [orders, setOrders] = useState([]);
  const [form, setForm] = useState({ topic: "order", order: "", message: "" });
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    getMyOrders().then(setOrders).catch(() => {});
  }, []);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function send(e) {
    e.preventDefault();
    setSending(true);
    setErrors({});
    try {
      const data = { topic: form.topic, message: form.message };
      if (form.topic === "order" && form.order) data.order = Number(form.order);
      await createSupportCase(data);
      setForm({ topic: "order", order: "", message: "" });
      setSent(true);
      onSent();
    } catch (error) {
      setErrors(formErrors(error));
    } finally {
      setSending(false);
    }
  }

  return (
    <form className="settings-card" onSubmit={send} noValidate>
      <h2>Report a case</h2>
      <p className="muted">
        Tell us what happened and we'll reply here within {REPLY_WORKING_DAYS} working days.
      </p>
      <Field label="What is it about?" error={errors.topic}>
        <select value={form.topic} onChange={set("topic")}>
          {TOPICS.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
      </Field>
      {form.topic === "order" && (
        <Field label="Which order? (optional)" error={errors.order}>
          <select value={form.order} onChange={set("order")}>
            <option value="">Not about one order</option>
            {orders.map((o) => (
              <option key={o.id} value={o.id}>
                #{o.id} · {o.store_name} · {formatDate(o.created_at)}
              </option>
            ))}
          </select>
        </Field>
      )}
      <Field label="Message" error={errors.message}>
        <textarea
          value={form.message}
          onChange={set("message")}
          rows={4}
          maxLength={2000}
          placeholder="What happened, and what would you like us to do?"
        />
      </Field>
      {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}
      <div className="settings-actions">
        <button className="button" disabled={sending || form.message.trim().length < 10}>
          {sending ? "Sending..." : "Send"}
        </button>
        {sent && <span className="settings-saved" role="status">✓ Sent. We'll reply below.</span>}
      </div>
    </form>
  );
}

function MyCases({ cases }) {
  if (cases.length === 0) return null;
  return (
    <section className="settings-card">
      <h2>Your cases</h2>
      <ul className="case-list">
        {cases.map((c) => (
          <li key={c.id} className="case">
            <div className="case-head">
              <strong>#{c.id} · {c.topic_label}</strong>
              <span className={`case-status ${c.status}`}>{c.status_label}</span>
            </div>
            <p className="muted case-date">
              {formatDate(c.created_at)}
              {c.order && ` · Order #${c.order}`}
            </p>
            <p className="case-message">{c.message}</p>
            {c.reply && (
              <div className="case-reply">
                <p className="case-reply-label">Our reply</p>
                <p>{c.reply}</p>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function HelpPage() {
  const { user } = useAuth();
  const [cases, setCases] = useState([]);

  const loadCases = () => {
    getSupportCases().then(setCases).catch(() => {});
  };
  useEffect(() => {
    if (user) loadCases();
    else setCases([]);
  }, [user]);

  return (
    <div className="settings-page">
      <h1>Help & support</h1>

      <section className="settings-card">
        <h2>Common questions</h2>
        <div className="faq">
          {FAQS.map((f) => (
            <details key={f.q}>
              <summary>{f.q}</summary>
              <p>{f.a}</p>
            </details>
          ))}
        </div>
        <p className="muted">
          More in <Link to="/buyer-protection">Buyer Protection</Link>.
        </p>
      </section>

      {(WHATSAPP || SUPPORT_EMAIL) && (
        <section className="settings-card">
          <h2>Contact us</h2>
          <div className="contact-options">
            {WHATSAPP && (
              <a className="button" href={`https://wa.me/${WHATSAPP}`} target="_blank" rel="noreferrer">
                Chat with us on WhatsApp
              </a>
            )}
            {SUPPORT_EMAIL && (
              <a className={WHATSAPP ? "button secondary" : "button"} href={`mailto:${SUPPORT_EMAIL}`}>
                Email {SUPPORT_EMAIL}
              </a>
            )}
          </div>
        </section>
      )}

      {user ? (
        <>
          <ReportCase onSent={loadCases} />
          <MyCases cases={cases} />
        </>
      ) : (
        <section className="settings-card">
          <h2>Report a case</h2>
          <p className="muted">
            <Link to="/login?next=/help">Log in</Link> to report a case and see our replies.
          </p>
        </section>
      )}
    </div>
  );
}
