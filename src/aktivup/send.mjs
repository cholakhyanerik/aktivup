// Письмо через Cloudflare. Из Python его не отправить: там send у объектов JavaScript значит другое.
import { env } from "cloudflare:workers";

export const send = async (sender, to, subject, text) => {
  await env.EMAIL.send({ from: { email: sender, name: "aktivup" }, to, subject, text });
};
