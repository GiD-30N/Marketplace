// Gets a seller's photo ready to upload, in the browser, before sending it.
//
// Phone photos are often 3-8 MB. We redraw them at most 1600 pixels wide
// or tall and save them as JPEG, which is usually 200-500 KB: cheaper on
// mobile data, faster for buyers, and still sharp on any screen.
//
// Redrawing also drops the photo's hidden data (EXIF), such as the GPS
// spot where it was taken. The backend checks for that too (store/photos.py).

const MAX_SIDE = 1600;
const QUALITY = 0.85; // 0-1; 0.85 looks the same as the original to the eye

// Open the photo as something we can draw. Phones store photos sideways
// with a note saying "rotate me"; "from-image" follows that note.
async function decode(file) {
  if ("createImageBitmap" in window) {
    try {
      return await createImageBitmap(file, { imageOrientation: "from-image" });
    } catch {
      // fall through to the older way
    }
  }
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    return img;
  } finally {
    URL.revokeObjectURL(url);
  }
}

// file (from <input type="file">) -> a JPEG Blob ready to upload
export async function preparePhoto(file) {
  if (!file.type.startsWith("image/")) {
    throw new Error("That file isn't a photo. Choose a JPG, PNG or WebP picture.");
  }

  let picture;
  try {
    picture = await decode(file);
  } catch {
    // Usually an iPhone HEIC photo on a browser that can't open them.
    throw new Error(
      "This browser can't open that photo type. Choose a JPG or PNG, or set your phone camera to \"Most Compatible\"."
    );
  }

  const width = picture.width;
  const height = picture.height;
  const scale = Math.min(1, MAX_SIDE / Math.max(width, height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);

  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#ffffff"; // see-through PNGs get a white background, not black
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close?.();

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", QUALITY));
  if (!blob) throw new Error("Could not prepare that photo. Try another one.");
  return blob;
}
