"""Prints pelo Chrome DevTools Protocol "cru" (sem Playwright), no Chromium temporário aberto por navegador_temp.py.

Herdado do Desafio 3. Por que não Playwright: ao se anexar a abas com SharedWorkers (Databricks, ADF Studio), o
connect_over_cdp chegou a travar a aba e a sessão. Falando CDP direto com a aba, só com os comandos necessários,
nada trava. Rode com CDP_PORT=9334 (porta do navegador_temp.py).

Uso (python do tools/.venv, a partir da raiz do repo):
  cdpcap.py tabs                              lista as abas (URL mascarada)
  cdpcap.py new <url>                         abre uma aba nova
  cdpcap.py goto <filtro> <url> [espera_s]    navega a aba cuja URL contém <filtro>
  cdpcap.py click <filtro> "<texto>"          clique real de mouse no elemento visível com esse texto
  cdpcap.py xy <filtro> <x> <y>               clique real em coordenadas CSS
  cdpcap.py type <filtro> "<texto>"           digita no elemento com foco
  cdpcap.py key <filtro> <tecla>              Enter, Escape, Tab...
  cdpcap.py eval <filtro> "<js>"              executa JS e imprime o resultado (mascarado)
  cdpcap.py text <filtro>                     texto visível (mascarado)
  cdpcap.py rolar <filtro> "<título>" [px]    rola o notebook até o título (markdown) e desloca px
  cdpcap.py look <filtro> <arquivo.png>       screenshot de trabalho (mascarado), para eu conferir a tela
  cdpcap.py shot <filtro> <NN-nome> [--largura 2400 [--rolar "<título>" px]]   print final em images/, mascarado

Máscara (antes de todo print): GUID, e-mail, *.onmicrosoft.com, host e ID do workspace (adb-<id>.<n>...),
nome de usuário do Databricks e parte local do e-mail. Os valores reais ficam só em memória.
Nunca digita senha, nunca lê cookie nem token.
"""
from __future__ import annotations

import base64
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

RAIZ = Path(__file__).resolve().parents[2]
IMAGES = RAIZ / "images"
PORTA = int(os.environ.get("CDP_PORT", "9333"))
GUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
WS_RE = re.compile(r"adb-\d+\.\d+\.azuredatabricks\.net")


def _az(*args: str) -> str:
    az = shutil.which("az") or shutil.which("az.cmd") or "az"
    return subprocess.run([az, *args], check=True, capture_output=True, text=True).stdout.strip()


def load_context() -> dict:
    """Valores sensíveis da sessão, só em memória: e-mail, tenant, domínio do diretório, assinatura e, se houver,
    IDs extras gravados em contexto.local.json (ignorado pelo git), como o ID da service connection."""
    acc = json.loads(_az("account", "show", "-o", "json"))
    email = acc["user"]["name"]
    local = email.split("@")[0]
    dominio = (acc.get("tenantDefaultDomain") or "").split(".")[0]
    extras = {acc["tenantId"], acc["id"], local, local.replace("-", ""), local.replace("-", "").replace(".", ""), dominio}
    cache = Path(__file__).with_name("contexto.local.json")
    if cache.exists():
        extras |= set(json.loads(cache.read_text(encoding="utf-8")).get("extras", []))
    return {"email": email, "tenant": acc["tenantId"], "host": "", "ws_id": "",
            "extras": sorted((x for x in extras if x and len(x) >= 4), key=len, reverse=True)}


def mascarar_texto(t: str, ctx: dict) -> str:
    t = t.replace(ctx["email"], "usuario@****")
    t = WS_RE.sub("adb-****.azuredatabricks.net", t)
    for x in ctx["extras"]:
        t = re.sub(re.escape(x), "****", t, flags=re.I)
    t = EMAIL_RE.sub("usuario@****", t)
    return GUID_RE.sub("xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx", t)


