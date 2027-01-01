import type { Metadata } from "next";
import { Noto_Sans_TC, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const notoSansTC = Noto_Sans_TC({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-noto-tc",
  display: "swap",
});

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-jakarta",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Taiwan Pulse｜台灣即時玩樂雷達",
  description:
    "持續追蹤全台灣市集即時資訊、臨時活動與快閃店、風景景點、親子飯店及在地美食，結合兩層式區域縣市篩選與互動地圖探索。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="zh-Hant-TW"
      className={`${notoSansTC.variable} ${plusJakarta.variable}`}
    >
      <body className="font-sans antialiased bg-paper-100 text-ink-900 min-h-screen">
        {children}
      </body>
    </html>
  );
}
