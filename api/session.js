// GET /api/session — returns { authenticated: boolean, user?: string }
const { verifyRequest } = require("../lib/auth");

module.exports = (req, res) => {
  const session = verifyRequest(req);
  if (!session) return res.status(200).json({ authenticated: false });
  return res.status(200).json({ authenticated: true, user: session.user });
};