MASK_JS = r"""
((email, extras) => {
  const guid = /[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/g;
  const mail = /[A-Za-z0-9._%+#-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
  const tenant = /[A-Za-z0-9-]+\.onmicrosoft\.com/gi;
  const wsurl = /adb-\d+\.\d+\.azuredatabricks\.net/g;
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const fix = s => {
    let t = s;
    if (email) t = t.replace(new RegExp(esc(email), 'gi'), 'usuario@****');
    t = t.replace(wsurl, 'adb-****.azuredatabricks.net').replace(tenant, '********.onmicrosoft.com').replace(mail, 'usuario@****');
    for (const x of extras) if (x) t = t.replace(new RegExp(esc(x), 'gi'), '****');
    return t.replace(guid, 'xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx');
  };
  let changed = 0;
  const walk = root => {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      const v = n.nodeValue;
      if (v && v.trim().length > 3) { const f = fix(v); if (f !== v) { n.nodeValue = f; changed++; } }
    }
    root.querySelectorAll && root.querySelectorAll('*').forEach(el => { if (el.shadowRoot) walk(el.shadowRoot); });
  };
  const all = [document];
  document.querySelectorAll('iframe').forEach(f => { try { if (f.contentDocument) all.push(f.contentDocument); } catch (e) {} });
  for (const d of all) {
    if (d.body) walk(d.body);
    d.querySelectorAll('input, textarea').forEach(i => { if (i.value) { const f = fix(i.value); if (f !== i.value) { i.value = f; changed++; } } });
    d.querySelectorAll('[title], [aria-label], [placeholder]').forEach(el => {
      for (const a of ['title', 'aria-label', 'placeholder']) { const v = el.getAttribute(a); if (v) { const f = fix(v); if (f !== v) el.setAttribute(a, f); } }
    });
  }
  return changed;
})(__EMAIL__, __EXTRAS__)
"""


