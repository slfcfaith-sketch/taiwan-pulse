import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        paper: {
          50: "#FDFCFA",
          100: "#FAF8F4",
          200: "#F2EDE4",
          300: "#E6DFD3",
        },
        formosa: {
          50: "#F0FDFA",
          100: "#CCFBF1",
          500: "#14B8A6",
          600: "#0D9488",
          700: "#0F766E",
          800: "#115E59",
          900: "#134E4A",
        },
        sunset: {
          50: "#FFF7ED",
          100: "#FFEDD5",
          500: "#F97316",
          600: "#EA580C",
          700: "#C2410C",
        },
        ink: {
          900: "#1C1917",
          700: "#44403C",
          500: "#78716C",
          400: "#A8A29E",
        },
      },
      fontFamily: {
        sans: [
          "var(--font-jakarta)",
          "var(--font-noto-tc)",
          "system-ui",
          "-apple-system",
          "sans-serif",
        ],
      },
      boxShadow: {
        card: "0 1px 2px rgba(28, 25, 23, 0.04), 0 6px 18px -6px rgba(28, 25, 23, 0.07)",
        "card-hover":
          "0 4px 10px rgba(28, 25, 23, 0.06), 0 14px 28px -8px rgba(15, 118, 110, 0.14)",
        float: "0 10px 30px -6px rgba(28, 25, 23, 0.18)",
      },
    },
  },
  plugins: [],
};

export default config;
