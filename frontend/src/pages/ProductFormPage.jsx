// /dashboard/products/new   add a product
// /dashboard/products/:id   edit (or delete) one of your products
//
// Photos: the seller uploads one (from their phone camera or gallery), we
// shrink it in the browser (photos.js) and upload it straight away, and
// its link goes in image_url. Pasting a link to a photo also works.
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  addProduct, deleteProduct, formErrors, formatPrice, getCategories, getMyProduct,
  updateProduct, uploadPhoto,
} from "../api.js";
import { preparePhoto } from "../photos.js";
import { Field } from "./AuthPage.jsx";

const EMPTY = {
  name: "",
  category: "",
  price: "",
  stock: "",
  pack_size: "1",
  pack_unit: "",
  description: "",
  image_url: "",
  is_active: true,
};

// Form boxes hold text; the backend wants numbers (or null when empty).
const toNumber = (text) => (String(text).trim() === "" ? null : Number(text));

export default function ProductFormPage() {
  const { id } = useParams(); // undefined when adding
  const editing = Boolean(id);
  const navigate = useNavigate();

  const [form, setForm] = useState(EMPTY);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(editing);
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);
  const [photoBroken, setPhotoBroken] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [photoError, setPhotoError] = useState(null);

  useEffect(() => {
    getCategories().then(setCategories).catch(() => {});
  }, []);

  // Editing: fill the form with the product as it is now.
  useEffect(() => {
    if (!editing) return;
    getMyProduct(id)
      .then((p) =>
        setForm({
          name: p.name,
          category: p.category ?? "",
          price: String(p.price),
          stock: String(p.stock),
          pack_size: String(p.pack_size),
          pack_unit: p.pack_unit,
          description: p.description,
          image_url: p.image_url,
          is_active: p.is_active,
        })
      )
      .catch(() => setErrors({ form: "Product not found." }))
      .finally(() => setLoading(false));
  }, [editing, id]);

  const set = (field) => (e) => {
    const value = e.target.type === "checkbox" ? e.target.checked : e.target.value;
    setForm((f) => ({ ...f, [field]: value }));
    if (field === "image_url") setPhotoBroken(false);
  };

  async function handleSubmit(e) {
    e.preventDefault();
    setSending(true);
    setErrors({});
    const product = {
      ...form,
      name: form.name.trim(),
      image_url: form.image_url.trim(),
      category: form.category === "" ? null : Number(form.category),
      price: toNumber(form.price),
      stock: toNumber(form.stock) ?? 0,
      pack_size: toNumber(form.pack_size) ?? 1,
    };
    try {
      if (editing) await updateProduct(id, product);
      else await addProduct(product);
      navigate("/dashboard");
    } catch (error) {
      setErrors(formErrors(error));
      setSending(false);
    }
  }

  // A photo was picked: shrink it here, upload it, and use its new link.
  // The product itself is only saved when the seller presses Save.
  async function handlePhotoPicked(e) {
    const file = e.target.files[0];
    e.target.value = ""; // so picking the same file again still works
    if (!file) return;
    setPhotoError(null);
    setUploading(true);
    try {
      const photo = await preparePhoto(file);
      const { url } = await uploadPhoto(photo);
      setForm((f) => ({ ...f, image_url: url }));
      setPhotoBroken(false);
    } catch (error) {
      // Our own messages (from preparePhoto) or the backend's
      setPhotoError(error.data ? formErrors(error).photo ?? formErrors(error).form : error.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete() {
    if (!window.confirm(`Delete "${form.name}" for good? To stop selling it for now, hide it instead.`)) {
      return;
    }
    setSending(true);
    try {
      await deleteProduct(id);
      navigate("/dashboard");
    } catch (error) {
      setErrors(formErrors(error));
      setSending(false);
    }
  }

  if (loading) return <p className="muted">Loading...</p>;

  const packSize = toNumber(form.pack_size);
  const price = toNumber(form.price);

  return (
    <div className="form-page">
      <form className="form-card wide" onSubmit={handleSubmit} noValidate>
        <Link to="/dashboard" className="back-link">
          ← Seller dashboard
        </Link>
        <h1>{editing ? "Edit product" : "Add a product"}</h1>

        <Field label="Product name" error={errors.name} hint="For example: Chocolate Cake (8 inch)">
          <input value={form.name} onChange={set("name")} maxLength={150} required />
        </Field>

        <Field label="Category" error={errors.category}>
          <select value={form.category} onChange={set("category")}>
            <option value="">No category</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </Field>

        <div className="field-row">
          <Field label="Price (₦)" error={errors.price} hint="Whole naira, for one pack">
            <input
              type="number"
              inputMode="numeric"
              min="1"
              step="1"
              value={form.price}
              onChange={set("price")}
              required
            />
          </Field>
          <Field label="In stock" error={errors.stock} hint="How many packs you have">
            <input
              type="number"
              inputMode="numeric"
              min="0"
              step="1"
              value={form.stock}
              onChange={set("stock")}
            />
          </Field>
        </div>

        <div className="field-row">
          <Field label="Items in one pack" error={errors.pack_size} hint="1 if sold one by one">
            <input
              type="number"
              inputMode="numeric"
              min="1"
              step="1"
              value={form.pack_size}
              onChange={set("pack_size")}
            />
          </Field>
          <Field label="What's in the pack" error={errors.pack_unit} hint="For example: meat pies">
            <input value={form.pack_unit} onChange={set("pack_unit")} maxLength={40} />
          </Field>
        </div>
        {packSize > 1 && price > 0 && (
          <p className="muted field-hint">
            Buyers see: {formatPrice(price)} for {packSize} {form.pack_unit || "items"}
            {" "}({formatPrice(Math.round(price / packSize))} each)
          </p>
        )}

        <Field label="Description (optional)" error={errors.description}>
          <textarea
            value={form.description}
            onChange={set("description")}
            rows={4}
            placeholder="Size, ingredients, colours, how long it keeps..."
          />
        </Field>

        <div className="field">
          <span className="field-label">Photo</span>
          <span className="field-hint">
            Use your own photo of the real item, so buyers know exactly what they'll get.
          </span>

          <div className="photo-picker">
            <div className="photo-preview">
              {uploading ? (
                <span>Uploading...</span>
              ) : form.image_url.trim() && !photoBroken ? (
                <img src={form.image_url.trim()} alt="Product photo" onError={() => setPhotoBroken(true)} />
              ) : (
                <span>{photoBroken ? "Can't show this photo" : "No photo yet"}</span>
              )}
            </div>

            <div className="photo-actions">
              {/* The real file input is hidden; the label is the button.
                  accept="image/*" lets phones offer the camera or gallery. */}
              <label className={uploading || sending ? "button small disabled" : "button small"}>
                {form.image_url ? "Change photo" : "Upload photo"}
                <input
                  type="file"
                  accept="image/*"
                  className="visually-hidden"
                  onChange={handlePhotoPicked}
                  disabled={uploading || sending}
                />
              </label>
              {form.image_url && !uploading && (
                <button
                  type="button"
                  className="link-button remove"
                  onClick={() => {
                    setForm((f) => ({ ...f, image_url: "" }));
                    setPhotoBroken(false);
                  }}
                >
                  Remove photo
                </button>
              )}
            </div>
          </div>
          {(photoError || errors.image_url) && (
            <span className="field-error" role="alert">{photoError || errors.image_url}</span>
          )}

          <details className="photo-link">
            <summary>Or paste a link to a photo</summary>
            <input
              type="url"
              inputMode="url"
              value={form.image_url}
              onChange={set("image_url")}
              placeholder="https://..."
              aria-label="Photo link"
            />
          </details>
        </div>

        <label className="check-field">
          <input type="checkbox" checked={form.is_active} onChange={set("is_active")} />
          <span>
            Show to buyers
            <span className="field-hint"> Untick to hide it without deleting it.</span>
          </span>
        </label>
        {/* e.g. the new-seller limit on how many products can show at once */}
        {errors.is_active && <p className="field-error" role="alert">{errors.is_active}</p>}

        {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}

        <div className="form-buttons">
          <button className="button" disabled={sending || uploading}>
            {sending ? "Saving..." : editing ? "Save changes" : "Add product"}
          </button>
          {editing && (
            <button type="button" className="link-button danger" onClick={handleDelete} disabled={sending}>
              Delete product
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
