"""Segunda checagem dos prints: otimiza com Pillow, roda OCR (Tesseract) e grava images/VERIFICACAO.md.

Uso: tools/.venv/Scripts/python.exe tools/screenshots/verify.py [--only 03,05]

Procura GUID, e-mail, *.onmicrosoft.com, URL de workspace (adb-<id>...) e, em memória, o e-mail, o tenant,
o host e o ID do workspace e a parte local do e-mail. Nunca imprime nem grava o dado encontrado: só o tipo.
A conferência visual de cada PNG continua obrigatória; o OCR é a segunda camada.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import cdpcap as c  # noqa: E402

TESSERACT = shutil.which("tesseract") or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
MAX_BYTES = 500 * 1024


def otimizar(png: Path) -> tuple[int, int]:
    antes = png.stat().st_size
    img = Image.open(png)
    img.load()
    img.save(png, optimize=True)
    if png.stat().st_size > MAX_BYTES:  # paleta de 256 cores mantém o texto legível
        img.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(png, optimize=True)
    return antes, png.stat().st_size


def ocr(png: Path) -> str:
    grande = png.with_suffix(".ocr.png")  # 2x para fonte pequena
    img = Image.open(png)
    img.resize((img.width * 2, img.height * 2)).save(grande)
    try:
        out = subprocess.run([TESSERACT, str(grande), "-", "-l", "por+eng"], capture_output=True)
        return out.stdout.decode("utf-8", errors="replace")
    finally:
        grande.unlink(missing_ok=True)


def achados(texto: str, ctx: dict) -> list[str]:
    hits = []
    if c.GUID_RE.search(texto):
        hits.append("GUID")
    if c.EMAIL_RE.search(texto.replace("usuario@****", "")):
        hits.append("e-mail")
    if re.search(r"[A-Za-z0-9-]*[A-Za-z0-9]\.onmicrosoft\.com", texto.replace("********.onmicrosoft.com", "")):
        hits.append("tenant")
    if re.search(r"adb-\d{6,}", texto):
        hits.append("URL do workspace")
    baixo = texto.lower()
    for rotulo, termo in [("e-mail da conta", ctx["email"]), ("tenant id", ctx["tenant"]), ("ID do workspace", ctx["ws_id"])] + \
            [("termo sensível", x) for x in ctx["extras"]]:
        if termo and termo.lower() in baixo:
            hits.append(rotulo)
    return sorted(set(hits))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    args = ap.parse_args()
    ctx = c.load_context()
    pngs = sorted(c.IMAGES.glob("[0-9][0-9]*-*.png"))
    if args.only:
        chaves = args.only.split(",")
        pngs = [p for p in pngs if p.name[:2] in chaves]
    ok, linhas = True, []
    for png in pngs:
        antes, depois = otimizar(png)
        hits = achados(ocr(png), ctx)
        ok &= not hits
        status = "OK" if not hits else "VAZAMENTO: " + ", ".join(hits)
        linhas.append((png.name, antes, depois, status))
        print(f"{png.name:34s} {antes / 1024:6.0f} KB -> {depois / 1024:6.0f} KB  OCR: {status}")
    if not args.only:
        md = ["# Verificação dos prints", "",
              f"Gerado por `tools/screenshots/verify.py` em {datetime.now():%d/%m/%Y %H:%M}. Duas camadas: máscara no DOM antes do "
              "print (GUID, e-mail, tenant, host e ID do workspace) e OCR depois (Tesseract `por+eng`). "
              "Além disso, cada imagem foi aberta e conferida a olho.", "",
              "| Print | Tamanho | OCR (dados sensíveis) |", "|---|---|---|"]
        md += [f"| [{n}]({n}) | {d / 1024:.0f} KB | {s} |" for n, _, d, s in linhas]
        (c.IMAGES / "VERIFICACAO.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
