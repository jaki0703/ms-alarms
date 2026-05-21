import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type UserCtx = {
  userId: string;
  setUserId: (id: string) => void;
};

const Ctx = createContext<UserCtx | null>(null);

const STORAGE_KEY = "ms-alarms-user";

export function UserProvider({ children }: { children: ReactNode }) {
  const [userId, setUserIdState] = useState<string>(() => {
    return localStorage.getItem(STORAGE_KEY) ?? "anonymous";
  });

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, userId);
  }, [userId]);

  return (
    <Ctx.Provider value={{ userId, setUserId: setUserIdState }}>{children}</Ctx.Provider>
  );
}

export function useUser(): UserCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useUser must be used inside UserProvider");
  return ctx;
}
