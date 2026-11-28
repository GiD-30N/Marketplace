// /sell: apply to become a seller.
//
// Not instant: the person fills in four steps, then a reviewer checks the
// application (admin panel) and approves or rejects it.
//   1. Business   2. Location   3. Identity (ID + live selfie)   4. Agreement
// Before applying, and after, this page shows where they're at:
//   in review / not approved (with the reason, and "apply again") / approved.
import { useEffect, useMemo, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import {
  applyToSell, formErrors, getAreas, getCategories, getMyApplication, getSellerTerms,
} from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import ExactLocation from "../components/ExactLocation.jsx";
import PhoneVerify from "../components/PhoneVerify.jsx";
import SelfieCamera from "../components/SelfieCamera.jsx";
import { preparePhoto } from "../photos.js";
import { Field } from "./AuthPage.jsx";

const STEPS = ["Business", "Location", "Identity", "Agreement"];

// Which step each field is on, to jump back to a problem the backend found.
const FIELD_STEP = {
  store_name: 0, description: 0, main_category: 0, business_type: 0, cac_number: 0,
  area: 1, street_address: 1, latitude: 1, longitude: 1,
  legal_name: 2, phone: 2, id_type: 2, id_number: 2, id_photo: 2, selfie: 2, selfie_challenge: 2,
  terms_version: 3, signature: 3, agree_terms: 3, is_adult: 3,
};

const ID_TYPES = [
  ["nin", "National ID (NIN slip or card)"],
  ["drivers_licence", "Driver's licence"],
  ["voters_card", "Voter's card"],
  ["passport", "International passport"],
];

const CHALLENGES = [
  "Hold up 1 finger next to your face",
  "Hold up 2 fingers next to your face",
  "Hold up 3 fingers next to your face",
  "Hold up 4 fingers next to your face",
  "Give a thumbs up next to your face",
  "Hold your open hand next to your face",
];

export default function SellPage() {
  const { user, ready } = useAuth();
  const [application, setApplication] = useState(undefined); // undefined = loading, null = none
  const [applyingAgain, setApplyingAgain] = useState(false);

  useEffect(() => {
    if (!user) return;
    getMyApplication()
      .then(setApplication)
      // 404 = never applied. Other errors: show the form; sending will say what's wrong.
      .catch(() => setApplication(null));
  }, [user]);

  if (!ready) return <p className="muted">Loading...</p>;
  if (!user) return <Navigate to="/login?next=/sell" replace />;

  if (user.store) {
    return (
      <StatusCard title="You're a seller" icon="✓">
        <p className="muted">Your store {user.store.name} is open.</p>
        <Link className="button" to="/dashboard">Go to your seller dashboard</Link>
      </StatusCard>
    );
  }
  if (application === undefined) return <p className="muted">Loading...</p>;

  if (application?.status === "pending") return <InReview application={application} />;

  if (application?.status === "rejected" && !applyingAgain) {
    return (
      <StatusCard title="Your application wasn't approved">
        <p className="muted">We reviewed your application for {application.store_name}.</p>
        {application.review_note && (
          <div className="review-note">
            <p className="delivery-title">What to fix</p>
            <p>{application.review_note}</p>
          </div>
        )}
        <button className="button" onClick={() => setApplyingAgain(true)}>Apply again</button>
      </StatusCard>
    );
  }

  return <ApplicationForm onSubmitted={setApplication} />;
}

function StatusCard({ title, icon, children }) {
  return (
    <div className="complete-card">
      {icon && <p className="complete-icon" aria-hidden="true">{icon}</p>}
      <h1>{title}</h1>
      {children}
    </div>
  );
}

function InReview({ application }) {
  return (
    <StatusCard title="Your application is being reviewed" icon="⏳">
      <p className="muted">
        Thanks for applying to sell as <strong>{application.store_name}</strong>. We check every seller
        to keep buyers safe. This usually takes up to 2 working days.
      </p>
      <p className="muted">
        Come back to this page to see the result. If we need anything else, we'll tell you here.
      </p>
      <p className="muted field-hint">
        Sent {new Date(application.created_at).toLocaleDateString("en-NG", { dateStyle: "medium" })}
      </p>
      <Link to="/" className="button secondary">Keep shopping</Link>
    </StatusCard>
  );
}

function ApplicationForm({ onSubmitted }) {
  const { user, refreshUser } = useAuth();
  const [step, setStep] = useState(0);
  const [areas, setAreas] = useState([]);
  const [categories, setCategories] = useState([]);
  const [terms, setTerms] = useState(null);
  const challenge = useMemo(() => CHALLENGES[Math.floor(Math.random() * CHALLENGES.length)], []);

  const [form, setForm] = useState({
    store_name: "", description: "", main_category: "", business_type: "individual", cac_number: "",
    area: "", street_address: "",
    legal_name: "", phone: "", id_type: "nin", id_number: "",
    signature: "", agree_terms: false, is_adult: false,
  });
  const [gps, setGps] = useState(null); // { latitude, longitude, accuracy } or null
  const [verifiedPhone, setVerifiedPhone] = useState(null); // "08031234567" once the code matched
  const [idPhoto, setIdPhoto] = useState(null); // File
  const [selfie, setSelfie] = useState(null); // Blob
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);

  useEffect(() => {
    getAreas().then(setAreas).catch(() => {});
    getCategories().then(setCategories).catch(() => {});
    getSellerTerms().then(setTerms).catch(() => setErrors({ form: "Couldn't load the seller agreement." }));
  }, []);

  const set = (field) => (e) => {
    const value = e.target.type === "checkbox" ? e.target.checked : e.target.value;
    setForm((f) => ({ ...f, [field]: value }));
  };

  // Light checks before moving on; the backend checks everything properly.
  function missing(currentStep) {
    const need = {
      0: ["store_name", "description", ...(form.business_type === "registered" ? ["cac_number"] : [])],
      1: ["area", "street_address"],
      2: ["legal_name", "phone", "id_number"],
      3: ["signature"],
    }[currentStep];
    const found = {};
    for (const field of need) if (!String(form[field]).trim()) found[field] = "Please fill this in.";
    if (currentStep === 2 && form.phone.trim() && !verifiedPhone) {
      found.phone = "Verify your phone number: tap Send code.";
    }
    if (currentStep === 2 && !idPhoto) found.id_photo = "Add a photo of your ID.";
    if (currentStep === 2 && !selfie) found.selfie = "Take your selfie.";
    if (currentStep === 3 && !form.agree_terms) found.agree_terms = "You need to accept the agreement.";
    if (currentStep === 3 && !form.is_adult) found.is_adult = "You must be 18 or older.";
    return found;
  }

  function next() {
    const found = missing(step);
    setErrors(found);
    if (Object.keys(found).length === 0) {
      setStep((s) => s + 1);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  async function submit(e) {
    e.preventDefault();
    const found = missing(3);
    setErrors(found);
    if (Object.keys(found).length) return;
    setSending(true);
    try {
      const [idJpeg, selfieJpeg] = await Promise.all([preparePhoto(idPhoto), preparePhoto(selfie)]);
      const result = await applyToSell(
        {
          ...form,
          phone: verifiedPhone ?? form.phone, // the exact number that was verified
          latitude: gps?.latitude ?? null,
          longitude: gps?.longitude ?? null,
          location_accuracy_m: gps?.accuracy ?? null,
          selfie_challenge: challenge,
          terms_version: terms.version,
        },
        idJpeg,
        selfieJpeg
      );
      await refreshUser(); // the menu now says "in review"
      onSubmitted(result);
      window.scrollTo({ top: 0 });
    } catch (error) {
      const found = error.data ? formErrors(error) : { form: error.message };
      setErrors(found);
      // Jump to the first step with a problem.
      const steps = Object.keys(found).map((f) => FIELD_STEP[f]).filter((s) => s !== undefined);
      if (steps.length) setStep(Math.min(...steps));
      setSending(false);
    }
  }

  const byState = areas.reduce((g, a) => {
    (g[a.state] ??= []).push(a);
    return g;
  }, {});

  return (
    <div className="form-page">
      <form className="form-card wide" onSubmit={submit} noValidate>
        <h1>Apply to sell</h1>
        <p className="muted">
          We check every seller before their store opens, to keep buyers safe. It takes about 5 minutes.
          Have your ID ready.
        </p>

        <ol className="steps" aria-label="Application steps">
          {STEPS.map((label, i) => (
            <li key={label} className={i === step ? "current" : i < step ? "done" : ""}>
              <span className="step-number">{i < step ? "✓" : i + 1}</span> {label}
            </li>
          ))}
        </ol>

        {step === 0 && (
          <>
            <Field label="Store name" error={errors.store_name} hint="What buyers will see, e.g. Ada's Cakes">
              <input value={form.store_name} onChange={set("store_name")} maxLength={100} />
            </Field>
            <Field label="What do you sell?" error={errors.description} hint="At least a sentence or two. Buyers see this on your store.">
              <textarea value={form.description} onChange={set("description")} rows={3} maxLength={1000} />
            </Field>
            <Field label="Main category" error={errors.main_category}>
              <select value={form.main_category} onChange={set("main_category")}>
                <option value="">Choose...</option>
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </Field>
            <Field label="Are you selling as" error={errors.business_type}>
              <select value={form.business_type} onChange={set("business_type")}>
                <option value="individual">An individual / sole trader</option>
                <option value="registered">A registered business (CAC)</option>
              </select>
            </Field>
            {form.business_type === "registered" && (
              <Field label="CAC number" error={errors.cac_number} hint="e.g. RC1234567 or BN1234567">
                <input value={form.cac_number} onChange={set("cac_number")} maxLength={20} />
              </Field>
            )}
          </>
        )}

        {step === 1 && (
          <>
            <Field label="Area" error={errors.area} hint="Buyers see this on your store">
              <select value={form.area} onChange={set("area")}>
                <option value="">Choose your area...</option>
                {Object.entries(byState).map(([state, list]) => (
                  <optgroup key={state} label={state}>
                    {list.map((a) => <option key={a.name} value={a.name}>{a.name}</option>)}
                  </optgroup>
                ))}
              </select>
            </Field>
            <div className="field">
              <span className="field-label">Your exact location</span>
              <ExactLocation value={gps} onChange={setGps} />
              {errors.latitude && <span className="field-error">{errors.latitude}</span>}
            </div>
            <Field
              label="Business or home address"
              error={errors.street_address}
              hint="Only our reviewers see this. Number, street and nearest landmark."
            >
              <textarea value={form.street_address} onChange={set("street_address")} rows={2} maxLength={300} />
            </Field>
          </>
        )}

        {step === 2 && (
          <>
            <p className="muted privacy-note">
              🔒 Your ID and selfie are only used to check who you are. Only our review team can see them;
              buyers never do.
            </p>
            <Field label="Full legal name" error={errors.legal_name} hint="Exactly as it's written on your ID">
              <input value={form.legal_name} onChange={set("legal_name")} autoComplete="name" maxLength={150} />
            </Field>
            <PhoneVerify
              phone={form.phone}
              onPhone={(phone) => setForm((f) => ({ ...f, phone }))}
              verifiedPhone={verifiedPhone}
              onVerified={setVerifiedPhone}
              error={errors.phone}
            />
            <div className="field-row">
              <Field label="ID type" error={errors.id_type}>
                <select value={form.id_type} onChange={set("id_type")}>
                  {ID_TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </Field>
              <Field label="ID number" error={errors.id_number} hint={form.id_type === "nin" ? "11 digits" : null}>
                <input
                  value={form.id_number}
                  onChange={set("id_number")}
                  inputMode={form.id_type === "nin" ? "numeric" : "text"}
                  maxLength={30}
                />
              </Field>
            </div>

            <div className="field">
              <span className="field-label">Photo of your ID</span>
              <span className="field-hint">The whole card or page, flat, in good light, with every word readable.</span>
              <IdPhotoPicker file={idPhoto} onFile={setIdPhoto} />
              {errors.id_photo && <span className="field-error">{errors.id_photo}</span>}
            </div>

            <div className="field">
              <span className="field-label">Live selfie</span>
              <SelfieCamera challenge={challenge} photo={selfie} onPhoto={setSelfie} />
              {errors.selfie && <span className="field-error">{errors.selfie}</span>}
            </div>
          </>
        )}

        {step === 3 && (
          <>
            <div className="terms-box" tabIndex={0} aria-label="Seller agreement">
              <p className="delivery-title">Seller agreement</p>
              {terms?.sections.map((s) => (
                <section key={s.heading}>
                  <h3>{s.heading}</h3>
                  <p>{s.text}</p>
                </section>
              ))}
            </div>
            <label className="check-field">
              <input type="checkbox" checked={form.agree_terms} onChange={set("agree_terms")} />
              <span>I have read and agree to the seller agreement.</span>
            </label>
            {errors.agree_terms && <span className="field-error">{errors.agree_terms}</span>}
            <label className="check-field">
              <input type="checkbox" checked={form.is_adult} onChange={set("is_adult")} />
              <span>I am 18 or older, and everything in this application is true.</span>
            </label>
            {errors.is_adult && <span className="field-error">{errors.is_adult}</span>}
            <Field
              label="Sign by typing your full legal name"
              error={errors.signature}
              hint={form.legal_name ? `Type: ${form.legal_name}` : null}
            >
              <input value={form.signature} onChange={set("signature")} className="signature" />
            </Field>
            {errors.terms_version && <p className="field-error">{errors.terms_version}</p>}
          </>
        )}

        {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}
        {errors.detail && <p className="error form-error" role="alert">{errors.detail}</p>}

        <div className="form-buttons">
          {step > 0 ? (
            <button type="button" className="button secondary" onClick={() => setStep((s) => s - 1)} disabled={sending}>
              ← Back
            </button>
          ) : <span />}
          {step < STEPS.length - 1 ? (
            <button type="button" className="button" onClick={next}>Next →</button>
          ) : (
            <button className="button" disabled={sending || !terms}>
              {sending ? "Sending..." : "Send application"}
            </button>
          )}
        </div>
        <p className="muted field-hint">Applying as {user.email}</p>
      </form>
    </div>
  );
}

function IdPhotoPicker({ file, onFile }) {
  const [preview, setPreview] = useState(null);
  useEffect(() => {
    if (!file) return setPreview(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  return (
    <div className="photo-picker">
      <div className="photo-preview">
        {preview ? <img src={preview} alt="Your ID" /> : <span>No photo yet</span>}
      </div>
      <label className="button small">
        {file ? "Change photo" : "Take or choose photo"}
        {/* capture="environment": phones open the back camera, good for documents */}
        <input
          type="file"
          accept="image/*"
          capture="environment"
          className="visually-hidden"
          onChange={(e) => e.target.files[0] && onFile(e.target.files[0])}
        />
      </label>
    </div>
  );
}