class Aba:
    def __init__(self, filtro: str):
        alvos = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json", timeout=10).read())
        cand = [a for a in alvos if a["type"] == "page" and filtro in a["url"]]
        if not cand:
            sys.exit(f"nenhuma aba com '{filtro}'")
        self.id = cand[0]["id"]
        self.ws = websocket.create_connection(cand[0]["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        self._ids = itertools.count(1)

    def cmd(self, method: str, **params):
        i = next(self._ids)
        self.ws.send(json.dumps({"id": i, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == i:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    def js(self, expr: str):
        r = self.cmd("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def clicar_xy(self, x: float, y: float) -> None:
        for t in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.cmd("Input.dispatchMouseEvent", type=t, x=x, y=y, button="left", clickCount=1)

    def clicar_texto(self, texto: str) -> str:
        r = self.js(f"""(() => {{
          const alvo = {json.dumps(texto)};
          const els = [...document.querySelectorAll('button,a,[role=button],[role=tab],[role=option],[role=menuitem],[role=treeitem],li,span,div,p,h1,h2,h3,label')]
            .filter(e => e.offsetParent !== null && e.innerText && e.innerText.trim().includes(alvo));
          const pri = e => (/^(BUTTON|A)$/.test(e.tagName) || e.getAttribute('role')) ? 0 : 1;
          els.sort((a, b) => pri(a) - pri(b) || a.innerText.length - b.innerText.length);
          if (!els.length) return null;
          els[0].scrollIntoView({{block: 'center'}});
          const r = els[0].getBoundingClientRect();
          return [r.x + r.width / 2, r.y + r.height / 2, els[0].tagName];
        }})()""")
        if not r:
            sys.exit(f"texto não encontrado: {texto}")
        self.clicar_xy(r[0], r[1])
        return f"{r[2]} ({r[0]:.0f},{r[1]:.0f})"

    def mascarar(self, ctx: dict) -> int:
        return self.js(MASK_JS.replace("__EMAIL__", json.dumps(ctx["email"])).replace("__EXTRAS__", json.dumps(ctx["extras"]))) or 0

    def print_png(self, destino: Path) -> None:
        r = self.cmd("Page.captureScreenshot", format="png")
        destino.write_bytes(base64.b64decode(r["data"]))


def main() -> int:
    acao, args = sys.argv[1], sys.argv[2:]
    if acao == "tabs":
        ctx = load_context()
        for a in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json", timeout=10).read()):
            if a["type"] == "page":
                print(mascarar_texto(a["url"][:140], ctx))
        return 0
    if acao == "new":
        req = urllib.request.Request(f"http://127.0.0.1:{PORTA}/json/new?{args[0]}", method="PUT")
        urllib.request.urlopen(req, timeout=20).read()
        print("aba aberta")
        return 0
    aba = Aba(args[0])
    aba.cmd("Page.bringToFront")
    if acao == "goto":
        aba.cmd("Page.navigate", url=args[1])
        time.sleep(float(args[2]) if len(args) > 2 else 12)
        print("ok")
    elif acao == "click":
        print("clicado", aba.clicar_texto(args[1]))
    elif acao == "xy":
        aba.clicar_xy(float(args[1]), float(args[2]))
        print("clicado")
    elif acao == "type":
        aba.cmd("Input.insertText", text=args[1])
        print("digitado")
    elif acao == "key":
        codigos = {"Enter": 13, "Escape": 27, "Tab": 9}
        for t in ("keyDown", "keyUp"):
            aba.cmd("Input.dispatchKeyEvent", type=t, key=args[1], code=args[1],
                    windowsVirtualKeyCode=codigos.get(args[1], 0))
        print("tecla", args[1])
    elif acao == "rolar":
        print(rolar_ate(aba, args[1], int(args[2]) if len(args) > 2 else 0))
    elif acao in ("eval", "text"):
        ctx = load_context()
        v = aba.js(args[1] if acao == "eval" else "document.body.innerText.slice(0, 6000)")
        print(mascarar_texto(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False), ctx))
    elif acao in ("look", "shot"):
        ctx = load_context()
        if "--largura" in args:  # janela maior com escala menor: cabe mais sem quebrar o layout
            largura = int(args[args.index("--largura") + 1])
            aba.cmd("Emulation.setDeviceMetricsOverride", width=largura, height=round(largura * 9 / 16) - 60,
                    deviceScaleFactor=1920 / largura, mobile=False)
            time.sleep(2)
            if "--rolar" in args:
                print(rolar_ate(aba, args[args.index("--rolar") + 1], int(args[args.index("--rolar") + 2])))
                time.sleep(1)
        n = aba.mascarar(ctx)
        time.sleep(0.5)
        n += aba.mascarar(ctx)
        destino = Path(args[1]) if acao == "look" else IMAGES / f"{args[1]}.png"
        destino.parent.mkdir(parents=True, exist_ok=True)
        aba.print_png(destino)
        if "--largura" in args:
            aba.cmd("Emulation.clearDeviceMetricsOverride")
        print(f"{destino.name}: {n} trecho(s) mascarado(s)")
    return 0



def rolar_ate(aba: Aba, texto: str, deslocamento: int = 0) -> str:
    """Rola o contêiner do notebook (virtualizado) até aparecer um título com <texto>."""
    return aba.js(f"""(async () => {{
      const sc = document.querySelector('.notebook-scrollable-container') ||
                 [...document.querySelectorAll('div')].find(e => e.scrollHeight > e.clientHeight + 200 && e.clientWidth > 800);
      const alvo = {json.dumps(texto)};
      const achar = () => [...sc.querySelectorAll('h1,h2,h3,h4')].find(e => e.innerText.trim().includes(alvo));
      sc.scrollTop = 0;
      for (let y = 0; y <= sc.scrollHeight; y += 400) {{
        sc.scrollTop = y; await new Promise(r => setTimeout(r, 250));
        const h = achar();
        if (h) {{ h.scrollIntoView({{block: 'start'}}); sc.scrollTop += {deslocamento}; return 'ok ' + sc.scrollTop; }}
      }}
      return 'não achei';
    }})()""")


if __name__ == "__main__":
    sys.exit(main())
