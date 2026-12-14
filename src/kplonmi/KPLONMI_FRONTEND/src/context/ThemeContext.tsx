import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export const THEMES = [
  { id: "clair", label: "Clair", swatch: "#2e7d32" },
  { id: "sombre", label: "Sombre", swatch: "#121512" },
  { id: "contraste", label: "Contraste élevé", swatch: "linear-gradient(90deg,#000 50%,#ffe600 50%)" },
] as const;

export type ThemeId = (typeof THEMES)[number]["id"];
export type ThemeChoice = ThemeId | "auto";
const KEY = "kplonmi.theme";

interface ThemeState {
  choice: ThemeChoice;
  applied: ThemeId;
  setTheme: (t: ThemeChoice) => void;
  cycle: () => void;
}
const Ctx = createContext<ThemeState | null>(null);

function systemTheme(): ThemeId {
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "sombre" : "clair";
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [choice, setChoice] = useState<ThemeChoice>(() => {
    const v = localStorage.getItem(KEY);          // un ancien thème supprimé (océan, aurore...) retombe sur « auto »
    return v && (v === "auto" || THEMES.some((t) => t.id === v)) ? (v as ThemeChoice) : "auto";
  });
  const [sys, setSys] = useState<ThemeId>(systemTheme);
  const applied: ThemeId = choice === "auto" ? sys : choice;

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const on = () => setSys(systemTheme());
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", applied);
    // La barre du navigateur mobile prend la couleur du thème
    const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", bg || "#2e7d32");
  }, [applied]);

  const setTheme = useCallback((t: ThemeChoice) => {
    localStorage.setItem(KEY, t);
    setChoice(t);
  }, []);

  const cycle = useCallback(() => {
    const ids: ThemeChoice[] = ["auto", ...THEMES.map((t) => t.id)];
    setTheme(ids[(ids.indexOf(choice) + 1) % ids.length]);
  }, [choice, setTheme]);

  const value = useMemo(() => ({ choice, applied, setTheme, cycle }), [choice, applied, setTheme, cycle]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useTheme(): ThemeState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useTheme doit être utilisé dans <ThemeProvider>");
  return v;
}
