# Marketplace

A local marketplace where small sellers get an online store and buyers can shop from them.

- **Backend:** Django + Django REST Framework (Python): stores data and serves a JSON API
- **Frontend:** React + Vite (JavaScript) with plain CSS: the pages people see

## How the two halves talk

```
Browser (React, port 5173)                Django (port 8000)               Database
-------------------------                 ------------------               --------
HomePage loads
  -> api.js: fetch("/api/products/")  ->  store/urls.py picks a view
                                          store/views.py ProductList
                                            asks the database          ->  SELECT products
                                          serializers.py turns rows
                                            into JSON
  <- JSON list of products            <-
React shows a ProductCard for each one
```

React never touches the database. It only asks Django for JSON.

## Folder guide

```
marketplace/
├── backend/
│   ├── manage.py              Django's command tool (runserver, migrate, ...)
│   ├── requirements.txt       Python packages this project needs
│   ├── pyproject.toml         Packages + build step, for Vercel (matches requirements.txt)
│   ├── vercel_build.py        Vercel's build step: migrate, sample data, admin login
│   ├── vercel.json            Vercel's daily payout job
│   ├── build.sh               The same for Render (alternative host, with ../render.yaml)
│   ├── config/
│   │   ├── settings.py        Project settings (installed apps, CORS, ...)
│   │   └── urls.py            Top-level URLs: /admin/, /api/auth/, /api/ and /api/health/
│   ├── sellers/               Applying to sell, and reviewing applications
│   │   ├── models.py          SellerApplication (private ID photo + selfie storage)
│   │   ├── terms.py           The seller agreement (DRAFT: needs a lawyer) + version
│   │   ├── admin.py           Review screen: ID and selfie side by side, approve/reject
│   │   ├── services.py        approve() creates the store; reject() needs a reason
│   │   └── emails.py          "Approved" / "not approved" emails to applicants
│   ├── orders/                Checkout, Paystack payments, orders
│   │   ├── models.py          Checkout (one payment) -> Order per seller -> OrderItem
│   │   ├── services.py        start_checkout() and confirm_payment()
│   │   ├── paystack.py        Talking to Paystack (payments, banks, transfers, webhook)
│   │   ├── payouts.py         Paying sellers: commission, held money, releasing it, bank checks
│   │   ├── fraud.py           Delivery codes, chargebacks, self-dealing, buyer history
│   │   ├── emails.py          "On its way" / reminder emails to buyers; bank-change alerts
│   │   ├── income.py          Seller income by month and by product
│   │   ├── management/commands/release_payouts.py   Daily job: release due payouts
│   │   ├── views.py           The checkout / orders endpoints
│   │   ├── tests.py           Payment and order tests (Paystack is faked)
│   │   ├── test_payouts.py    Payout account, held payout, problem and income tests
│   │   └── test_fraud.py      The cheating tricks, and that each one fails
│   ├── accounts/              Sign up, log in, log out (token login)
│   │   ├── serializers.py     Checks emails and passwords
│   │   ├── views.py           The /api/auth/ endpoints
│   │   ├── phone.py           Phone verification codes (send, check)
│   │   ├── sms.py             Sending texts: console (dev) or Termii
│   │   ├── validators.py      Password rule: not too like your name or email
│   │   ├── google.py          Checks "Continue with Google" sign-ins with Google
│   │   └── tests.py           Account and "open a store" tests
│   └── store/                 The "store" app: everything about stores & products
│       ├── models.py          Database tables: Store, Category, Product, Rating
│       ├── serializers.py     Model -> JSON conversion
│       ├── views.py           What each API endpoint does
│       ├── photos.py          Checks uploaded photos are JPEGs, strips hidden GPS data
│       ├── sales.py           Sold counts per product and per store
│       ├── trust.py           New-seller limits and becoming "trusted" (all numbers here)
│       ├── ranking.py         Rating score, distance, and the "Recommended" mix
│       ├── areas.py           Areas buyers can pick (Yaba, Ikeja, Wuse...)
│       ├── tests.py           Automated tests: `python manage.py test`
│       ├── urls.py            API URL list
│       ├── admin.py           How models appear in the admin panel
│       └── management/commands/seed.py   `python manage.py seed` sample data
│
└── frontend/
    ├── index.html             The single HTML page React fills in
    ├── vite.config.js         Dev server settings
    └── src/
        ├── main.jsx           Starts React + the router
        ├── App.jsx            URL -> page mapping, site header
        ├── api.js             ALL backend calls live here (and the login token)
        ├── AuthContext.jsx    Who is logged in, shared by every page
        ├── StoresContext.jsx  Store list + favourites, shared by every page
        ├── BuyerLocation.jsx  Where the buyer is (device location or chosen area)
        ├── photos.js          Shrinks a photo in the browser before upload
        ├── CartContext.jsx    The cart, saved in the browser
        ├── styles.css         All styling (plain CSS, colors at the top)
        ├── components/
        │   ├── ProductCard.jsx     One product tile
        │   ├── FilterBar.jsx       Category, location, in-stock and sort menu under the search
        │   ├── LocationButton.jsx  📍 button: use my location / pick an area
        │   ├── NavButtons.jsx      ← Back / Next → at the top (computers only)
        │   ├── RequireSeller.jsx   Sends non-sellers to log in / open a store
        │   ├── QuantityPicker.jsx  − 2 + control on the product page
        │   ├── Sidebar.jsx         Side menu (a drawer on phones, with the account): products, favourites, recommended stores + search
        │   ├── AccountMenu.jsx     👤 Log in / account menu in the header
        │   ├── GoogleButton.jsx    "Continue with Google" (drawn by Google)
        │   ├── SellerStanding.jsx  Dashboard panel: new-seller limits and progress
        │   ├── NewSellerBadge.jsx  "New seller" tag buyers see
        │   ├── PhoneVerify.jsx     Phone box: Send code → Verify → ✓ Verified
        │   ├── SelfieCamera.jsx    Live selfie with the front camera + instruction
        │   ├── ExactLocation.jsx   Seller's exact GPS position (private)
        │   ├── PinIcon.jsx         Map-pin icon next to locations
        │   ├── FavouriteButton.jsx ☆/★ button to favourite a store
        │   ├── Stars.jsx           Shows a star rating
        │   ├── ThemeToggle.jsx     ☀/☾ header button: light or dark mode
        │   └── RatingForm.jsx      "Rate your purchase" form
        └── pages/
            ├── HomePage.jsx     /             search + all products
            ├── ProductPage.jsx  /products/:id one product
            ├── StorePage.jsx    /stores/:slug a seller's storefront
            ├── CartPage.jsx     /cart         the cart, grouped by seller
            ├── AuthPage.jsx     /login, /signup
            ├── SellPage.jsx     /sell         apply to sell (4 steps) / application status
            ├── CheckoutPage.jsx         /checkout          delivery details, pay
            ├── CheckoutCompletePage.jsx /checkout/complete back from Paystack
            ├── OrdersPage.jsx           /orders            buyer's orders, received, rate
            ├── SellerOrdersPage.jsx     /dashboard/orders  seller's orders to send
            ├── PayoutPage.jsx           /dashboard/payout  seller's bank account
            ├── IncomePage.jsx           /dashboard/income  earnings by month and product
            ├── BuyerProtectionPage.jsx  /buyer-protection  the Buyer Protection policy
        └── policies/buyerProtection.js  the policy's text (DRAFT: needs a lawyer)
            ├── DashboardPage.jsx    /dashboard   seller's products: hide/show, edit
            └── ProductFormPage.jsx  /dashboard/products/new, /dashboard/products/:id
```

