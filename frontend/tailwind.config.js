/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#10251d",
        moss: "#1f5c48",
        leaf: "#3f8f6b",
        sand: "#efe0b7",
        clay: "#d67d47",
        mist: "#f8f6ef"
      },
      fontFamily: {
        display: ["'Space Grotesk'", "sans-serif"],
        body: ["'IBM Plex Sans'", "sans-serif"]
      },
      boxShadow: {
        soft: "0 18px 60px rgba(16, 37, 29, 0.12)"
      }
    }
  },
  plugins: [],
};