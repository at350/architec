/** Keeps a limited number of values in memory, each for a limited time. */
export class ExpiringCache<T> {
  private readonly entries = new Map<string, { value: T; expiresAt: number }>();
  private readonly maxEntries: number;
  private readonly lifetimeMs: number;

  constructor(maxEntries: number, lifetimeMs: number) {
    this.maxEntries = maxEntries;
    this.lifetimeMs = lifetimeMs;
  }

  get(key: string, now = Date.now()): T | undefined {
    const entry = this.entries.get(key);
    if (entry && entry.expiresAt <= now) {
      this.entries.delete(key);
      return undefined;
    }
    return entry?.value;
  }

  set(key: string, value: T, now = Date.now()) {
    this.entries.delete(key);
    if (this.entries.size >= this.maxEntries) {
      // A Map keeps the sequence of its keys, so the first one is the oldest.
      this.entries.delete(this.entries.keys().next().value!);
    }
    this.entries.set(key, { value, expiresAt: now + this.lifetimeMs });
  }
}
