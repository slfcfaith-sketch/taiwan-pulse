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
          50: "#FFFFFF",
          100: "#F8F7F4",
          200: "#F1EFE9",
          300: "#E4E1D8",
        },
        formosa: {
          50: "#F4F7F0",
          100: "#E3ECD9",
          500: "#4D7C0F",
          600: "#3F6212",
          700: "#365314",
          800: "#283E10",
          900: "#1A2E05",
        },
        sunset: {
          50: "#FDF5EF",
          100: "#FAE5D3",
          500: "#C2410C",
          600: "#B45309",
          700: "#9A3412",
        },
        ink: {
          900: "#18181B",
          700: "#3F3F46",
          500: "#71717A",
          400: "#A1A1AA",
        },
      },
      fontFamily: {
        sans: [
          '"Plus Jakarta Sans"',
          '"Noto Sans TC"',
          "system-ui",
          "-apple-system",
          "sans-serif",
        ],
        serif: [
          '"Noto Serif TC"',
          "Georgia",
          "serif",
        ],
      },
      boxShadow: {
        card: "0 1px 2px rgba(24, 24, 27, 0.04)",
        "card-hover": "0 10px 28px -10px rgba(24, 24, 27, 0.14)",
        float: "0 12px 32px -8px rgba(24, 24, 27, 0.22)",
      },
    },
  },
  plugins: [],
};

export default config;
