// All calls to the Django backend live in this one file.
// If the backend address changes, you only change it here.

// Locally: the Django dev server on the same computer that served this page
// (so a phone on the same Wi-Fi, opening http://<pc-ip>:5173, reaches
// http://<pc-ip>:8000). Live: VITE_API_URL, set in Vercel's settings,
// e.g. https://marketplace-api.onrender.com/api
const API_URL = (import.meta.env.VITE_API_URL || `http://${window.location.hostname}:8000/api`).replace(/\/$/, "");

// Builds "?a=1&b=2" from an object, leaving out empty values.
function query(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== "" && value != null) search.set(key, value);
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

// The buyer's position as { lat, lng }, or {} if unknown.
// It's already rounded to about 1 km (see BuyerLocation.jsx).
const where = (position) => (position ? { lat: position.lat, lng: position.lng } : {});

// ---- Login token ----
// After sign up or log in, the backend gives us a token that stands for
// "this user". We keep it in the browser and send it with every request.
const TOKEN_KEY = "authToken";
export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (token) =>
  token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY);

// A failed request. `status` is the HTTP code (400, 401...), and `data` is
// what the backend said, e.g. { email: ["An account with this email..."] }.
export class ApiError extends Error {
  constructor(status, data) {
    super(`Request failed: ${status}`);
    this.status = status;
    this.data = data;
  }
}

// data: an object (sent as JSON), FormData (sent as a file upload), or nothing.
async function request(method, path, data) {
  const isUpload = data instanceof FormData;
  const headers = {};
  // For uploads the browser sets Content-Type itself (with the file boundary).
  if (data !== undefined && !isUpload) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;

  let sent;
  if (isUpload) sent = data;
  else if (data !== undefined) sent = JSON.stringify(data);

  const res = await fetch(API_URL + path, { method, headers, body: sent });
  // 401 with a token = the token is old (logged out elsewhere). The backend
  // refuses even public pages then, so forget it and ask again without it.
  // If the page needs a login, the second try gives a 401 of its own.
  if (res.status === 401 && token) {
    setToken(null);
    return request(method, path, data);
  }
  // 204 = "done, nothing to send back" (e.g. log out)
  const body = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, body);
  return body;
}

const get = (path) => request("GET", path);
const post = (path, data = {}) => request("POST", path, data);
const patch = (path, data) => request("PATCH", path, data);
const del = (path) => request("DELETE", path);

// Turns a 400 reply into messages a form can show:
//   { email: "An account with...", password: "This password is too common.", form: "..." }
// `form` is for problems that aren't about one field ("Wrong email or password.").
export function formErrors(error) {
  if (!(error instanceof ApiError) || !error.data || typeof error.data !== "object") {
    return { form: "Something went wrong. Check your connection and try again." };
  }
  if (error.status === 429) {
    return { form: "Too many tries. Please wait a minute and try again." };
  }
  const messages = {};
  for (const [field, value] of Object.entries(error.data)) {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    const key = field === "non_field_errors" || field === "detail" ? "form" : field;
    messages[key] = messages[key] ? `${messages[key]} ${text}` : text;
  }
  return messages;
}

// ---- Accounts ----

// All three reply with { token, user }. user = { id, name, email, store }
// where store is { name, slug } for sellers, or null.
export const signup = (name, email, password) => post("/auth/signup/", { name, email, password });
export const login = (email, password) => post("/auth/login/", { email, password });
// credential = what Google's button hands us (see GoogleButton.jsx)
export const googleLogin = (credential) => post("/auth/google/", { credential });
export const logout = () => post("/auth/logout/");
// A fresh sandbox seller account: { token, user } (see components/DemoSeller.jsx)
export const startDemoSeller = () => post("/auth/demo-seller/");
export const getMe = () => get("/auth/me/");
// Settings. changes = any of { name, delivery_name, delivery_phone,
// delivery_area, delivery_address }. Both return the updated user.
export const updateMe = (changes) => patch("/auth/me/", changes);
// current = "" for a Google-only account setting its first password
export const changePassword = (current, next) =>
  post("/auth/password/", { current_password: current, new_password: next });

// Help & support: [{ id, topic, topic_label, order, message, status,
// status_label, reply, created_at }], newest first
export const getSupportCases = () => get("/support/cases/");
export const createSupportCase = (data) => post("/support/cases/", data);

// ---- Phone verification ----
// We text a 6-digit code; they type it back. -> { phone, expires_in, dev_code? }
// dev_code only appears in development, where no real SMS is sent.
export const sendPhoneCode = (phone) => post("/auth/phone/send/", { phone });
// -> { phone, verified: true }
export const verifyPhoneCode = (phone, code) => post("/auth/phone/verify/", { phone, code });

// ---- Applying to sell ----
// Nobody opens a store directly: they apply, and a reviewer approves.

// The seller agreement: { version, sections: [{ heading, text }] }
export const getSellerTerms = () => get("/seller-terms/");

// My latest application: { status: "pending" | "approved" | "rejected",
// status_label, store_name, review_note, store_slug, created_at }. 404 if none.
export const getMyApplication = () => get("/seller-application/");

// fields = the form's text values; idPhoto and selfie are JPEG Blobs.
export function applyToSell(fields, idPhoto, selfie) {
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (value !== null && value !== undefined) form.append(key, String(value));
  }
  form.append("id_photo", idPhoto, "id.jpg");
  form.append("selfie", selfie, "selfie.jpg");
  return post("/seller-application/", form);
}

// ---- Seller dashboard: the logged-in seller's own products ----
// product = { name, description, price, image_url, stock, pack_size,
//             pack_unit, category (id or null), is_active }

export const getMyProducts = () => get("/my-store/products/"); // hidden ones too

