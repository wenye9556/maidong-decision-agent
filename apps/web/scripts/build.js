// 生产构建到独立目录 .next-build，不污染 dev server 的 .next
// （根因：next build 与 dev server 共用 .next 会导致 chunks 404、React 事件系统坏死）
process.env.NEXT_DIST_DIR = ".next-build";
process.argv[2] = "build";
require("next/dist/bin/next");
