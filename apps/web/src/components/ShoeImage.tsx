"use client";

import { useEffect, useState } from "react";

/**
 * 商品图组件：从 /shoes/manifest.json 读取快照清单。
 * 优先级：cover（测评封面·高置信）> 泛搜图 > 占位。
 * 每张图右下角标注「快照」微标（诚信体系的最小视觉单元）。
 */

type ImageEntry = {
  file: string;
  width: number;
  height: number;
  source_url: string;
  credit?: string;
  confidence?: string;
  official?: boolean;
};

type Manifest = {
  captured_at: string;
  images: Record<string, ImageEntry[]>;
};

let manifestCache: Manifest | null = null;

export function useShoeManifest() {
  const [manifest, setManifest] = useState<Manifest | null>(manifestCache);
  useEffect(() => {
    if (manifestCache) return;
    fetch("/shoes/manifest.json")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) {
          manifestCache = data;
          setManifest(data);
        }
      })
      .catch(() => {});
  }, []);
  return manifest;
}

export function shoeImageFor(manifest: Manifest | null, productId: string, preferCover = true): ImageEntry | null {
  if (!manifest) return null;
  const list = manifest.images[productId];
  if (!list || list.length === 0) return null;
  if (preferCover) {
    const cover = list.find((e) => e.file.includes("cover") || e.confidence === "high" || e.official);
    if (cover) return cover;
  }
  return list[0];
}

export default function ShoeImage({
  manifest,
  productId,
  className,
  alt,
  rounded = "rounded-xl",
  showBadge = true,
}: {
  manifest: Manifest | null;
  productId: string;
  className?: string;
  alt: string;
  rounded?: string;
  showBadge?: boolean;
}) {
  const entry = shoeImageFor(manifest, productId);
  const [failed, setFailed] = useState(false);

  if (!entry || failed) {
    return (
      <div className={`flex items-center justify-center bg-[var(--color-surface-raised)] text-[var(--color-border-interactive)] ${rounded} ${className ?? ""}`}>
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.2" aria-hidden>
          <path d="M2 16c2-1 4-1 6 0s4 1.5 6 .5 4-1.5 6-.5M4 16v3h16v-3M6 16V9c0-2 1.5-4 6-4s6 2 6 4v7" />
        </svg>
      </div>
    );
  }

  return (
    <div className={`group/img relative overflow-hidden ${rounded} ${className ?? ""}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={`/shoes/${entry.file}`}
        alt={alt}
        className="h-full w-full object-cover transition-transform duration-500 group-hover/img:scale-[1.04]"
        loading="lazy"
        onError={() => setFailed(true)}
      />
      {showBadge && (
        <span className="absolute bottom-1 right-1 rounded bg-black/55 px-1 py-px text-[8px] text-white/75">
          快照
        </span>
      )}
    </div>
  );
}
