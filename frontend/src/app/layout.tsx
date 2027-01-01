import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TAIWAN PULSE｜台灣慢旅與即時玩樂誌",
  description:
    "以日系旅遊雜誌視角，持續追蹤全台灣市集、臨時活動與快閃店、風景景點、親子飯店、在地美食及合法露營營區。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-Hant-TW">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;600;700&family=Noto+Serif+TC:wght@600;700;900&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="font-sans antialiased bg-white text-zinc-900 min-h-screen selection:bg-amber-100 selection:text-zinc-900">
        {children}
      </body>
    </html>
  );
}
