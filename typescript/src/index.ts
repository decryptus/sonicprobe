/** Decoders for JSON boundaries. Never include supplied values in errors. */
export function record(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== 'object' ||
      ![null, Object.prototype].includes(Object.getPrototypeOf(value))) {
    throw new TypeError('expected_record');
  }
  return value as Record<string, unknown>;
}

export function text(value: unknown, maxLength = 256): string {
  if (!Number.isSafeInteger(maxLength) || maxLength < 1 ||
      typeof value !== 'string' || !value.trim() || value.length > maxLength) {
    throw new TypeError('invalid_text');
  }
  return value;
}

export function uniqueBy<T>(rows: readonly T[], key: (row: T) => string): Map<string,T> {
  const index = new Map<string,T>();
  for (const row of rows) {
    const id = text(key(row));
    if (index.has(id)) throw new TypeError('duplicate_key');
    index.set(id, row);
  }
  return index;
}

const FIELD = /\{([a-zA-Z_][a-zA-Z_0-9]*)\}/g;
const BRACES = /[{}]/;
type Catalog = Readonly<Record<string, string>>;
type Values = Readonly<Record<string, string | number>>;

function signature(message: string): string {
  if (BRACES.test(message.replace(FIELD, ''))) throw new TypeError('invalid_placeholder');
  return Array.from(message.matchAll(FIELD), m => m[1]).sort().join(',');
}

function readCatalog(raw: unknown) {
  return new Map(Object.entries(record(raw)).map(([key, value]) =>
    [text(key), text(value, 16384)] as const));
}

/** Use in CI on every complete locale before applying fallback. */
export function checkCatalog(english: Catalog, candidate: unknown): void {
  const source = readCatalog(english);
  const target = readCatalog(candidate);
  if (!source.size || source.size !== target.size) throw new TypeError('catalog_keys');
  for (const [key, value] of source) {
    const other = target.get(key);
    if (!other || signature(value) !== signature(other)) throw new TypeError('catalog_mismatch');
  }
}

/** Bind an optional locale to a private snapshot of the English messages. */
export function translator<T extends Catalog>(english: T, locale?: unknown) {
  checkCatalog(english, english);
  const messages = readCatalog(english);
  if (locale !== undefined) {
    for (const [key, value] of readCatalog(locale)) {
      const base = messages.get(key);
      if (!base || signature(base) !== signature(value)) throw new TypeError('catalog_mismatch');
      messages.set(key, value);
    }
  }
  return (key: keyof T & string, values: Values = {}): string => {
    const template = messages.get(key);
    if (!template) throw new TypeError('unknown_message');
    return template.replace(FIELD, (_, field: string) => {
      const value = values[field];
      if (!Object.hasOwn(values, field) ||
          (typeof value !== 'string' && !Number.isFinite(value))) throw new TypeError('missing_value');
      return String(value);
    });
  };
}

/** Decode an own JSON property without reading inherited defaults. */
export function field<T>(value: unknown, key: string, decode: (raw: unknown) => T): T {
  const row = record(value);
  if (!Object.hasOwn(row, key)) throw new TypeError('missing_field');
  return decode(row[key]);
}

/** Validate the size before invoking the decoder, independently of its signature. */
export function list<T>(value: unknown, decode: (raw: unknown) => T, limit: number): T[] {
  if (!Number.isSafeInteger(limit) || limit < 0 || !Array.isArray(value) || value.length > limit) {
    throw new TypeError('invalid_list');
  }
  const result: T[] = [];
  for (let i = 0; i < value.length; i++) {
    if (!Object.hasOwn(value, i)) throw new TypeError('invalid_list');
    result.push(decode(value[i]));
  }
  return result;
}

const MARKS = /\p{M}+/gu;
const SPACES = /\s+/u;

function fold(value: string) {
  return value.normalize('NFD').toLowerCase().replace(MARKS, '');
}

/** Plain-text display search only. Preserve identifiers and original labels. */
export function searchTerms(query: string): (...labels: string[]) => boolean {
  const terms = fold(query).split(SPACES).filter(Boolean);
  return (...labels) => {
    const fields = labels.map(fold);
    return terms.every(term => fields.some(label => label.includes(term)));
  };
}
