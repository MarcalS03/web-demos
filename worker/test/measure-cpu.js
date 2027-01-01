// Measures the processing time of a detailed request with nine photos (1 main, 6 gallery, 1 logo, 1 menu),
// the most the form can send, against the free plan's limit of 10 ms per request.
//   node test/measure-cpu.js
// This runs the handler under Node with a stand-in for the email binding, so it counts the Worker's own
// work: reading the parts, checking each photo and building the message. Cloudflare's own CPU time
// for the deployed Worker comes from `npx wrangler tail` (see README.md).
import { handleRequest } from '../src/handler.js';
import { DETAILED } from './sample.js';
import { multipartRequest, photo, JPEG_HEADER, PNG_HEADER } from './multipart.js';

const ENV = {
  ALLOWED_ORIGIN: 'https://soterasdigital.com',
  FROM_ADDRESS: 'website@forms.soterasdigital.com',
  TO_ADDRESS: 'hello@soterasdigital.com',
};
const LIMIT_MS = 10;
const RUNS = 30;
// The form shrinks each photo to at most a ninth of the 10 MB total.
const SIZE = Math.floor((10 * 1024 * 1024) / 9);

const files = {
  main: [photo(JPEG_HEADER, SIZE, 1)],
  gallery: Array.from({ length: 6 }, (_, i) => photo(JPEG_HEADER, SIZE, 2 + i)),
  logo: [photo(PNG_HEADER, SIZE, 8)],
  menu: [photo(JPEG_HEADER, SIZE, 9)],
};
const payload = { answers: { ...DETAILED, pages: [...DETAILED.pages, 'Food or drinks menu'] }, website: '', elapsed: 900000 };
const deps = { send: async () => {}, sendWithPhotos: async () => {}, now: () => new Date(), messageId: () => 'id' };

const times = [];
for (let run = 0; run < RUNS + 3; run += 1) {
  const request = await multipartRequest(payload, files);
  const before = process.cpuUsage();
  const response = await handleRequest(request, ENV, deps);
  const used = process.cpuUsage(before);
  if (response.status !== 200) throw new Error(`Request refused: ${response.status} ${await response.text()}`);
  // The first runs warm the code up, as a Worker that has served a request already is.
  if (run >= 3) times.push((used.user + used.system) / 1000);
}
times.sort((a, b) => a - b);
const median = times[Math.floor(times.length / 2)];
console.log(`9 photos, ${(SIZE * 9 / 1048576).toFixed(1)} MB: median ${median.toFixed(2)} ms, worst ${times.at(-1).toFixed(2)} ms of ${RUNS} runs (limit ${LIMIT_MS} ms)`);
process.exitCode = median <= LIMIT_MS ? 0 : 1;
