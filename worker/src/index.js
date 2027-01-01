/*
 * The Worker's entry point: wires the request handler to Cloudflare's email binding.
 * Everything else lives in handler.js and message.js, which run and test without Cloudflare.
 */
import { EmailMessage } from 'cloudflare:email';
import { handleRequest } from './handler.js';

export default {
  fetch(request, env) {
    return handleRequest(request, env, {
      send: (from, to, raw) => env.BRIEF_EMAIL.send(new EmailMessage(from, to, raw)),
      sendWithPhotos: (message) => env.BRIEF_EMAIL.send(message),
      now: () => new Date(),
      messageId: () => crypto.randomUUID(),
    });
  },
};
