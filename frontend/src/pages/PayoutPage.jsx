// /dashboard/payout: where the seller's money goes.
//
//   1. Pick your bank, type your 10-digit account number
//   2. [Check account] -> "ADAEZE NKEM OKAFOR" (the name the bank has)
//   3. [Save] -> after each delivery, your share is sent to this account
//
// The account must be in the seller's own verified name (the backend checks
// with the bank and refuses others), so nobody can redirect a store's money.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  checkPayoutAccount, formErrors, getBanks, getPayoutAccount, savePayoutAccount,
} from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { inDemo } from "../components/DemoSeller.jsx";
import { Field } from "./AuthPage.jsx";

export default function PayoutPage() {
  const demo = inDemo(useAuth().user); // sandbox stores never earn: no bank account
  const [banks, setBanks] = useState([]);
  const [current, setCurrent] = useState(undefined); // undefined = loading, null = none
  const [changing, setChanging] = useState(false);
  const [bank, setBank] = useState("");
  const [number, setNumber] = useState("");
  const [found, setFound] = useState(null); // { account_name, name_matches }
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (demo) return;
    getBanks().then(setBanks).catch((err) => setError(formErrors(err).form));
    getPayoutAccount().then(setCurrent).catch(() => setCurrent(null));
  }, [demo]);

  // Any change means the name has to be checked again.
  const edit = (setter) => (e) => {
    setter(e.target.value);
    setFound(null);
    setError(null);
  };

  async function check() {
    setBusy(true);
    setError(null);
    try {
      setFound(await checkPayoutAccount(bank, number));
    } catch (err) {
      setError(formErrors(err).form);
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      setCurrent(await savePayoutAccount(bank, number));
      setChanging(false);
      setSaved(true);
      setFound(null);
      setNumber("");
    } catch (err) {
      setError(formErrors(err).form);
    } finally {
      setBusy(false);
    }
  }

  if (demo) {
    return (
      <div className="form-page">
        <div className="form-card wide">
          <Link to="/dashboard" className="back-link">← Seller dashboard</Link>
          <h1>Payout account</h1>
          <p className="muted">
            Real sellers add their bank account here. We keep each buyer's payment safe until they
            confirm they've received their order, then send the seller's share straight to this
            account. The bank checks the account is in the seller's own name.
          </p>
          <p className="owner-note">Payouts are switched off in the demo store, since it never sells anything.</p>
        </div>
      </div>
    );
  }

  if (current === undefined) return <p className="muted">Loading...</p>;
  const showForm = !current || changing;

  return (
    <div className="form-page">
      <div className="form-card wide">
        <Link to="/dashboard" className="back-link">← Seller dashboard</Link>
        <h1>Payout account</h1>
        <p className="muted">
          We keep each buyer's payment safe until they confirm they've received their order (or 7
          days after you mark it sent, if they don't answer). Then we send your share straight to
          this bank account. You don't need to ask for it.
        </p>

        {saved && <p className="owner-note">Saved. Your next orders will be paid into this account.</p>}

        {current && !changing && (
          <div className="delivery-box">
            <p className="delivery-title">Paid into</p>
            <p>
              <strong>{current.account_name}</strong>
            </p>
            <p>
              {current.bank_name} · {current.account_number}
            </p>
            {!current.name_matches && (
              <p className="muted">
                This is a business account. Our team may check it matches your registered business.
              </p>
            )}
          </div>
        )}
        {current && !changing && (
          <button type="button" className="button secondary" onClick={() => setChanging(true)}>
            Change account
          </button>
        )}

        {showForm && (
          <>
            {!current && (
              <p className="orders-banner static">
                Add an account so we can pay you. Any money that's due is sent as soon as you do.
              </p>
            )}
            <Field label="Bank">
              <select value={bank} onChange={edit(setBank)}>
                <option value="">Choose your bank...</option>
                {banks.map((b) => (
                  <option key={b.code} value={b.code}>{b.name}</option>
                ))}
              </select>
            </Field>
            <Field label="Account number" hint="10 digits (NUBAN). It must be in your own name.">
              <input
                value={number}
                onChange={edit((v) => setNumber(v.replace(/\D/g, "").slice(0, 10)))}
                inputMode="numeric"
                placeholder="0123456789"
              />
            </Field>

            {found && (
              <div className={found.name_matches ? "account-found" : "account-found warn"}>
                <p className="delivery-title">The bank says this account belongs to</p>
                <p><strong>{found.account_name}</strong></p>
                {!found.name_matches && (
                  <p className="muted">
                    That's not your personal name, which is fine for a registered business account.
                  </p>
                )}
              </div>
            )}

            {error && <p className="error form-error" role="alert">{error}</p>}

            <div className="form-buttons">
              {current ? (
                <button type="button" className="button secondary" onClick={() => setChanging(false)} disabled={busy}>
                  Cancel
                </button>
              ) : <span />}
              {found ? (
                <button type="button" className="button" onClick={save} disabled={busy}>
                  {busy ? "Saving..." : "Yes, pay me here"}
                </button>
              ) : (
                <button
                  type="button"
                  className="button"
                  onClick={check}
                  disabled={busy || !bank || number.length !== 10}
                >
                  {busy ? "Checking..." : "Check account"}
                </button>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
