interface BrandLogoProps {
  size?: number;
  className?: string;
}

export default function BrandLogo({ size = 36, className = "" }: BrandLogoProps) {
  return (
    <span
      className={`brand-logo ${className}`.trim()}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <svg width={size} height={size} viewBox="0 0 64 64" fill="none">
        <rect width="64" height="64" rx="16" fill="#00450d" />
        <rect x="3" y="3" width="58" height="58" rx="13" stroke="#6bff8f" strokeOpacity="0.22" strokeWidth="1.5" />
        <path d="M20 17v30" stroke="#ffffff" strokeWidth="5.5" strokeLinecap="round" />
        <path d="M43 17 25 32l19 15" stroke="#ffffff" strokeWidth="5.5" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="45" cy="18" r="4.5" fill="#6bff8f" />
      </svg>
    </span>
  );
}
