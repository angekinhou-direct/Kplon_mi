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

export const isImageName = (name: string) => /\.(png|jpe?g|gif|webp|svg|bmp)$/i.test(name);

export function fileIcon(name: string): string {
  const n = name.toLowerCase();
  if (isImageName(n)) return "🖼️";
  if (/\.pdf$/.test(n)) return "📕";
  if (/\.(docx?|odt|rtf|txt|md)$/.test(n)) return "📄";
  if (/\.(xlsx?|csv|ods)$/.test(n)) return "📊";
  if (/\.(pptx?|odp)$/.test(n)) return "📽️";
  if (/\.(zip|rar|7z|tar|gz)$/.test(n)) return "🗜️";
  if (/\.(mp3|wav|ogg|m4a)$/.test(n)) return "🎵";
  if (/\.(mp4|mov|avi|mkv|webm)$/.test(n)) return "🎬";
  return "📎";
}
