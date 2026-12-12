import { useEffect, useRef } from "react";

/**
 * Raccourcis clavier.
 *   useHotkeys({ "?": openHelp, "g h": goHome, "ctrl+k": search, Escape: close })
 *  - une touche seule : "t", "/", "?", "Escape"
 *  - une combinaison : "ctrl+k", "alt+ArrowUp", "ctrl+enter"
 *  - une séquence : "g h" (g puis h dans la seconde qui suit)
 * Les raccourcis à touche seule sont ignorés quand on écrit dans un champ (sauf Escape).
 */
type Handlers = Record<string, (e: KeyboardEvent) => void>;

function isTyping(el: EventTarget | null): boolean {
  const t = el as HTMLElement | null;
  if (!t) return false;
  return t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable;
}

export function useHotkeys(handlers: Handlers, enabled = true) {
  const ref = useRef(handlers);
  ref.current = handlers;

  useEffect(() => {
    if (!enabled) return;
    let pending: string | null = null;
    let timer: number | undefined;

    const onKey = (e: KeyboardEvent) => {
      const h = ref.current;
      const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      const mods = [e.ctrlKey || e.metaKey ? "ctrl" : "", e.altKey ? "alt" : "", e.shiftKey && key.length > 1 ? "shift" : ""]
        .filter(Boolean)
        .join("+");
      const combo = mods ? `${mods}+${key.toLowerCase()}` : key;
      const typing = isTyping(e.target);

      // combinaisons avec modificateur : toujours actives (sauf si une touche seule est attendue)
      const exact = h[combo] ?? (key.length === 1 ? h[e.key] : undefined);
      if (mods && exact) {
        e.preventDefault();
        exact(e);
        return;
      }
      if (typing && key !== "Escape") return;
      if (mods) return;

      if (pending) {
        const seq = `${pending} ${key}`;
        pending = null;
        window.clearTimeout(timer);
        if (h[seq]) {
          e.preventDefault();
          h[seq](e);
          return;
        }
      }
      if (Object.keys(h).some((k) => k.startsWith(key + " "))) {
        pending = key;
        timer = window.setTimeout(() => (pending = null), 1000);
        return;
      }
      const single = h[key] ?? h[e.key];
      if (single) {
        e.preventDefault();
        single(e);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.clearTimeout(timer);
    };
  }, [enabled]);
}
