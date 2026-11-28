// Takes a live selfie with the device's front camera, for checking who a
// seller is. A reviewer compares it with their ID photo.
//
// It shows an instruction ("Hold up 3 fingers") that changes every time.
// A photo stolen from someone's social media won't follow it.
//
// The camera picture stays on this device until the application is sent.
// If the browser can't open the camera, the phone's camera app is used instead.
import { useEffect, useRef, useState } from "react";

const MAX_SIDE = 1280;

export default function SelfieCamera({ challenge, photo, onPhoto }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [state, setState] = useState("off"); // off | starting | live | blocked
  // True once the camera picture is actually showing. Before that a photo
  // would be empty, so "Take photo" stays disabled (it used to do nothing).
  const [ready, setReady] = useState(false);
  const [preview, setPreview] = useState(null);

  // Connect the camera to the <video> once it's on the page.
  useEffect(() => {
    if (state === "live" && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [state]);

  // Show the taken photo (and tidy up the old preview link).
  useEffect(() => {
    if (!photo) return setPreview(null);
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  const stop = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  };
  useEffect(() => stop, []); // turn the camera off when leaving the page

  async function start() {
    onPhoto(null);
    if (!navigator.mediaDevices?.getUserMedia) return setState("blocked");
    setState("starting");
    setReady(false);
    try {
      streamRef.current = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 } },
        audio: false,
      });
      setState("live"); // the effect above connects it to the <video>
    } catch {
      setState("blocked");
    }
  }

  function capture() {
    const video = videoRef.current;
    if (!video?.videoWidth) return;
    const scale = Math.min(1, MAX_SIDE / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        stop();
        setState("off");
        onPhoto(blob);
      },
      "image/jpeg",
      0.88
    );
  }

  return (
    <div className="selfie">
      <p className="selfie-challenge">
        In your selfie: <strong>{challenge}</strong>
      </p>

      <div className="selfie-frame">
        {state === "live" ? (
          // Shown mirrored (like a mirror); the saved photo isn't.
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            className="selfie-video"
            onLoadedData={() => setReady(true)}
          />
        ) : preview ? (
          <img src={preview} alt="Your selfie" />
        ) : (
          <span className="muted">
            {state === "starting" ? "Opening camera..." : "Your face, clearly lit, looking at the camera"}
          </span>
        )}
      </div>

      <div className="selfie-buttons">
        {state === "live" ? (
          <button type="button" className="button small" onClick={capture} disabled={!ready}>
            {ready ? "Take photo" : "Starting camera..."}
          </button>
        ) : (
          <button type="button" className="button small" onClick={start} disabled={state === "starting"}>
            {photo ? "Retake" : "Open camera"}
          </button>
        )}
      </div>

      {state === "blocked" && (
        <div className="selfie-fallback">
          <p className="field-error">
            We couldn't open your camera here. Allow camera access for this site, or take the selfie
            with your phone's camera:
          </p>
          {/* capture="user": phones open the front camera directly */}
          <label className="button small secondary">
            Take selfie with camera app
            <input
              type="file"
              accept="image/*"
              capture="user"
              className="visually-hidden"
              onChange={(e) => {
                const file = e.target.files[0];
                if (file) {
                  setState("off");
                  onPhoto(file);
                }
              }}
            />
          </label>
        </div>
      )}
    </div>
  );
}
