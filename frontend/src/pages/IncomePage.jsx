// /dashboard/income: what the seller has earned, month by month and per product.
//
//   [All time ▾]
//   You earned ₦37,800   Paid to your bank ₦34,200   Held until delivery ₦3,600
//
//   By month                      By product
//   Month     Units  Earned       Product     Units  Avg price  Earned
//   Nov 2026  4      ₦24,300      Meat Pie    3      ₦4,000     ₦10,800
//   Oct 2026  1      ₦13,500      Cake        2      ₦15,000    ₦27,000
//                                 Total       5                 ₦37,800
//
// Counts paid orders that weren't cancelled. Product rows add up to the totals.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatCount, formatPrice, getIncome } from "../api.js";

const monthName = (key) =>
  new Date(`${key}-01T12:00:00`).toLocaleDateString("en-NG", { month: "long", year: "numeric" });

export default function IncomePage() {
  const [month, setMonth] = useState(""); // "" = all time
  const [report, setReport] = useState(null);
  const [months, setMonths] = useState([]); // every month with sales, for the menu
  const [error, setError] = useState(null);

  useEffect(() => {
    setError(null);
    getIncome(month)
      .then((data) => {
        setReport(data);
        if (!month) setMonths(data.monthly.map((m) => m.month));
      })
      .catch(() => setError("Could not load your income. Is the backend running?"));
  }, [month]);

  if (error) return <p className="error">{error}</p>;
  if (!report) return <p className="muted">Loading...</p>;

  const s = report.summary;
  const period = month ? monthName(month) : "All time";

  return (
    <div className="dashboard income">
      <Link to="/dashboard" className="back-link">← Seller dashboard</Link>
      <div className="dashboard-head">
        <h1>Income</h1>
        <label className="filter-select">
          <span className="visually-hidden">Period</span>
          <select value={month} onChange={(e) => setMonth(e.target.value)}>
            <option value="">All time</option>
            {months.map((m) => (
              <option key={m} value={m}>{monthName(m)}</option>
            ))}
          </select>
        </label>
      </div>

      {s.orders === 0 ? (
        <div className="empty-state">
          <p>No sales {month ? "in " + period : "yet"}. Paid orders show up here.</p>
        </div>
      ) : (
        <>
          <div className="income-cards">
            <Card label="You earned" value={s.earnings} strong
                  note={`${formatCount(s.units)} sold in ${formatCount(s.orders)} ${s.orders === 1 ? "order" : "orders"}`} />
            <Card label="Paid to your bank" value={s.paid_out} />
            <Card label="Held until delivery" value={s.held}
                  note="Paid when buyers confirm they've received their orders" />
            {s.on_the_way > 0 && <Card label="On its way to your bank" value={s.on_the_way} />}
            {s.waiting_for_account > 0 && (
              <Card label="Waiting for your payout account" value={s.waiting_for_account} warn
                    note={<Link to="/dashboard/payout">Add your bank account</Link>} />
            )}
          </div>
          <p className="muted income-fees">
            {period}: buyers paid {formatPrice(s.sales)}
            {s.fees > 0 ? `, marketplace fees ${formatPrice(s.fees)}` : ""}.
          </p>
        </>
      )}

      <div className="income-tables">
        <section>
          <h2>By month</h2>
          {report.monthly.length === 0 ? (
            <p className="muted">Nothing yet.</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Month</th>
                  <th scope="col" className="num">Units sold</th>
                  <th scope="col" className="num">Earned</th>
                  <th scope="col" className="num">Paid out</th>
                </tr>
              </thead>
              <tbody>
                {report.monthly.map((m) => (
                  <tr key={m.month} className={m.month === month ? "selected" : ""}>
                    <th scope="row">
                      <button type="button" className="link-button" onClick={() => setMonth(m.month === month ? "" : m.month)}>
                        {monthName(m.month)}
                      </button>
                    </th>
                    <td className="num">{formatCount(m.units)}</td>
                    <td className="num">{formatPrice(m.earnings)}</td>
                    <td className="num muted">{formatPrice(m.paid_out)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section>
          <h2>By product <span className="muted">({period})</span></h2>
          {report.products.length === 0 ? (
            <p className="muted">Nothing sold {month ? "this month" : "yet"}.</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col" className="num">Units sold</th>
                  <th scope="col" className="num">Avg price</th>
                  <th scope="col" className="num">Earned</th>
                </tr>
              </thead>
              <tbody>
                {report.products.map((p) => (
                  <tr key={p.product}>
                    <th scope="row">
                      {p.name}
                      {!p.is_active && <span className="tag">Hidden</span>}
                    </th>
                    <td className="num">{formatCount(p.units)}</td>
                    <td className="num muted">{formatPrice(p.average_price)}</td>
                    <td className="num">{formatPrice(p.earnings)}</td>
                  </tr>
                ))}
              </tbody>
              {/* The product rows add up to these totals exactly */}
              <tfoot>
                <tr>
                  <th scope="row">Total</th>
                  <td className="num">{formatCount(s.units)}</td>
                  <td />
                  <td className="num">{formatPrice(s.earnings)}</td>
                </tr>
              </tfoot>
            </table>
          )}
        </section>
      </div>
      <p className="muted field-hint">
        Counts paid orders that weren't cancelled. Earned = what buyers paid, minus marketplace fees.
        Paystack's own transfer fees aren't shown here.
      </p>
    </div>
  );
}

function Card({ label, value, note, strong, warn }) {
  return (
    <div className={`income-card${strong ? " strong" : ""}${warn ? " warn" : ""}`}>
      <span className="muted">{label}</span>
      <strong>{formatPrice(value)}</strong>
      {note && <span className="income-note">{note}</span>}
    </div>
  );
}
