// /buyer-protection: the Buyer Protection policy (text in policies/buyerProtection.js).
import { Link } from "react-router-dom";
import { SECTIONS, SUMMARY, SUPPORT_EMAIL, UPDATED } from "../policies/buyerProtection.js";

export default function BuyerProtectionPage() {
  return (
    <article className="policy">
      <h1>Buyer Protection</h1>
      <p className="muted">Last updated {UPDATED}</p>

      <section className="policy-summary" aria-label="In short">
        <p className="delivery-title">In short</p>
        <ul>
          {SUMMARY.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </section>

      {SECTIONS.map((section) => (
        <section key={section.heading}>
          <h2>{section.heading}</h2>
          {section.paragraphs?.map((p) => (
            <p key={p}>{p}</p>
          ))}
          {section.list && (
            <ul>
              {section.list.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
          {section.after?.map((p) => (
            <p key={p}>{p}</p>
          ))}
        </section>
      ))}

      <section>
        <h2>Contact us</h2>
        <p>
          For a problem with an order, the fastest way is <Link to="/orders">your orders page</Link>:
          open the order and tap "Report a problem".{" "}
          {SUPPORT_EMAIL ? (
            <>
              For anything else, email <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a> with
              your order number.
            </>
          ) : (
            <>For anything else, see <Link to="/help">Help &amp; support</Link>.</>
          )}
        </p>
      </section>
    </article>
  );
}
