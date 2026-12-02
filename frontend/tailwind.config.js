/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "media",
  theme: { extend: { colors: { brand: { 50: "#eef5ff", 500: "#2f6fed", 600: "#2559c7", 700: "#1d479e" } } } },
  plugins: [],
};
