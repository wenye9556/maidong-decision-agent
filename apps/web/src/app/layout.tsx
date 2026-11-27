import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "买得明白 · 篮球装备决策 Agent",
  description: "理解层概率化，决策层确定性——先判断该不该买，再回答买哪双、何时买。演示版使用快照与模拟数据，全部标注。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
