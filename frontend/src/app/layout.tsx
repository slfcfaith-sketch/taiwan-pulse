import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Taiwan Pulse｜台灣即時玩樂雷達",
  description:
    "持續追蹤全台灣市集即時資訊、臨時活動與快閃店、風景景點、親子飯店、在地美食及合法露營營區，結合兩層式區域縣市篩選與互動地圖探索。",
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
          href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="font-sans antialiased bg-paper-100 text-ink-900 min-h-screen">
        {children}
      </body>
    </html>
  );
}
