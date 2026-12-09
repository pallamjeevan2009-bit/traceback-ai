/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          900: "#0A1628",
          800: "#0F2342",
          700: "#17325C",
        },
      },
      boxShadow: {
        soft: "0 4px 20px -2px rgba(15, 35, 66, 0.08)",
      },
    },
  },
  plugins: [],
};