## API endpoints so far

| Method | URL | Returns |
|---|---|---|
| GET | `/api/products/` | All active products. Optional: `?search=cake`, `?category=<slug>`, `?in_stock=1`, `?ids=1,2,3`, `?lat=..&lng=..` (buyer's position, adds `distance_km`), `?sort=recommended\|nearest\|top_rated\|price_low\|price_high\|newest` |
| GET | `/api/categories/` | All categories, A to Z |
| GET | `/api/areas/` | Areas a buyer can pick if the browser won't share location |
| GET | `/api/products/<id>/` | One product |
| GET | `/api/stores/` | All stores, best rated first, with rating averages and `rating_score` (the site lifts stores the buyer visits often) |
| GET | `/api/stores/<slug>/` | One store's info |
| GET | `/api/stores/<slug>/products/` | That store's products |
| GET | `/api/stores/<slug>/ratings/` | That store's latest 20 ratings |
| POST | `/api/auth/signup/` | `{"name", "email", "password"}` → `{"token", "user"}` |
| POST | `/api/auth/login/` | `{"email", "password"}` → `{"token", "user"}` |
| POST | `/api/auth/google/` | `{"credential": "<from Google's button>"}` → `{"token", "user"}`. Logs in, or creates the account |
| POST | `/api/auth/logout/` | 🔒 Deletes the token |
| GET | `/api/auth/me/` | 🔒 The logged-in user, with `store: {name, slug}` or `null`, `avatar_url` (Google photo or `""`), `has_password`, and the saved `delivery: {name, phone, area, address}` |
| PATCH | `/api/auth/me/` | 🔒 Settings: any of `name`, `delivery_name`, `delivery_phone`, `delivery_area`, `delivery_address` |
| POST | `/api/auth/password/` | 🔒 `{"current_password", "new_password"}`; Google-only accounts leave out `current_password` to set their first one |
| GET | `/api/support/cases/` | 🔒 The user's support cases, with the team's replies |
| POST | `/api/support/cases/` | 🔒 Report a case: `{"topic", "message", "order"?}` (10 a day). Answered in the admin panel |
| GET | `/api/my-store/` | 🔒 Your store (404 if you haven't opened one) |
| POST | `/api/auth/phone/send/` | 🔒 Text a 6-digit code to `{"phone"}` (in development the reply includes `dev_code`) |
| POST | `/api/auth/phone/verify/` | 🔒 Check it: `{"phone", "code"}` → `{"verified": true}` |
| GET | `/api/seller-terms/` | The seller agreement: `{"version", "sections"}` |
| GET | `/api/seller-application/` | 🔒 Your latest application's status (no documents) |
| POST | `/api/seller-application/` | 🔒 Apply to sell (form upload: business, location, identity, `id_photo`, `selfie`, agreement) |
| POST | `/api/my-store/photos/` | 🔒 Upload a product photo (form upload, field `photo`, JPEG up to 5 MB) → `{"url"}` to save as `image_url` |
| GET | `/api/my-store/standing/` | 🔒 Seller: new-seller limits, usage, and progress to "trusted" |
| GET | `/api/my-store/products/` | 🔒 Your products, hidden ones too |
| POST | `/api/my-store/products/` | 🔒 Add a product: `{"name", "price", "stock", "pack_size", "pack_unit", "category", "description", "image_url", "is_active"}` |
| GET / PATCH / DELETE | `/api/my-store/products/<id>/` | 🔒 One of your products. PATCH sends only what changes, e.g. `{"stock": 12}`. Another seller's product is a 404 |

| POST | `/api/checkout/` | 🔒 Start paying: `{"items": [{"product", "quantity"}], "delivery_name", "delivery_phone", "delivery_address", "delivery_area", "delivery_note"}` → `{"reference", "payment_url"}` |
| POST | `/api/checkout/<reference>/verify/` | 🔒 Back from Paystack: checks with Paystack, → the checkout and its orders |
| POST | `/api/paystack/webhook/` | Paystack's payment messages (signed, no login) |
| GET | `/api/orders/` | 🔒 Your paid orders |
| POST | `/api/orders/<id>/received/` | 🔒 "I've received it" |
| POST | `/api/orders/<id>/problem/` | 🔒 Buyer: `{"note"}` reports a problem; pauses the seller's payout |
| POST | `/api/orders/<id>/rating/` | 🔒 Rate the seller of a received order: `{"service": 1-5, "product": 1-5, "comment"}` |
| GET | `/api/my-store/orders/` | 🔒 Seller: paid orders, with delivery details |
| GET | `/api/my-store/income/?month=2026-11` | 🔒 Seller: totals, month-by-month and per-product income (`month` optional) |
| GET | `/api/banks/` | 🔒 Nigerian banks `[{"name", "code"}]` (from Paystack) |
| GET / PUT | `/api/my-store/payout-account/` | 🔒 Seller's payout account (masked) / save `{"bank_code", "account_number"}` |
| POST | `/api/my-store/payout-account/check/` | 🔒 Look up whose account it is before saving → `{"account_name", "name_matches"}` |
| POST | `/api/my-store/orders/<id>/confirm-delivery/` | 🔒 Seller: `{"code"}` from the buyer at handover → delivered and paid (5 tries) |
| PATCH | `/api/my-store/orders/<id>/` | 🔒 Seller: `{"status": "dispatched" or "cancelled"}` |

🔒 = needs the header `Authorization: Token <token>`.

You can open these URLs in the browser to see the raw JSON.

## Running it

You need two terminals: one for each half.

**Terminal 1: backend**
```powershell
cd backend
.\venv\Scripts\activate
python manage.py runserver
```

**Terminal 2: frontend**
```powershell
cd frontend
npm run dev
```

Then open http://localhost:5173

### First-time setup on a new computer
```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed             # 4 sample sellers, 12 products
python manage.py test             # check everything works (172 tests)
python manage.py createsuperuser  # your login for /admin/
```
```powershell
cd frontend
npm install
```

### Turning on Paystack payments
Without this, everything works except paying (checkout says payments aren't set up).

1. Sign up at https://paystack.com/ (free). You can use **test mode** straight away; no business documents needed until you go live.
2. Dashboard → **Settings → API Keys & Webhooks**. Copy the **Test Secret Key** (starts `sk_test_`).
3. Copy `backend/.env.example` to `backend/.env` (if you haven't) and set `PAYSTACK_SECRET_KEY=sk_test_...`. **Keep this key secret**: never commit it, paste it in chats, or put it in the frontend.
4. Restart the backend.
5. Pay with one of Paystack's test cards, listed at https://paystack.com/docs/payments/test-payments/ (with the PIN/OTP to use). No real money moves in test mode.

**Webhooks** (Paystack telling the server directly that a payment succeeded, even if the buyer closed the tab) can't reach `localhost`. Locally the site checks the payment when the buyer comes back, which is enough for testing. On the live site, set the webhook URL in the same Paystack settings page to `https://<your-site>/api/paystack/webhook/`.

### Paying sellers: the daily job and Paystack transfers
Sellers are paid with **Paystack Transfers** from your Paystack balance once buyers confirm delivery.

1. In the Paystack dashboard, **transfers must be enabled** for your business (Paystack may ask for business verification first).
2. For the backend to send transfers by itself, turn off **"Confirm transfers before sending"** (the OTP for transfers) in Paystack's settings. Otherwise each transfer waits for an OTP and stays "on its way".
3. Make sure there's money in your **Paystack balance** to send: by default Paystack settles collected payments to your bank account, so you may need to keep funds in the balance (check Paystack's settlement options).
4. Add the webhook URL `https://<your-site>/api/paystack/webhook/` so Paystack can tell us when transfers finish (it can't reach `localhost`).
5. **Run the daily job** (auto-releases orders 7 days after "sent", retries failed payouts):
   ```powershell
   cd C:\dev\marketplaceackend
   .env\Scripts\python.exe manage.py release_payouts
   ```
   Locally you can schedule it with Windows Task Scheduler; on the live server, use cron or your host's scheduler.

### Turning on "Continue with Google" (optional)
Without this the site works, just without the Google button.

1. Go to https://console.cloud.google.com/, create a project (any name).
2. **APIs & Services → OAuth consent screen**: choose *External*, fill in the app name and your email. While it's in *Testing*, add your own Google account under *Test users*.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID**: type *Web application*. Under **Authorized JavaScript origins** add `http://localhost:5173` and `http://localhost`. (No redirect URIs needed.) Later, add your live site's `https://` address here too.
4. Copy the **Client ID** (ends in `.apps.googleusercontent.com`). It isn't secret, but keep it in the settings files, not the code:
   - copy `backend/.env.example` to `backend/.env` and set `GOOGLE_CLIENT_ID=...`
   - copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_GOOGLE_CLIENT_ID=...`
5. Restart both servers.

### Real text messages and emails (optional while developing)
Out of the box, **phone codes and emails are printed in the backend terminal** (the window running `runserver`), and the phone code also shows on screen in development, so everything can be tested for free.

- **SMS with Termii:** sign up at https://termii.com, get your API key, and request a **sender ID** (it needs approval, which can take a little while). Then in `backend/.env` set `SMS_BACKEND=termii`, `TERMII_API_KEY=...`, `TERMII_SENDER_ID=...`, and the API base URL shown in your Termii dashboard as `TERMII_BASE_URL`. Each text costs money, so codes are limited (60 s between sends, 10 a day per account).
- **Email:** any provider with SMTP works (for example Brevo, Mailgun, SendGrid, Zoho, or Gmail with an app password). Put its details in `backend/.env` (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`). For good delivery on the live site, send from your own domain and set up the SPF/DKIM records your provider gives you.

Restart the backend after changing `.env`.

### Reviewing seller applications
People can't open a store straight away: they apply at `/sell` and wait for review.
1. Log in at http://localhost:8000/admin/ with your superuser (`python manage.py createsuperuser` if you don't have one).
2. **Sellers → Seller applications**, filter by *In review*, open one.
3. Check the selfie shows a real person following the instruction (e.g. "hold up 3 fingers"), that it's the same face as the ID photo, and that the name and ID number match the ID. The map link shows where they said they are.
4. Choose **Approve** (opens their store) or **Reject** with a reason they'll see, then Save.

### The admin panel
After `createsuperuser`, go to http://localhost:8000/admin/ to manage anything (categories, stores, ratings). Sellers manage their own products at http://localhost:5173/dashboard.

## Deploying (free: Vercel + Neon + Cloudinary)

The repo becomes **two Vercel projects**: one for `backend/` (Django runs as a Vercel Function) and one for `frontend/` (the React site).

| Part | Where |
|---|---|
| Django API + admin | Vercel project, Root Directory `backend` |
| React site | Vercel project, Root Directory `frontend` |
| Database | Neon Postgres, added from inside Vercel (*Storage* tab) |
| Photos + seller documents | Cloudinary (Vercel's disk isn't kept between requests) |

Files Vercel reads: `backend/pyproject.toml` (packages, and the build step `vercel_build.py`: migrate, sample data, admin login), `backend/.python-version`, `backend/vercel.json` (the daily payout job), `frontend/vercel.json` (sends every path to the React app). Vercel runs `collectstatic` itself and serves the admin panel's files from its CDN.

1. **Backend project:** Vercel → **Add New → Project** → import this repo → **Root Directory: `backend`**. Add these environment variables, then deploy:
   - `DJANGO_DEBUG` = `false`
   - `DJANGO_SECRET_KEY` = a long random text (`python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`)
   - `CLOUDINARY_URL` = from the Cloudinary dashboard (`cloudinary://key:secret@cloud-name`)
   - `GOOGLE_CLIENT_ID` = same as in `backend/.env`
   - `CRON_SECRET` = another long random text (protects the daily payout job)
   - `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` = your `/admin/` login on the live site
   - `FRONTEND_URL` = `https://example.com` for now (fixed in step 4)
   - `PAYSTACK_SECRET_KEY` = your `sk_test_` key (optional)
2. **Database:** in the backend project, **Storage → Create → Neon**, region Washington D.C. (next to Vercel's default `iad1`), and connect it to the backend project. That adds `DATABASE_URL`. **Redeploy** so the build creates the tables. Check `https://<backend>.vercel.app/api/health/` says `{"ok": true}`.
3. **Frontend project:** **Add New → Project** → the same repo → **Root Directory: `frontend`** (Vite is detected). Environment variables:
   - `VITE_API_URL` = `https://<backend>.vercel.app/api`
   - `VITE_GOOGLE_CLIENT_ID` = your Client ID
4. **Connect them:** in the backend project set `FRONTEND_URL` to the frontend's address (no `/` at the end) and redeploy.
5. **Google Cloud:** *Google Auth Platform → Clients → Marketplace web* → add the frontend address under **Authorized JavaScript origins**.
6. **Paystack** (optional): webhook URL `https://<backend>.vercel.app/api/paystack/webhook/`.

Good to know:
- Requests are limited to 4.5 MB on Vercel, so product photos are capped at 4 MB and each seller document at 2 MB. The browser shrinks photos to well under that before uploading.
- The payout job runs daily at 08:00 UTC (09:00 in Lagos).
- Every push to `main` redeploys both projects.
- `render.yaml` and `build.sh` are a ready-made alternative for hosting the backend on Render instead.

On the live site (`DJANGO_DEBUG=false`): https only, secure cookies, and Django refuses to start with the development secret key. Errors appear in the backend project's *Logs* tab.

## Decisions worth knowing
- **Becoming a seller takes an application and a human review.** Four steps: business details; location (area, optional exact GPS, private address); identity (legal name, Nigerian phone, ID type and number, ID photo, live selfie from the camera with a random instruction such as "hold up 3 fingers", so a stolen photo won't pass); and the seller agreement (18+, typed-name signature; the agreement version, time and IP are recorded). A reviewer approves or rejects in the admin panel. Approval creates the store; a rejection shows its reason and they can apply again. One application in review at a time, 5 a day at most.
- **Sellers prove their phone number** with a 6-digit code by SMS before applying; the application's number must be one that account verified. Codes are stored hashed, expire after 10 minutes, and lock after 5 wrong tries.
- **Applicants get an email** when approved (with links to add products) or not approved (with the reason). Emails are sent after the decision is saved, and a failed email never undoes a decision (it's logged instead).
- **New sellers have limits until buyers vouch for them** (`store/trust.py`): at most 10 products showing, 5 open orders (paid, not yet received), and ₦100,000 per order. A store becomes **trusted** automatically after 5 orders buyers confirmed receiving, 3+ ratings from real orders averaging 4.0★+, and ≤20% cancelled. It loses that again only if the average drops below 3.5★ (from 5+ ratings) or cancellations pass 30%, so a seller near 4.0★ doesn't flip back and forth. Sample ratings without orders don't count. Sellers see their limits and progress on the dashboard. Staff can set any store to *always trusted* or *always limited* in the admin (Stores → New-seller limits), e.g. for a known registered business. Limits are checked at checkout (worded for the buyer) and when showing a product.
- **"New seller" means new, nothing more.** The badge buyers see on a store and product page shows until buyers have received 5 orders from that seller (`NEW_SELLER_UNTIL` in `trust.py`). It's separate from the limits: a long-standing seller whose limits came back isn't labelled new, and a business staff marked "always trusted" is still new until it has sold here.
- **Sold counts give ratings context** ("4.8★ · 3 sold" vs "4.6★ · 500 sold"). A store's total and each product's count are packs in paid orders that weren't cancelled (paid, on its way, delivered). The store total is exactly the sum of its products' counts; products the seller has since hidden are shown on the store page as "Plus N sold of items no longer listed", so the page always adds up. Shown on the store page, each product card, the product page and the sidebar, and hidden everywhere while the count is 0.
- **Face matching is done by the reviewer for now.** Automatic selfie-to-ID matching and NIN/BVN lookups need a KYC provider (for example Smile ID, Youverify, Dojah or Prembly: compare prices and NDPA compliance). The application already collects what they need.
- **ID photos and selfies are private** (NDPA 2023): saved in `backend/private_uploads/` (not under `media/`, so there is no public URL), hidden photo data stripped, and viewable only by staff through the admin panel, with no browser caching. Still to decide: how long to keep them after a decision (a retention policy), and a privacy notice for applicants.
- **A seller's exact location stays private.** Buyers see the area and a store position rounded to about 1 km; reviewers see the exact GPS spot and address.
- **The seller agreement is a draft** (`sellers/terms.py`), not legal advice. Have a lawyer review it before launch. Change `TERMS_VERSION` whenever the wording changes.
- **One payment, one order per seller.** The buyer pays once for the whole cart (a `Checkout`); it's split into an `Order` per seller, each with its own status: paid → on its way (seller) → delivered (buyer confirms) → rated. Sellers can cancel; the buyer then needs a refund.
- **Prices and stock come from the database at checkout**, never from the browser. Stock is only taken when Paystack confirms the payment, so abandoned checkouts don't hold stock. If two buyers pay for the last item at once, the second order is flagged `stock_problem` for the seller to sort out.
- **Payments are always confirmed with Paystack**, by the server: the buyer returning to `/checkout/complete` proves nothing, so the backend calls Paystack's verify API, and also accepts Paystack's signed webhook. The amount, currency and reference must match exactly, and confirming twice does nothing the second time.
- **Ratings come only from buyers**, once per order, after they confirm they received it. Old sample ratings have no order.
- **Ordered products can't be deleted**, only hidden, so orders keep pointing at them.
- **Sellers' money is held until the buyer confirms delivery.** Every payment lands in the platform's Paystack balance, and each order's payout is *held*. When the buyer taps "I've received it", the seller's share (order total minus `PLATFORM_COMMISSION_PERCENT`) is sent to their bank with a Paystack Transfer. If the buyer never answers, it's released `PAYOUT_AUTO_CONFIRM_DAYS` (7) days after the seller marked the order as sent. If the buyer taps **Report a problem**, the payout stays held until staff decide in the admin (**Orders → problem reported**: *release the payout* or *cancel: buyer gets a refund*, then refund in the Paystack dashboard). A cancelled order is never paid out, so refunds come from money we still hold.
- **Fraud protections** (`orders/fraud.py`, tests in `test_fraud.py`):
  - **Delivery code:** every paid order gets a 6-digit code only the buyer sees. They give it to the seller/rider at handover after checking the item; the seller enters it, the order is delivered and the seller paid at once. A buyer can't then claim it never arrived. 5 wrong tries lock it (then the buyer confirms in the app). The code never appears in the seller's data.
  - **No reports after delivery is confirmed** (by code or by the buyer's "I've received it"): stops "confirm, then complain for a refund". Later complaints go to support with evidence.
  - **Card chargebacks:** Paystack's `charge.dispute.create` webhook freezes any payouts not yet sent for that payment and records the dispute; the delivery-code record is evidence to contest it.
  - **Seller marks "sent" but never ships:** the buyer is emailed (with their code and the deadline) when it's sent, and reminded 2 days before the automatic release.
  - **Self-dealing:** if the delivery phone is one of the seller's verified phones, the order is flagged and doesn't count towards the seller's trust or public sold count.
  - **Payout account changes** email the seller ("if it wasn't you...").
  - **For staff deciding a problem**, each order in the admin shows the evidence: code used or not, when it was sent, any card dispute, and how many problems this buyer has reported before.
  - Buyers can't cancel orders; only sellers (before delivery) and staff can.
- **A payout can't be sent twice.** Each order has one transfer reference (`payout_<order id>`), which Paystack refuses to reuse, and the code only pays orders that are delivered and not yet paid. Paystack's transfer webhooks (`transfer.success` / `transfer.failed`) finish pending transfers; failed ones are retried by the daily job.
- **Payout accounts:** a seller adds their bank at `/dashboard/payout`; Paystack looks up the account name with the bank and it must match their verified legal name (two of their names, any order). Registered businesses may use a company account, flagged for staff. It's saved as a Paystack *transfer recipient*. Payouts that were waiting for an account are sent as soon as one is added. The full account number is never sent back to the browser.
- **Income page** (`/dashboard/income`): what the seller earned, what's been paid to their bank, what's held, month by month and per product (units sold, average price, earnings), filterable by month (Nigerian time). It counts paid, non-cancelled orders; each order's earnings are shared between its items by value so the product rows add up exactly to the totals.
- **Still to decide:** the commission rate (0% for now) and delivery fees (none; sellers arrange delivery). - **Buyer Protection policy** (`frontend/src/policies/buyerProtection.js`, page `/buyer-protection`, linked from checkout, the orders page, the sidebar and the "on its way" email): a **draft** that matches how the site works (held payments, delivery codes, the 7-day deadline, no reports after confirming, refunds, chargebacks, fair use). Have a lawyer review it with the seller agreement before launch, and keep its numbers in step with the backend settings. Set `VITE_SUPPORT_EMAIL` in `frontend/.env.local` to a real support address.
- **Sellers aren't notified yet.** New orders show on their dashboard; SMS/email/WhatsApp alerts are a later step.
- **Login is by token.** Sign up or log in returns a token; the frontend keeps it in localStorage and sends `Authorization: Token <token>` with every request. Log out deletes it on the server. Tokens instead of cookies means no CSRF setup across the two ports. (A token in localStorage can be read by any script on the page, so never add untrusted scripts; moving to httpOnly cookies is an option at deployment.)
- **Email is the login.** It's saved lowercased as Django's `username`; the person's name goes in `first_name`. Passwords follow Django's rules (8+ characters, not common, not all numbers).
- **One account type.** Everyone can buy. An approved seller application gives the account a store; one store per account. A seller can't buy from or rate their own store.
- **Google sign-in** uses Google's button on the frontend; the backend asks Google's tokeninfo service to confirm each sign-in and checks it was made for our Client ID (`accounts/google.py`). Google-only accounts have no password. Signing in with Google using an email that already has a password account logs into that same account, since Google has confirmed the email. (We use tokeninfo rather than the `google-auth` library because that library needs `cryptography`, whose compiled files Windows can't load from this project's very long folder path. At high traffic, switch to the library from a shorter path or on the server.)
- **Sellers only ever touch their own products.** The dashboard endpoints look products up inside the logged-in seller's store, so another seller's product is "not found", and new products always go into the seller's own store whatever the browser sends.
- **Hide vs delete.** Hiding (`is_active`) keeps a product but stops buyers seeing it. Delete is for mistakes. When orders arrive, deleting an ordered product will be blocked so old orders keep their details.
- **Categories are set by the admin**, so sellers pick from a fixed list and buyers' filters stay tidy.
- **Sign up and log in are limited to 10 tries a minute** per visitor, to slow down password guessing.
- **Prices are whole naira integers** (`15000`), never floats, because floats cause rounding errors with money.
- **Sellers upload their own product photos.** The browser shrinks each one to at most 1600 px and re-saves it as JPEG (`photos.js`, usually 200-500 KB instead of several MB, which saves mobile data). The backend (`store/photos.py`) accepts only real JPEGs and strips hidden data such as the GPS spot where the photo was taken, so a home seller's address never leaks. Files get random names in `backend/media/products/<store id>/`; the product keeps a plain link in `image_url`, so moving storage to Cloudinary later changes nothing else. Pasting a photo link still works too. Sample sellers use placeholder photos from placehold.co.
- **No image library on the backend (yet).** Pillow, like `cryptography`, has compiled files Windows can't load from this project's very long folder path, so photo checks are plain Python. From a short path (or on the server), Pillow could also re-check and re-compress photos.
- **Unused uploads are kept.** A photo uploaded on a form that is never saved stays in `media/`. A cleanup job can come with Cloudinary.
- **"Recommended" = well rated AND close.** A store's weighted rating is divided by `1 + distance/10 km` (see `ranking.py`). Sold-out items go last. Without a location it's just by rating.
- **Location icon** is an SVG map pin (`PinIcon.jsx`) in the theme colours, not the red 📍 emoji, which looks different on every phone.
- **Buyer location** comes from the browser (asked once) or a chosen area. It's rounded to ~1 km, kept only in the browser, and never saved by the backend. Browsers only allow location on `localhost` or HTTPS, so the live site needs HTTPS.
- **No IP-address guessing.** IP lookups put most of Nigeria in Lagos, because traffic leaves through Lagos gateways. We use the device's GPS/Wi-Fi position with high accuracy, and throw away any reading less precise than 5 km (the buyer is asked to pick an area instead). The button names the nearest area ("Near Yaba, Lagos") so a wrong reading is easy to spot. The area list covers every state capital plus areas of Lagos and Abuja.
- **Exact delivery location is separate.** Browsing only needs ~1 km. The precise address will be typed and confirmed by the buyer at checkout (roadmap step 4), never read silently.
- **Distances are straight-line**, not road distance.
- **The cart** is saved in the browser and grouped by seller (each seller will get its own order). The cart page re-checks prices and stock with the backend when opened.
- **Filters live in the page address** (`/?category=fresh-produce&sort=price_low`), so ← Back undoes a filter and a filtered page can be shared as a link.
- **Theme colours** are variables at the top of `styles.css`, with a dark set under `[data-theme="dark"]`. The site follows the device's light/dark setting until someone presses ☀/☾, then remembers their choice. A small script in `index.html` picks the theme before the page draws, so there's no white flash. Animations are switched off for people who ask their device for reduced motion. The font (Plus Jakarta Sans) loads from Google Fonts, with the system font as a fallback.
- **Store ranking** uses a weighted average (see `ranking_score` in `views.py`). Every store starts with 5 pretend 3-star ratings, so a new store with one 5-star rating can't jump above a store with 4.8 from hundreds of buyers.
- **Pack sizes:** `pack_size` and `pack_unit` say what one unit you buy contains. "Yam Tubers (set of 3)" is `pack_size=3, pack_unit="yam tubers"`, so buying 2 shows "2 × 3 = 6 yam tubers". `stock` counts packs, not single items. Set them in the admin.
- **Each rating has two scores:** `service` (how the seller treated the buyer) and `product` (how good the items were).
- **Ratings are open to anyone for now** so they can be tested. When orders exist, each rating will be linked to an order, only that order's buyer can rate, and the form moves to the "order complete" screen.
- **Favourites and the sidebar open/closed state are saved in the browser** (localStorage) until buyers have accounts.
- **`is_active`** hides a product without deleting it, so old orders can still point to it.
- **CORS** (`corsheaders` in settings) is what allows the React app on port 5173 to call Django on port 8000.

## Roadmap
1. ✅ Browse products and stores (read-only API)
2. ✅ Cart (stored in the browser with React state + localStorage)
3. ✅ Buyer and seller accounts (login/signup, open a store)
4. ✅ Orders + Paystack checkout (test mode first; needs your Paystack test key)
5. ✅ Seller dashboard: products, photos, orders to send, income, payouts held until delivery
6. ✅ Image uploads: from phone/computer; on your computer they're saved in `backend/media/`, on the live site in Cloudinary
7. ✅ Store ratings (from real buyers, per order), favourites, ranked sidebar
8. 🟨 Deployment: ✅ code ready (Vercel + Neon + Cloudinary, see "Deploying") · ⬜ go live
