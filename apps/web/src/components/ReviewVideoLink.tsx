"use client";

import type { useShoeManifest } from "@/components/ShoeImage";

type Manifest = ReturnType<typeof useShoeManifest>;

/**
 * 测评视频链接卡：来自快照 manifest 的 source_video（B 站测评）。
 * 外链如实标注——打开第三方平台，内容版权与观点归原作者。
 */
export default function ReviewVideoLink({
  manifest,
  productId,
}: {
  manifest: Manifest;
  productId: string;
}) {
  const list = manifest?.images?.[productId];
  const withVideo = list?.find((e) => (e as { source_video?: string }).source_video) as
    | { source_video?: string; source_author?: string }
    | undefined;
  if (!withVideo?.source_video) return null;

  return (
    <a
      href={withVideo.source_video}
      target="_blank"
      rel="noopener noreferrer"
      className="focus-ring group mt-2 flex items-center gap-2.5 rounded-xl border border-[var(--color-border-interactive)]/50 bg-[var(--color-surface-raised)] px-3 py-2 transition-colors hover:border-[var(--color-accent-primary)]"
    >
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--color-accent-primary)]/15 text-[var(--color-accent-primary)] transition-transform group-hover:scale-110">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
          <path d="M7 4.5v15l13-7.5-13-7.5Z" />
        </svg>
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-xs text-[var(--color-text-secondary)]">
          观看实战测评{withVideo.source_author ? ` · ${withVideo.source_author}` : ""}
        </span>
        <span className="block text-[9px] text-[var(--color-border-interactive)]">第三方内容（B 站），观点归原作者</span>
      </span>
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="shrink-0 text-[var(--color-border-interactive)] transition-colors group-hover:text-[var(--color-accent-primary)]" aria-hidden>
        <path d="M7 17 17 7M9 7h8v8" />
      </svg>
    </a>
  );
}
