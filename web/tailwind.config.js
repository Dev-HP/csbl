// Tailwind 3.4.17. Gera web/assets/tailwind.css a partir das classes usadas nas páginas e no JavaScript.
// Recompilar após mudar classes:  npm run build:css   (na raiz do repositório)
module.exports = {
  content: ["./web/*.html", "./web/js/*.js"],
  theme: { extend: {} },
  plugins: [],
};
