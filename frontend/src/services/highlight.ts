/** Finds a task's source sentence inside the email body so it can be highlighted. */

export interface Part {
  text: string;
  mark: boolean;
}

const escape = (word: string) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Exact text first, then the same words with any spacing, since the body may wrap lines differently. */
export function locateSentence(body: string, sentence: string): [number, number] | null {
  const text = sentence.trim();
  if (!text) return null;
  const direct = body.indexOf(text);
  if (direct >= 0) return [direct, direct + text.length];
  const words = text.split(/\s+/);
  const found = new RegExp(words.map(escape).join("\\s+")).exec(body);
  return found ? [found.index, found.index + found[0].length] : null;
}

/** The body in up to three parts, with the sentence marked. The sentence is not found: one unmarked part. */
export function segmentBody(body: string, sentence: string | null): Part[] {
  const range = sentence ? locateSentence(body, sentence) : null;
  if (!range) return [{ text: body, mark: false }];
  const [start, end] = range;
  return [
    { text: body.slice(0, start), mark: false },
    { text: body.slice(start, end), mark: true },
    { text: body.slice(end), mark: false },
  ].filter(part => part.text);
}
