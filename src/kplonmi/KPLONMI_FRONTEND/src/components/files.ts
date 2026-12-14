import { core } from "@/api/session";

export type FileKind = "profile_img" | "conv_group_doc" | "public_hub" | "group_hub";

/** Télécharge un fichier protégé (POST /core/download) sous forme de Blob. */
export const downloadBlob = (kind: FileKind, name: string) => core.blob("download", { name, for_: kind, download: false });

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export const isImageName = (name: string) => /\.(png|jpe?g|gif|webp)$/i.test(name);

export function fileIcon(name: string): string {
  const n = name.toLowerCase();
  if (isImageName(n)) return "IMG";
  if (/\.pdf$/.test(n)) return "PDF";
  if (/\.(docx?|odt|rtf|txt|md)$/.test(n)) return "DOC";
  if (/\.(xlsx?|csv|ods)$/.test(n)) return "XLS";
  if (/\.(pptx?|odp)$/.test(n)) return "PPT";
  if (/\.(zip|rar|7z|tar|gz)$/.test(n)) return "ZIP";
  if (/\.(mp3|wav|ogg|m4a)$/.test(n)) return "AUDIO";
  if (/\.(mp4|mov|avi|mkv|webm)$/.test(n)) return "VIDÉO";
  return "FICHIER";
}
