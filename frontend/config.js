// Configuration du backend Full Converter (mode application locale PC).
export const APP_CONFIG = {
  LOCAL_BACKEND_URL: "http://127.0.0.1:8000",
  PRODUCTION_BACKEND_URL: "https://convertermp-backend.onrender.com",
  STORAGE_KEY_BACKEND_URL: "full_converter_backend_url",
};

export function getDefaultBackendUrl() {
  const host = window.location.hostname;
  if (host === "localhost" || host === "127.0.0.1") {
    if (window.location.port === "8000") {
      return window.location.origin;
    }
    return APP_CONFIG.LOCAL_BACKEND_URL;
  }
  return APP_CONFIG.PRODUCTION_BACKEND_URL;
}
