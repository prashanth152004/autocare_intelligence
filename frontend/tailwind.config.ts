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
        navy: {
          950: "#050912",
          900: "#0A101F",
          850: "#0F172A",
          800: "#162033",
          700: "#1E293B",
        },
      },
    },
  },
  plugins: [],
};
export default config;
