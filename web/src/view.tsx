import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchViews, type View, type ViewKind } from "./api";

type ViewCtx = {
  view: View | null;
  views: View[];
  setViewName: (name: string) => void;
  refresh: () => void;
  identity: string | null;
  setIdentity: (slug: string) => void;
  clearIdentity: () => void;
};

const Ctx = createContext<ViewCtx | null>(null);
const STORAGE_KEY = "ms-alarms-view";
const IDENTITY_KEY = "ms-alarms-identity";

export function ViewProvider({ children }: { children: ReactNode }) {
  const [name, setName] = useState<string>(() => localStorage.getItem(STORAGE_KEY) ?? "admin");
  const [identity, setIdentityState] = useState<string | null>(() => localStorage.getItem(IDENTITY_KEY));

  const { data: views = [], refetch } = useQuery({
    queryKey: ["views"],
    queryFn: fetchViews,
    staleTime: 30_000,
  });

  // If the persisted view no longer exists (e.g. it was deleted), fall back to admin.
  useEffect(() => {
    if (!views.length) return;
    if (!views.find((v) => v.name === name)) {
      setName("admin");
      localStorage.setItem(STORAGE_KEY, "admin");
    }
  }, [views, name]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, name);
  }, [name]);

  const view = useMemo(() => views.find((v) => v.name === name) ?? null, [views, name]);

  const setIdentity = (slug: string) => {
    localStorage.setItem(IDENTITY_KEY, slug);
    setIdentityState(slug);
  };

  const clearIdentity = () => {
    localStorage.removeItem(IDENTITY_KEY);
    setIdentityState(null);
  };

  return (
    <Ctx.Provider
      value={{
        view,
        views,
        setViewName: setName,
        refresh: () => refetch(),
        identity,
        setIdentity,
        clearIdentity,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

export function useView(): ViewCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useView must be used inside ViewProvider");
  return ctx;
}

export function useActiveView(): View {
  const { view } = useView();
  if (view === null) {
    // Treat the missing view as a transient state during the first paint /
    // initial fetch — render nothing meaningful.
    throw new Error("View is loading");
  }
  return view;
}

export function isAdmin(kind: ViewKind | string): boolean {
  return kind === "admin";
}
