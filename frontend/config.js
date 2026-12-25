"use strict";

// Your Render backend (no slash at the end).
const RENDER_BACKEND_URL = "https://ai-face-detector-iby8.onrender.com";

// On Render itself and on your own PC the page and the API share one address.
// Everywhere else (Cloudflare) the URL above is used.
window.FACE_API_URL = /(\.onrender\.com|^localhost|^127\.0\.0\.1)$/.test(location.hostname)
  ? ""
  : RENDER_BACKEND_URL;
