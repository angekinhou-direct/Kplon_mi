import type { SVGProps } from "react";

// Icônes de navigation et d'interface (tracé fin, hérite de la couleur du texte via currentColor).
const PATHS = {
  home: "M3 10.5 12 3l9 7.5M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5",
  chat: "M20 12a8 8 0 0 1-11.6 7.1L4 20l1-4.2A8 8 0 1 1 20 12Z",
  hub: "M5 4.5A1.5 1.5 0 0 1 6.5 3H19v15H6.5A1.5 1.5 0 0 0 5 19.5m0-15v15A1.5 1.5 0 0 0 6.5 21H19v-3M9 7h6M9 11h4",
  quiz: "M9 4h6l1 2h2a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h2l1-2Zm-1 9 2 2 4-4",
  dash: "M4 20V10m6 10V4m6 16v-7m4 7H3",
  admin: "M12 3 4.5 6v5.5c0 4.4 3.1 8.2 7.5 9.5 4.4-1.3 7.5-5.1 7.5-9.5V6L12 3Zm-3 8.5 2.2 2.2L15.5 9.5",
  user: "M12 12a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4ZM4.5 20.5c.6-3.6 3.8-6 7.5-6s6.9 2.4 7.5 6",
  keyboard: "M3 7h18a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1Zm4 3h.01M11 10h.01M15 10h.01M7 14h10",
  palette: "M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.8 1.8-1.7 0-1.3-1-1.6-1-2.7 0-.9.7-1.6 1.6-1.6H17a4 4 0 0 0 4-4C21 6.8 17 3 12 3ZM7.5 11h.01M10 7.5h.01M14.5 7.5h.01",
  logout: "M10 4H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4m5-12 4 4-4 4m4-4H10",
  help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-5.2v.01M9.6 9.4A2.5 2.5 0 0 1 12 8a2.4 2.4 0 0 1 .9 4.6c-.6.3-.9.8-.9 1.4",
  install: "M12 4v11m0 0 4-4m-4 4-4-4M5 20h14",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-9v5m0-8.5v.01",
  eye: "M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12Zm9.5 3a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  eyeOff: "M3 3l18 18M10.6 10.6a2.5 2.5 0 0 0 2.8 2.8M9.9 5.2A9.8 9.8 0 0 1 12 5c6 0 9.5 7 9.5 7a16.8 16.8 0 0 1-3.3 4.3M6.6 6.6C4 8.4 2.5 12 2.5 12s3.5 6.5 9.5 6.5c1.5 0 2.8-.3 4-.8",
  arrowRight: "M5 12h14m-6-6 6 6-6 6",
  shield: "M12 3 4.5 6v5.5c0 4.4 3.1 8.2 7.5 9.5 4.4-1.3 7.5-5.1 7.5-9.5V6L12 3Z",
  check: "M5 12.5 9.5 17 19 7",
  school: "M12 4 2 9l10 5 10-5-10-5Zm-6 7.5V16c0 1.8 2.7 3.5 6 3.5s6-1.7 6-3.5v-4.5",
  groups: "M16 19v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 17.5V19m16 0v-1.5a3 3 0 0 0-2.5-3M10 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm6.5-.5a2.5 2.5 0 1 0 0-5",
  send: "M4 12 20 4l-4 16-4.5-5.5L4 12Zm7.5 2.5L20 4",
  star: "M12 3.5l2.6 5.3 5.9.9-4.2 4.1 1 5.8-5.3-2.8-5.3 2.8 1-5.8-4.2-4.1 5.9-.9L12 3.5Z",
} as const;

export type IconName = keyof typeof PATHS;

export default function Icon({ name, size = 22, ...rest }: { name: IconName; size?: number } & SVGProps<SVGSVGElement>) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>
      <path d={PATHS[name]} />
    </svg>
  );
}
