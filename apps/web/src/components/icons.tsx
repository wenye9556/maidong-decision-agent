"use client";

/**
 * 图标系统（线性 lucide 风格，统一 strokeWidth 1.8，currentColor 继承）。
 * 替换 emoji——保持视觉语言一致的专业感。
 */

type IconProps = { className?: string; size?: number };

function base(path: React.ReactNode, size = 16, className = "") {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden
    >
      {path}
    </svg>
  );
}

export function IconShoe({ className, size }: IconProps) {
  return base(
    <>
      <path d="M2 15.5c1.5-1 4-1.2 5.5-.5l3 1.5c1.5.8 3.5 1 5 .5l4.5-1.5c1-.3 1.8.4 1.8 1.4v2.1c0 .8-.7 1.5-1.5 1.5H4c-1.1 0-2-.9-2-2v-3Z" />
      <path d="M4.5 15V9.8c0-2.2 2-4 4.5-4 2 0 3 1 3.5 2.5l1 3.2" />
      <path d="M13.5 8.5c.8.2 1.7.2 2.5 0M14 11h3" />
    </>,
    size, className,
  );
}

export function IconShield({ className, size }: IconProps) {
  return base(
    <>
      <path d="M12 3 5 5.5v5c0 4.5 3 8.5 7 10 4-1.5 7-5.5 7-10v-5L12 3Z" />
      <path d="m9 11.5 2 2 4-4" />
    </>,
    size, className,
  );
}

export function IconCourt({ className, size }: IconProps) {
  return base(
    <>
      <rect x="3" y="5" width="18" height="14" rx="1.5" />
      <path d="M12 5v14M3 12h18" />
      <circle cx="12" cy="12" r="2.5" />
    </>,
    size, className,
  );
}

export function IconWallet({ className, size }: IconProps) {
  return base(
    <>
      <rect x="3" y="6" width="18" height="13" rx="2" />
      <path d="M3 10h18M16 15h2" />
    </>,
    size, className,
  );
}

export function IconTimer({ className, size }: IconProps) {
  return base(
    <>
      <circle cx="12" cy="13" r="7.5" />
      <path d="M12 9.5V13l2.5 2M9.5 3h5" />
    </>,
    size, className,
  );
}

export function IconBolt({ className, size }: IconProps) {
  return base(<path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5L13 2Z" />, size, className);
}

export function IconStar({ className, size }: IconProps) {
  return base(
    <path d="m12 3 2.6 5.6 6 .7-4.5 4.1 1.2 5.9L12 16.2l-5.3 3.1 1.2-5.9L3.4 9.3l6-.7L12 3Z" />,
    size, className,
  );
}

export function IconCheck({ className, size }: IconProps) {
  return base(<path d="m4.5 12.5 5 5L19.5 7" />, size, className);
}

export function IconX({ className, size }: IconProps) {
  return base(<path d="m6 6 12 12M18 6 6 18" />, size, className);
}

export function IconQuestion({ className, size }: IconProps) {
  return base(
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.9.4-1 .9-1 1.7" />
      <circle cx="12" cy="16.5" r=".5" fill="currentColor" />
    </>,
    size, className,
  );
}

export function IconTruck({ className, size }: IconProps) {
  return base(
    <>
      <path d="M2 7h11v9H2zM13 10h4.5l3.5 3.5V16h-8" />
      <circle cx="6" cy="17.5" r="1.8" />
      <circle cx="16.5" cy="17.5" r="1.8" />
    </>,
    size, className,
  );
}

export function IconGrip({ className, size }: IconProps) {
  return base(
    <>
      <path d="M5 4c2 2 2 4 0 6M10 4c2 2 2 4 0 6M15 4c2 2 2 4 0 6M20 4c1.5 1.5 1.5 4.5 0 6" />
      <path d="M4 14c2.5 1.5 5 2 8 2s5.5-.5 8-2M4 18c2.5 1.5 5 2 8 2s5.5-.5 8-2" />
    </>,
    size, className,
  );
}

export function IconLayers({ className, size }: IconProps) {
  return base(
    <>
      <path d="m12 3 9 5-9 5-9-5 9-5Z" />
      <path d="m3 13 9 5 9-5" />
    </>,
    size, className,
  );
}

export function IconTag({ className, size }: IconProps) {
  return base(
    <>
      <path d="m3.5 12.5 8-8H20v8.5l-8 8-8.5-8.5Z" />
      <circle cx="15.5" cy="8.5" r="1.2" />
    </>,
    size, className,
  );
}

export function IconLock({ className, size }: IconProps) {
  return base(
    <>
      <rect x="5" y="10.5" width="14" height="9.5" rx="1.8" />
      <path d="M8 10.5V8a4 4 0 1 1 8 0v2.5" />
    </>,
    size, className,
  );
}

export function IconEye({ className, size }: IconProps) {
  return base(
    <>
      <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" />
      <circle cx="12" cy="12" r="3" />
    </>,
    size, className,
  );
}

export function IconShirt({ className, size }: IconProps) {
  return base(
    <path d="M8 4 4 7l2 3 2-1v11h8V9l2 1 2-3-4-3-2 2h-4L8 4Z" />,
    size, className,
  );
}

export function IconSock({ className, size }: IconProps) {
  return base(
    <>
      <path d="M8 3h7v9l4 5c1 1.5.5 3.5-1 4.3-1.8 1-3.7.2-4.7-1.2L8 14.5V3Z" />
      <path d="M8 7h7" />
    </>,
    size, className,
  );
}

export function IconBandage({ className, size }: IconProps) {
  return base(
    <>
      <rect x="3" y="9" width="18" height="7" rx="3.5" transform="rotate(-15 12 12)" />
      <circle cx="11" cy="12" r=".5" fill="currentColor" />
      <circle cx="14" cy="11" r=".5" fill="currentColor" />
    </>,
    size, className,
  );
}
