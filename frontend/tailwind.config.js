/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "media",
  theme: { extend: { colors: { brand: { 50: "#e4f6ef", 500: "#15836e", 600: "#096955", 700: "#075042" } } } },
  plugins: [],
};
