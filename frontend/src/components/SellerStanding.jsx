// The "New seller" panel on the dashboard: current limits, how much of each
// is used, and progress towards becoming a trusted seller (no limits).
//
//   New seller · limits apply until buyers have rated you well
//   Products showing  7 / 10     Open orders  2 / 5     Max order  ₦100,000
//   To lift the limits:  Orders received ███░░ 3/5 · Ratings ██░ 2/3 · Average 4.5★ (need 4.0)
import { useEffect, useState } from "react";
import { formatPrice, getMyStanding } from "../api.js";

export default function SellerStanding({ refreshKey }) {
  const [s, setS] = useState(null);

  useEffect(() => {
    getMyStanding().then(setS).catch(() => setS(null));
  }, [refreshKey]);

  if (!s) return null;

  if (s.trusted) {
    return (
      <div className="standing trusted">
        <p className="standing-title">✓ Trusted seller</p>
        <p className="muted">{s.reason} You have no limits on products or orders.</p>
      </div>
    );
  }

  const { limits, usage } = s;
  const cancelTooHigh = s.cancel_rate > s.max_cancel_rate;

  return (
    <div className="standing">
      <p className="standing-title">New seller</p>
      <p className="muted">{s.reason}</p>

      <div className="standing-limits">
        <Usage label="Products showing" used={usage.active_products} max={limits.active_products} />
        <Usage label="Open orders" used={usage.open_orders} max={limits.open_orders} />
        <div className="standing-limit">
          <span className="muted">Largest order</span>
          <strong>{formatPrice(limits.order_value)}</strong>
        </div>
      </div>

      <p className="standing-subtitle">To lift the limits</p>
      <ul className="standing-progress">
        {s.progress.map((p) => (
          <li key={p.label}>
            <span>{p.label}</span>
            {p.stars ? (
              <span className={p.have != null && p.have >= p.need ? "met" : ""}>
                {p.have != null ? `${p.have.toFixed(1)}★` : "no ratings yet"} <span className="muted">(need {p.need.toFixed(1)}★)</span>
              </span>
            ) : (
              <span className="progress-line">
                <span className="bar" aria-hidden="true">
                  <span style={{ width: `${Math.min(100, (p.have / p.need) * 100)}%` }} />
                </span>
                <span className={p.have >= p.need ? "met" : ""}>{Math.min(p.have, p.need)} / {p.need}</span>
              </span>
            )}
          </li>
        ))}
        <li>
          <span>Orders you cancelled</span>
          <span className={cancelTooHigh ? "error" : "met"}>
            {Math.round(s.cancel_rate * 100)}% <span className="muted">(keep it at {Math.round(s.max_cancel_rate * 100)}% or less)</span>
          </span>
        </li>
      </ul>
      <p className="muted field-hint">
        Send orders on time, and ask happy buyers to confirm they've received them and leave a
        rating.
      </p>
    </div>
  );
}

function Usage({ label, used, max }) {
  const full = used >= max;
  return (
    <div className={full ? "standing-limit full" : "standing-limit"}>
      <span className="muted">{label}</span>
      <strong>
        {used} / {max}
      </strong>
      {full && <span className="standing-full">Limit reached</span>}
    </div>
  );
}
