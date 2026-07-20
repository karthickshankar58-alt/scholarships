// Usage: node scripts/hash-password.js
// Prompts for a password and prints a bcrypt hash to paste as LOGIN_PASSWORD_HASH in Vercel.
const bcrypt = require("bcryptjs");
const readline = require("readline");

const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: true });

// Simple prompt (visible; okay for one-time setup on your own laptop)
rl.question("Enter the password you want to use to log in: ", async (password) => {
  if (!password || password.length < 8) {
    console.error("Password must be at least 8 characters.");
    process.exit(1);
  }
  const hash = await bcrypt.hash(password, 10);
  console.log("\n--- COPY THE VALUE BELOW ---");
  console.log(hash);
  console.log("--- END ---\n");
  console.log("Paste this as the value of LOGIN_PASSWORD_HASH in Vercel Environment Variables.");
  console.log("Also generate a SESSION_SECRET with:  node -e \"console.log(require('crypto').randomBytes(32).toString('hex'))\"");
  rl.close();
});
