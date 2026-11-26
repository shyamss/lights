// Request text rules: plain words only. No code, markup, links or unusual symbols.
export const MIN_LEN = 5;
export const MAX_LEN = 400;

// letters, marks, digits, spaces, everyday punctuation, emoji
const ALLOWED = /^[\p{L}\p{M}\p{N} .,!?'"‘’“”:;()&\/%+#\-–—\p{Extended_Pictographic}‍️]*$/u;
// code-shaped text: calls like f( or a.b(, dotted names like os.system, statements like "import x"
const CODE = /([A-Za-z_]\w*\(|[A-Za-z_]\w*\.[A-Za-z_]\w{2,}|\b(import|from|def|class|lambda|exec|eval|sudo|rm)\s+[\w-]+\s*(;|$|\b(as|import)\b)|;\s*\w+\s*\()/;
const LINK = /(https?:|www\.|:\/\/|\.(com|net|org|io|ai|dev|app|xyz)\b)/i;

/** Returns {ok: true, text} or {ok: false, error} with a plain-language error. */
export function checkPrompt(raw) {
  if (typeof raw !== "string") return { ok: false, error: "Please describe the animation you would like." };
  const text = raw.normalize("NFKC").replace(/\s+/g, " ").trim();
  if (text.length < MIN_LEN) return { ok: false, error: "Please write a few more words." };
  if (text.length > MAX_LEN) return { ok: false, error: `Please keep it under ${MAX_LEN} characters.` };
  if (LINK.test(text)) return { ok: false, error: "Please leave out links." };
  if (CODE.test(text)) return { ok: false, error: "Please describe it in plain words, without code." };
  if (!ALLOWED.test(text)) {
    return { ok: false, error: "Please use plain words only. Symbols like < > { } [ ] = ` $ @ \\ | aren't allowed." };
  }
  return { ok: true, text };
}

export const NAME_MAX = 40;
const NAME_OK = /^[\p{L}\p{M}][\p{L}\p{M} .'’\-]*$/u;

/** Optional display name: letters, spaces, . ' - only. Returns {ok, name|null} or {ok: false, error}. */
export function checkName(raw) {
  const name = String(raw ?? "").normalize("NFKC").replace(/\s+/g, " ").trim();
  if (!name) return { ok: true, name: null };
  if (name.length > NAME_MAX) return { ok: false, error: `Please keep your name under ${NAME_MAX} characters.` };
  if (!NAME_OK.test(name)) return { ok: false, error: "Please use only letters, spaces, apostrophes, dots or hyphens in your name." };
  return { ok: true, name };
}
