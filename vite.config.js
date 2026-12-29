import { defineConfig } from "vite";
import { copyFileSync, readFileSync } from "node:fs";

export default defineConfig({
  root: "static",
  base: "/static/",
  publicDir: false,
  server: { proxy: { "^/(api|art|card|photo|mazo)/": "http://127.0.0.1:3000" } },
  plugins: [
    {
      name: "decklens-static",
      transformIndexHtml: {
        order: "pre",
        handler: (html) => html.replaceAll('="/static/', '="./').replace(/\?v=\d+"/g, '"'),
      },
      apply: "build",
      writeBundle() {
        const html = readFileSync("dist/static/index.html", "utf8");
        for (const token of ["<!--BUILD-->", "<title>DeckLens · One Piece TCG</title>", "/static/index-"]) {
          if (!html.includes(token)) throw new Error("Missing shared page marker: " + token);
        }
        for (const file of ["inter-LICENSE", "space-grotesk-LICENSE"])
          copyFileSync("static/" + file, "dist/static/" + file);
      },
    },
  ],
  build: {
    outDir: "../dist/static",
    emptyOutDir: true,
    assetsDir: "",
    assetsInlineLimit: 0,
    target: "es2022",
  },
});
