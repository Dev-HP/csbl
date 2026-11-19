// Tailwind 3.4.17 (mesma versão do CDN usado antes). Gera web/assets/tailwind.css a partir das classes do index.html.
// Recompilar após mudar classes:  npm run build:css   (na raiz do repositório)
module.exports = {
  content: ["./web/index.html"],
  theme: { extend: {} },
  plugins: [],
};
