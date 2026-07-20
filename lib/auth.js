// Session cookie helpers — HMAC-signed, no third-party auth service required.
const crypto = require("crypto");

const COOKIE_NAME = "session";
const MAX_AGE_SECONDS = 30 * 24 * 60 * 60; // 30 days

function parseCookies(cookieHeader) {
  const out = {};
  if (!cookieHeader) return out;
  cookieHeader.split(";").forEach((part) => {
    const idx = part.indexOf("=");
    if (idx < 0) return;
    const k = part.slice(0, idx).trim();
    const v = part.slice(idx + 1).trim();
    if (k) out[k] = decodeURIComponent(v);
  });
  return out;
}

function b64urlEncode(buf) {
  return Buffer.from(buf).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function sign(payloadObj, secret) {
  const b64 = b64urlEncode(JSON.stringify(payloadObj));
  const sig = crypto.createHmac("sha256", secret).update(b64).digest("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64}.${sig}`;
}

function verify(token, secret) {
  if (!token || typeof token !== "string" || !token.includes(".")) return null;
  const [b64, sig] = token.split(".");
  const expected = crypto.createHmac("sha256", secret).update(b64).digest("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  if (!crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected))) return null;
  try {
    const payload = JSON.parse(Buffer.from(b64.replace(/-/g, "+").replace(/_/g, "/"), "base64").toString());
    if (typeof payload.expires !== "number" || payload.expires < Date.now()) return null;
    return payload;
  } catch (e) {
    return null;
  }
}

function issueSessionCookie(user) {
  const secret = process.env.SESSION_SECRET;
  if (!secret) throw new Error("SESSION_SECRET env var not set");
  const token = sign({ user, expires: Date.now() + MAX_AGE_SECONDS * 1000 }, secret);
  return `${COOKIE_NAME}=${token}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${MAX_AGE_SECONDS}`;
}

function clearSessionCookie() {
  return `${COOKIE_NAME}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0`;
}

function verifyRequest(req) {
  const secret = process.env.SESSION_SECRET;
  if (!secret) return null;
  const cookies = parseCookies(req.headers.cookie || "");
  return verify(cookies[COOKIE_NAME], secret);
}

module.exports = { parseCookies, issueSessionCookie, clearSessionCookie, verifyRequest };
