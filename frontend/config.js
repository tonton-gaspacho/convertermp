// Configuration par défaut du backend Full Converter.
// Remplacez PRODUCTION_BACKEND_URL par l'URL de votre service Render / Railway / Fly.io.
export const APP_CONFIG = {
  LOCAL_BACKEND_URL: "http://localhost:8000",
  PRODUCTION_BACKEND_URL: "https://full-converter-backend.onrender.com",
  STORAGE_KEY_BACKEND_URL: "full_converter_backend_url",
};

export function getDefaultBackendUrl() {
  const host = window.location.hostname;
  if (host === "localhost" || host === "127.0.0.1") {
    return APP_CONFIG.LOCAL_BACKEND_URL;
  }
  return APP_CONFIG.PRODUCTION_BACKEND_URL;
}
