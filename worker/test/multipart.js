// Shared by the photo tests and the processing-time measurement: builds a multipart request the way
// the form sends one, and photo-sized files that start with a real JPEG or PNG header.
export const JPEG_HEADER = Uint8Array.from([0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00]);
export const PNG_HEADER = Uint8Array.from([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]);

// A file of `size` bytes: the header, then bytes that do not repeat (a seeded generator, so runs match).
export function photo(header, size, seed) {
  const bytes = new Uint8Array(Math.floor(size));
  let state = seed * 2654435761 >>> 0;
  for (let i = header.length; i < bytes.length; i += 1) {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    bytes[i] = state >>> 24;
  }
  bytes.set(header.slice(0, bytes.length));
  return bytes;
}

/*
 * payload: the JSON the form sends, or null to leave the field out.
 * files:   { slot: [bytes, ...] }.
 * options: origin; name and type to give every file; length false to leave out Content-Length.
 */
export async function multipartRequest(payload, files, options = {}) {
  const form = new FormData();
  if (payload !== null) form.append('payload', JSON.stringify(payload));
  for (const [slot, list] of Object.entries(files)) {
    list.forEach((bytes, i) => {
      form.append(slot, new Blob([bytes], { type: options.type || 'application/octet-stream' }), options.name || `${slot}-${i}`);
    });
  }
  const encoded = new Response(form);
  const body = new Uint8Array(await encoded.arrayBuffer());
  const headers = { 'Content-Type': encoded.headers.get('Content-Type'), Origin: options.origin || 'https://soterasdigital.com' };
  if (options.length !== false) headers['Content-Length'] = String(body.length);
  return new Request('https://forms.soterasdigital.com/book', { method: 'POST', headers, body });
}
