// GET /api/applied  → returns applied.json from private GitHub repo
// POST /api/applied { ids: string[] }  → replaces applied.json in private repo
// Requires authenticated session. Uses PAT with contents:write on private repo.
const { verifyRequest } = require("../lib/auth");

const APPLIED_PATH = "applied.json";

async function getFile(owner, repo, token) {
  const url = `https://api.github.com/repos/${owner}/${repo}/contents/${APPLIED_PATH}`;
  const r = await fetch(url, {
    headers: { Authorization: `Bearer ${token}`, "User-Agent": "scholarships-app" },
  });
  if (r.status === 404) return { sha: null, content: { applied: [], last_updated: null } };
  if (!r.ok) throw new Error(`GitHub GET failed: ${r.status}`);
  const data = await r.json();
  const decoded = Buffer.from(data.content, "base64").toString("utf-8");
  return { sha: data.sha, content: JSON.parse(decoded) };
}

async function putFile(owner, repo, token, sha, contentObj) {
  const url = `https://api.github.com/repos/${owner}/${repo}/contents/${APPLIED_PATH}`;
  const payload = {
    message: "Update applied list from dashboard",
    content: Buffer.from(JSON.stringify(contentObj, null, 2)).toString("base64"),
  };
  if (sha) payload.sha = sha;
  const r = await fetch(url, {
    method: "PUT",
    headers: {
      Authorization: `Bearer ${token}`,
      "User-Agent": "scholarships-app",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const errText = await r.text();
    throw new Error(`GitHub PUT failed: ${r.status} ${errText}`);
  }
}

module.exports = async (req, res) => {
  const session = verifyRequest(req);
  if (!session) return res.status(401).json({ error: "Unauthorized" });

  const owner = process.env.GITHUB_OWNER;
  const repo = process.env.PRIVATE_REPO;
  const token = process.env.GITHUB_PAT;
  if (!owner || !repo || !token) {
    return res.status(500).json({ error: "Server not configured" });
  }

  try {
    if (req.method === "GET") {
      const { content } = await getFile(owner, repo, token);
      return res.status(200).json(content);
    }
    if (req.method === "POST") {
      let body = req.body;
      if (typeof body === "string") { try { body = JSON.parse(body); } catch { body = {}; } }
      const ids = Array.isArray(body?.ids) ? body.ids : [];
      const { sha } = await getFile(owner, repo, token);
      await putFile(owner, repo, token, sha, {
        applied: ids,
        last_updated: new Date().toISOString().slice(0, 10),
      });
      return res.status(200).json({ ok: true });
    }
    res.setHeader("Allow", "GET, POST");
    return res.status(405).json({ error: "Method not allowed" });
  } catch (e) {
    return res.status(500).json({ error: e.message });
  }
};
