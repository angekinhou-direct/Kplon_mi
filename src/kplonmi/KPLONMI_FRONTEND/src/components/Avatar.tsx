import { useState } from "react";
import { avatarUrl, initials } from "@/api/format";

interface Props {
  path?: string | null;
  name?: string;
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  className?: string;
}

/** Photo de profil publique ; si elle ne charge pas, les initiales du username. */
export default function Avatar({ path, name = "?", size = "md", className = "" }: Props) {
  const [failed, setFailed] = useState(false);
  return (
    <span className={`avatar avatar-${size} ${className}`} title={name}>
      {failed ? (
        <span className="avatar-fallback">{initials(name)}</span>
      ) : (
        <img src={avatarUrl(path)} alt={`Photo de ${name}`} loading="lazy" onError={() => setFailed(true)} />
      )}
    </span>
  );
}
