"""Chromium TEMPORÁRIO (sem perfil persistente) com porta CDP local, para logins que a sessão em cache atrapalha.

Uso: tools/.venv/Scripts/python.exe tools/screenshots/navegador_temp.py <url> [porta]

O Playwright cria um diretório de usuário descartável e o apaga ao fechar: nenhum cookie ou sessão fica salvo.
Os prints são feitos pelo cdpcap.py com CDP_PORT=<porta> (padrão 9334). Fecha quando a janela é fechada
ou quando o arquivo de parada (tools/screenshots/.parar-temp) aparece.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PARAR = Path(__file__).with_name(".parar-temp")


def main() -> int:
    url = sys.argv[1]
    porta = int(sys.argv[2]) if len(sys.argv) > 2 else 9334
    PARAR.unlink(missing_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=False, args=[f"--remote-debugging-port={porta}", "--remote-debugging-address=127.0.0.1"])
        ctx = br.new_context(locale="pt-BR", viewport={"width": 1600, "height": 900})
        page = ctx.new_page()
        page.goto(url, wait_until="commit")
        print(f"[temp] CDP em 127.0.0.1:{porta}, aberto em {url} (sessão descartável)", flush=True)
        try:
            while ctx.pages and not PARAR.exists():
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        ctx.close()  # descarta cookies e armazenamento
        br.close()   # apaga o diretório temporário do usuário
        PARAR.unlink(missing_ok=True)
        print("[temp] contexto fechado sem salvar sessão", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
