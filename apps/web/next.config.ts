import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // dev 与生产构建分目录：防止 `npm run build` 覆盖 dev server 缓存导致 chunks 404 / React 事件系统坏死
  // （这个坑在项目里踩过两次：hydration mismatch + 事件全部静默失效）
  distDir: process.env.NEXT_DIST_DIR || ".next",
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://127.0.0.1:8100/:path*",
      },
    ];
  },
};

export default nextConfig;
