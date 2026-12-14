interface BrandLogoProps {
  size?: number;
  className?: string;
}

export default function BrandLogo({ size = 38, className = "" }: BrandLogoProps) {
  return (
    <span
      className={`brand-logo ${className}`.trim()}
      style={{ width: size, height: size }}
    >
      <img
        src="/logo-kplonmi.png"
        alt="Logo officiel KPLON MI"
        width={size}
        height={size}
        style={{ width: "100%", height: "100%", objectFit: "contain" }}
      />
    </span>
  );
}
