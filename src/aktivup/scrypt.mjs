// В Python от Cloudflare нет hashlib.scrypt. Ответ строкой: Buffer из Node.js Python не принимает.
import { scryptSync } from "node:crypto";

export const scrypt = (password, salt, n, r, p, maxmem) =>
  scryptSync(password, salt, 64, { N: n, r, p, maxmem }).toString("hex");
