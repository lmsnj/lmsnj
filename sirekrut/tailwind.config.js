/** Konfigurasi build Tailwind (standalone CLI). Samakan dengan konfigurasi CDN di templates/partials/_head.html. */
module.exports = {
  content: ["./templates/**/*.html", "./apps/**/*.py"],
  theme: {
    extend: {
      fontFamily: { sans: ['"Plus Jakarta Sans"', "Inter", "ui-sans-serif", "system-ui", "sans-serif"] },
      colors: {
        utama: "rgb(var(--warna-utama-rgb) / <alpha-value>)",
        aksen: "#facc15",
      },
    },
  },
  plugins: [],
};
