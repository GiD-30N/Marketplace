// /settings: the logged-in user's profile, saved delivery address and
// password, plus Log out. Each section saves on its own.
import { useEffect, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { changePassword, formErrors, getAreas, updateMe } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import Avatar from "../components/Avatar.jsx";
import { Field } from "./AuthPage.jsx";

// "Saved." for a few seconds after a section saves.
function useFlash() {
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (!message) return;
    const t = setTimeout(() => setMessage(""), 3000);
    return () => clearTimeout(t);
  }, [message]);
  return [message, setMessage];
}

function ProfileSection({ user, setUser }) {
  const [name, setName] = useState(user.name);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useFlash();

  async function save(e) {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      setUser(await updateMe({ name }));
      setSaved("Saved.");
    } catch (error) {
      setErrors(formErrors(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="settings-card" onSubmit={save} noValidate>
      <h2>Profile</h2>
      <div className="settings-profile">
        <Avatar user={user} size={64} />
        <p className="muted">
          {user.avatar_url
            ? "Your picture comes from your Google account."
            : "Sign in with Google to use your Google profile picture."}
        </p>
      </div>
      <Field label="Name" error={errors.name}>
        <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required />
      </Field>
      <Field label="Email" hint="Your email is how you log in, so it can't be changed here.">
        <input value={user.email} readOnly disabled />
      </Field>
      {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}
      <div className="settings-actions">
        <button className="button" disabled={saving || name.trim() === user.name}>
          {saving ? "Saving..." : "Save"}
        </button>
        {saved && <span className="settings-saved" role="status">✓ {saved}</span>}
      </div>
    </form>
  );
}

function DeliverySection({ user, setUser }) {
  const [areas, setAreas] = useState([]);
  const saved = user.delivery || {};
  const [form, setForm] = useState({
    delivery_name: saved.name || user.name,
    delivery_phone: saved.phone || "",
    delivery_area: saved.area || "",
    delivery_address: saved.address || "",
  });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useFlash();

  useEffect(() => {
    getAreas().then(setAreas).catch(() => {});
  }, []);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function save(e) {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      setUser(await updateMe(form));
      setDone("Saved. Checkout will fill this in for you.");
    } catch (error) {
      setErrors(formErrors(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="settings-card" onSubmit={save} noValidate>
      <h2>Delivery address</h2>
      <p className="muted">Used to fill in checkout. You can still change it for each order.</p>
      <Field label="Name for delivery" error={errors.delivery_name}>
        <input value={form.delivery_name} onChange={set("delivery_name")} autoComplete="name" />
      </Field>
      <Field label="Phone number" error={errors.delivery_phone} hint="Sellers call this number to deliver">
        <input
          type="tel"
          inputMode="tel"
          value={form.delivery_phone}
          onChange={set("delivery_phone")}
          autoComplete="tel"
          placeholder="0803 123 4567"
        />
      </Field>
      <Field label="Area" error={errors.delivery_area}>
        <select value={form.delivery_area} onChange={set("delivery_area")}>
          <option value="">Choose your area</option>
          {areas.map((a) => (
            <option key={`${a.name}-${a.state}`} value={a.name}>
              {a.name}, {a.state}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Address" error={errors.delivery_address} hint="House number, street, nearest landmark">
        <textarea
          value={form.delivery_address}
          onChange={set("delivery_address")}
          rows={2}
          autoComplete="street-address"
        />
      </Field>
      {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}
      <div className="settings-actions">
        <button className="button" disabled={saving}>{saving ? "Saving..." : "Save address"}</button>
        {done && <span className="settings-saved" role="status">✓ {done}</span>}
      </div>
    </form>
  );
}

function PasswordSection({ user, setUser }) {
  const setting = !user.has_password; // Google-only account: setting a first password
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useFlash();

  async function save(e) {
    e.preventDefault();
    if (next !== again) {
      setErrors({ again: "The two new passwords don't match." });
      return;
    }
    setSaving(true);
    setErrors({});
    try {
      setUser(await changePassword(setting ? "" : current, next));
      setCurrent("");
      setNext("");
      setAgain("");
      setSaved(setting ? "Password set. You can now also log in with your email." : "Password changed.");
    } catch (error) {
      setErrors(formErrors(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="settings-card" onSubmit={save} noValidate>
      <h2>{setting ? "Set a password" : "Change password"}</h2>
      {setting && (
        <p className="muted">
          You signed up with Google. Set a password to also log in with your email.
        </p>
      )}
      {!setting && (
        <Field label="Current password" error={errors.current_password}>
          <input
            type="password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            autoComplete="current-password"
            required
          />
        </Field>
      )}
      <Field label="New password" error={errors.new_password} hint="At least 8 characters. Not just numbers.">
        <input
          type="password"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          autoComplete="new-password"
          required
        />
      </Field>
      <Field label="New password again" error={errors.again}>
        <input
          type="password"
          value={again}
          onChange={(e) => setAgain(e.target.value)}
          autoComplete="new-password"
          required
        />
      </Field>
      {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}
      <div className="settings-actions">
        <button className="button" disabled={saving || !next || (!setting && !current)}>
          {saving ? "Saving..." : setting ? "Set password" : "Change password"}
        </button>
        {saved && <span className="settings-saved" role="status">✓ {saved}</span>}
      </div>
    </form>
  );
}

export default function SettingsPage() {
  const { user, ready, setUser, logOut } = useAuth();
  const navigate = useNavigate();

  if (!ready) return <p className="muted">Loading...</p>;
  if (!user) return <Navigate to="/login?next=/settings" replace />;

  return (
    <div className="settings-page">
      <h1>Settings</h1>
      <ProfileSection user={user} setUser={setUser} />
      <DeliverySection user={user} setUser={setUser} />
      <PasswordSection key={String(user.has_password)} user={user} setUser={setUser} />
      <div className="settings-card settings-logout">
        <div>
          <h2>Log out</h2>
          <p className="muted">Log out of {user.email} on this device.</p>
        </div>
        <button
          type="button"
          className="button secondary"
          onClick={async () => {
            await logOut();
            navigate("/");
          }}
        >
          Log out
        </button>
      </div>
    </div>
  );
}
