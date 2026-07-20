// POST /api/login  { password: string }
// Verifies against LOGIN_PASSWORD_HASH env var (bcrypt), issues a signed session cookie.
const bcrypt = require("bcryptjs");
const { issueSessionCookie } = require("../lib/auth");

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ error: "Method not allowed" });
  }

  let body = req.body;
  if (typeof body === "string") {
    try { body = JSON.parse(body); } catch { body = {}; }
  }

  const { password } = body || {};
  if (!password || typeof password !== "string") {
    return res.status(400).json({ error: "Password required" });
  }

  const hash = process.env.LOGIN_PASSWORD_HASH;
  if (!hash) {
    return res.status(500).json({ error: "Server not configured (LOGIN_PASSWORD_HASH missing)" });
  }

  const ok = await bcrypt.compare(password, hash);
  if (!ok) {
    // small delay to slow down brute force
    await new Promise((r) => setTimeout(r, 500));
    return res.status(401).json({ error: "Wrong password" });
  }

  const cookie = issueSessionCookie("karthick");
  res.setHeader("Set-Cookie", cookie);
  return res.status(200).json({ ok: true });
};