// New-seller limits and progress to "trusted":
// { trusted, reason, limits: { active_products, open_orders, order_value } or {},
//   usage: { active_products, open_orders }, progress: [{ label, have, need, stars? }],
//   cancel_rate, max_cancel_rate }
export const getMyStanding = () => get("/my-store/standing/");
export const getMyProduct = (id) => get(`/my-store/products/${id}/`);
export const addProduct = (product) => post("/my-store/products/", product);
// changes = only the fields to change, e.g. { stock: 12 }
export const updateProduct = (id, changes) => patch(`/my-store/products/${id}/`, changes);
export const deleteProduct = (id) => del(`/my-store/products/${id}/`);

// Upload a product photo (a JPEG Blob from photos.js) -> { url }
// The form then saves that url as the product's image_url.
export function uploadPhoto(blob) {
  const form = new FormData();
  form.append("photo", blob, "photo.jpg");
  return post("/my-store/photos/", form);
}

// ---- Products ----

// filters = { search, category, in_stock, sort, visits }
// e.g. getProducts({ category: "fresh-produce", sort: "price_low" }, position)
// visits = "ada-cakes:7,tobi-gadgets:1" (StoresContext's visitsParam)
export const getProducts = (filters = {}, position = null) =>
  get(`/products/${query({ ...filters, ...where(position) })}`);

export const getProduct = (id, position = null) =>
  get(`/products/${id}/${query(where(position))}`);

// Fresh details for the products in the cart (prices and stock can change).
export const getProductsByIds = (ids) => get(`/products/${query({ ids: ids.join(",") })}`);

export const getCategories = () => get("/categories/");

// Areas to pick from when the browser can't share location:
// [{ name: "Yaba", state: "Lagos", lat, lng }, ...]
export const getAreas = () => get("/areas/");

// ---- Stores ----

// Stores come back recommended first: best rated, lifted for the stores in
// `visits` (StoresContext's visitsParam).
export const getStores = (position = null, visits = "") =>
  get(`/stores/${query({ ...where(position), visits })}`);

export const getStore = (slug, position = null) =>
  get(`/stores/${slug}/${query(where(position))}`);

export const getStoreProducts = (slug) => get(`/stores/${slug}/products/`);

export const getStoreRatings = (slug) => get(`/stores/${slug}/ratings/`);

// ---- Checkout and orders ----

// Start paying. items = [{ product: id, quantity }], delivery = { delivery_name,
// delivery_phone, delivery_address, delivery_area, delivery_note }
// -> { reference, payment_url, total }. Then send the buyer to payment_url.
export const startCheckout = (items, delivery) => post("/checkout/", { items, ...delivery });

// Back from Paystack: ask the backend to check the payment with Paystack.
// -> { reference, status: "paid" | "awaiting_payment" | "failed", total, orders }
export const verifyCheckout = (reference) =>
  post(`/checkout/${encodeURIComponent(reference)}/verify/`);

// The buyer's paid orders, newest first.
export const getMyOrders = () => get("/orders/");
export const confirmReceived = (orderId) => post(`/orders/${orderId}/received/`);
// Something went wrong: pauses the seller's payout until our team looks at it
export const reportProblem = (orderId, note) => post(`/orders/${orderId}/problem/`, { note });

// Seller income: month = "2026-11" or "" for all time ->
// { month, summary: { orders, units, sales, fees, earnings, paid_out, on_the_way, held,
//   waiting_for_account }, monthly: [{ month, ...same }], products: [{ product, name,
//   is_active, units, sales, earnings, average_price }] }
export const getIncome = (month = "") => get(`/my-store/income/${query({ month })}`);
// Rate the seller of a received order: { service: 1-5, product: 1-5, comment }
export const rateOrder = (orderId, rating) => post(`/orders/${orderId}/rating/`, rating);

// ---- Seller payouts (Paystack split payments) ----

// Nigerian banks: [{ name, code }]
export const getBanks = () => get("/banks/");
// The seller's payout account: { bank_name, bank_code, account_number (masked),
// account_name, name_matches, updated_at }. 404 if none yet.
export const getPayoutAccount = () => get("/my-store/payout-account/");
// Preview whose account it is: -> { account_name, name_matches }
export const checkPayoutAccount = (bank_code, account_number) =>
  post("/my-store/payout-account/check/", { bank_code, account_number });
export const savePayoutAccount = (bank_code, account_number) =>
  request("PUT", "/my-store/payout-account/", { bank_code, account_number });

// Seller: orders to pack and send, and moving them along.
export const getSellerOrders = () => get("/my-store/orders/");
// Seller enters the code the buyer gave them at handover -> order delivered, seller paid
export const confirmDeliveryCode = (orderId, code) =>
  post(`/my-store/orders/${orderId}/confirm-delivery/`, { code });
// status: "dispatched" | "cancelled"
export const updateSellerOrder = (orderId, status) => patch(`/my-store/orders/${orderId}/`, { status });

// ---- Formatting ----

// Prices are whole naira from the backend, e.g. 15000 -> "₦15,000"
export const formatPrice = (amount) => "₦" + amount.toLocaleString("en-NG");

// Counts with thousands separators: 1234 -> "1,234" (missing -> "0")
export const formatCount = (n) => (n ?? 0).toLocaleString("en-NG");

// 0.4 -> "400 m", 2.37 -> "2.4 km", 525.3 -> "525 km"
export const formatDistance = (km) => {
  if (km == null) return "";
  if (km < 1) return `${Math.max(100, Math.round((km * 1000) / 100) * 100)} m`;
  if (km < 20) return `${km.toFixed(1)} km`;
  return `${Math.round(km)} km`;
};
