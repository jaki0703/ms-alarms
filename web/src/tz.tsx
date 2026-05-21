import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type TzCtx = {
  tz: string; // "" = browser local
  setTz: (tz: string) => void;
};

const Ctx = createContext<TzCtx | null>(null);
const STORAGE_KEY = "ms-alarms-tz";

export const TZ_OPTIONS: { value: string; label: string }[] = [
  { value: "Europe/Zagreb", label: "Zagreb" },
  { value: "Asia/Jakarta", label: "Jakarta" },
  { value: "America/Bogota", label: "Bogota" },
  { value: "Europe/Dublin", label: "Dublin" },
  { value: "Africa/Cairo", label: "Cairo" },
];

const DEFAULT_TZ = TZ_OPTIONS[0].value;

export function TzProvider({ children }: { children: ReactNode }) {
  const [tz, setTzState] = useState<string>(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    // Drop any persisted value that isn't in the current allowed list (e.g. an
    // earlier "" / "UTC" / "Asia/Manila" pick from the previous build).
    if (saved && TZ_OPTIONS.some((o) => o.value === saved)) return saved;
    return DEFAULT_TZ;
  });
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, tz);
  }, [tz]);
  return <Ctx.Provider value={{ tz, setTz: setTzState }}>{children}</Ctx.Provider>;
}

export function useTz(): TzCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useTz must be used inside TzProvider");
  return ctx;
}

export function formatInTz(iso: string, tz: string): string {
  // Defensively assume UTC if the API ever forgets to include Z/+offset.
  const parsable = /[zZ]|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : iso + "Z";
  const d = new Date(parsable);
  return d.toLocaleString([], {
    timeZone: tz || undefined, // undefined = browser local
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}
