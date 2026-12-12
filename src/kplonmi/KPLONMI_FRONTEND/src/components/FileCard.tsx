import { useEffect, useState } from "react";
import { displayName, errMsg } from "@/api/format";
import { downloadBlob, fileIcon, isImageName, saveBlob, type FileKind } from "./files";
import { useToast } from "@/context/ToastContext";
import "./FileCard.css";

interface Props {
  kind: FileKind;
  name: string;
  compact?: boolean;
}

/** Fichier protégé : aperçu automatique des images, téléchargement au clic. */
export default function FileCard({ kind, name, compact }: Props) {
  const label = displayName(name);
  const image = isImageName(label);
  const [url, setUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { error } = useToast();

  useEffect(() => {
    if (!image) return;
    let revoked = false;
    let obj: string | null = null;
    downloadBlob(kind, name)
      .then((b) => {
        if (revoked) return;
        obj = URL.createObjectURL(b);
        setUrl(obj);
      })
      .catch(() => {});
    return () => {
      revoked = true;
      if (obj) URL.revokeObjectURL(obj);
    };
  }, [kind, name, image]);

  const download = async () => {
    setBusy(true);
    try {
      saveBlob(await downloadBlob(kind, name), label);
    } catch (e) {
      error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={`filecard ${compact ? "filecard-compact" : ""}`}>
      {image && url && !compact && (
        <button className="filecard-preview" onClick={() => window.open(url, "_blank")} aria-label={`Ouvrir ${label}`}>
          <img src={url} alt={label} />
        </button>
      )}
      <div className="filecard-row">
        <span className="filecard-icon" aria-hidden>
          {fileIcon(label)}
        </span>
        <span className="filecard-name" title={label}>
          {label}
        </span>
        <button className="btn btn-sm" onClick={download} disabled={busy}>
          {busy ? "…" : "Télécharger"}
        </button>
      </div>
    </div>
  );
}
