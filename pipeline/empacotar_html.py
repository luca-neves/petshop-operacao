"""Empacota o painel da Bicho & Cia num único abrir-petshop.html que abre por duplo clique (file://).

Usa o CSS compilado do Vite (dist/assets/*.css), empacota src/main.tsx em IIFE via esbuild
e embute painel.json + os retratos de public/retratos/.
"""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FRONT = RAIZ / "frontend"
DIST_ASSETS = FRONT / "dist" / "assets"
PAINEL_JSON = FRONT / "public" / "dados" / "painel.json"
RETRATOS = FRONT / "public" / "retratos"
SAIDA = RAIZ / "abrir-petshop.html"


def gerar_html_unico() -> Path:
    css_files = sorted(DIST_ASSETS.glob("*.css"))
    if not css_files:
        raise FileNotFoundError("Rode 'npm --prefix frontend run build' antes de empacotar.")
    css = css_files[0].read_text(encoding="utf-8")

    js_temp = RAIZ / "dados" / "_bundle_iife.js"
    esbuild_cmd = FRONT / "node_modules" / ".bin" / "esbuild.cmd"
    subprocess.run(
        [
            str(esbuild_cmd),
            str(FRONT / "src" / "main.tsx"),
            "--bundle",
            "--format=iife",
            "--minify",
            "--loader:.css=empty",
            "--define:process.env.NODE_ENV=\"production\"",
            f"--outfile={js_temp}",
        ],
        check=True,
        cwd=str(FRONT),
    )
    js_code = js_temp.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    js_temp.unlink(missing_ok=True)

    dados_json = PAINEL_JSON.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    retratos = {
        p.name: "data:image/webp;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
        for p in sorted(RETRATOS.glob("*.webp"))
    }
    retratos_json = json.dumps(retratos, ensure_ascii=False)

    # Título, ícone e fontes vêm do index.html do app, para não existirem em dois lugares
    cabeca = (FRONT / "index.html").read_text(encoding="utf-8").split("initial-scale=1\">")[1].split("</head>")[0].strip("\n")
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
{cabeca}
  <style>{css}</style>
</head>
<body>
  <div id="root"></div>
  <script>window.__RETRATOS__ = {retratos_json}; window.__PAINEL_DADOS__ = {dados_json};</script>
  <script>{js_code}</script>
</body>
</html>
"""
    SAIDA.write_text(html, encoding="utf-8")
    return SAIDA


if __name__ == "__main__":
    out = gerar_html_unico()
    print("HTML standalone gerado:", out, f"({out.stat().st_size:,} bytes)".replace(",", "."))
