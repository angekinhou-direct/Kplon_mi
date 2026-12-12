import { useEffect, useState } from "react";

// Chrome/Edge/Android proposent l'installation via cet évènement (pas Safari iOS : Partager → Sur l'écran d'accueil).
interface InstallEvent extends Event { prompt: () => Promise<void> }
let deferred: InstallEvent | null = null;
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((f) => f());

if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferred = e as InstallEvent; notify(); });
  window.addEventListener("appinstalled", () => { deferred = null; notify(); });
}

export function useInstall() {
  const [, force] = useState(0);
  useEffect(() => {
    const f = () => force((n) => n + 1);
    listeners.add(f);
    return () => { listeners.delete(f); };
  }, []);
  return {
    canInstall: !!deferred,
    install: async () => { if (!deferred) return; const d = deferred; deferred = null; notify(); await d.prompt(); },
  };
}
