import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { trackEvent } from "./api";
import { useView } from "./view";

export function useUiTracking(): void {
  const location = useLocation();
  const { view } = useView();

  useEffect(() => {
    if (!view) return;
    trackEvent(view.name, "page_view", location.pathname);
  }, [view, location.pathname]);
}
