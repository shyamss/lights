// Enforce byte limits while reading, even without a trustworthy Content-Length.
export class RequestBodyError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}
export async function readText(request, limit) {
  if (Number(request.headers.get('content-length')) > limit) {
    throw new RequestBodyError('Request body is too large.', 413);
  }
  if (!request.body) return '';
  const reader = request.body.getReader();
  const decoder = new TextDecoder('utf-8', {fatal:true});
  let size = 0, result = '';
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) {
        await reader.cancel();
        throw new RequestBodyError('Request body is too large.', 413);
      }
      result += decoder.decode(value, {stream:true});
    }
    return result + decoder.decode();
  } catch (error) {
    if (error instanceof TypeError) throw new RequestBodyError('Invalid request body.', 400);
    throw error;
  } finally {
    reader.releaseLock();
  }
}
export async function readForm(request, limit) {
  if (!(request.headers.get('content-type') || '').toLowerCase().startsWith('application/x-www-form-urlencoded')) {
    throw new RequestBodyError('Use the form on this page.', 415);
  }
  return new URLSearchParams(await readText(request, limit));
}
