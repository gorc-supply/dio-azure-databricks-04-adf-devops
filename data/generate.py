"""Gera os arquivos .txt da camada raw do ERP de almoxarifado fictício (semente fixa).

Uso:
    tools/.venv/Scripts/python.exe data/generate.py            # grava data/out/raw/erp_almoxarifado/<Tabela>/<Tabela>.txt
    tools/.venv/Scripts/python.exe data/generate.py --resumo   # só imprime as contagens

A função gerar() é a MESMA do Desafio 2 (onprem/data/generate.py, semente 2026, data de referência
29/11/2026), copiada sem alteração, via Desafio 3. Só a saída mudou: o Desafio 4 não tem SQL Server nem
Integration Runtime auto-hospedado, então o arquivo já nasce no layout que a cópia on-premises -> raw do
Desafio 2 gravava no lake:

    UTF-8, separador '|', cabeçalho com os nomes das colunas do SQL (PascalCase), aspas '"' com escape '\',
    datas 'yyyy-MM-dd HH:mm:ss', decimais com ponto.

Os arquivos sobem para o contêiner raw (scripts/03_dados_raw.sh) e o pl_raw_para_bronze padroniza.
Tudo é inventado: nenhum nome de empresa, CNPJ, pessoa ou material real.
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

SEED = 2026
HOJE = datetime(2026, 11, 29, 8, 0, 0)  # data de referência fixa (reprodutível)
OUT = Path(__file__).parent / "out"

N_MATERIAIS = 400
N_FORNECEDORES = 60
N_PEDIDOS = 1_000          # cabeçalhos; cada um tem 1 a 5 itens
N_MOVIMENTOS = 8_000

FAMILIAS = [
    # (descrição base, variações, unidade, faixa de preço R$)
    ("Parafuso sextavado", ["M6x20", "M8x25", "M10x30", "M12x40", "M16x50"], "PC", (0.15, 2.50)),
    ("Porca sextavada", ["M6", "M8", "M10", "M12", "M16"], "PC", (0.05, 0.90)),
    ("Arruela lisa", ["6 mm", "8 mm", "10 mm", "12 mm"], "PC", (0.02, 0.40)),
    ("Rolamento rígido de esferas", ["6203", "6204", "6205", "6305", "6306"], "PC", (18.0, 95.0)),
    ("Correia em V", ["A-38", "A-45", "B-52", "B-60"], "PC", (25.0, 80.0)),
    ("Retentor", ["35x52x7", "40x62x8", "45x65x10"], "PC", (6.0, 28.0)),
    ("Óleo hidráulico", ["ISO 46", "ISO 68"], "L", (14.0, 22.0)),
    ("Graxa de lítio", ["NLGI 2", "NLGI 3"], "KG", (28.0, 45.0)),
    ("Luva de proteção", ["nitrílica", "vaqueta", "anticorte"], "PAR", (4.5, 32.0)),
    ("Óculos de segurança", ["incolor", "fumê"], "PC", (7.0, 19.0)),
    ("Disco de corte", ["4.1/2\"", "7\"", "9\""], "PC", (3.5, 16.0)),
    ("Lixa d'água", ["grão 120", "grão 220", "grão 400"], "FL", (1.2, 3.8)),
    ("Fita isolante", ["19 mm x 10 m", "19 mm x 20 m"], "RL", (3.0, 9.0)),
    ("Abraçadeira de nylon", ["200 mm", "300 mm", "400 mm"], "PCT", (6.0, 24.0)),
    ("Chapa de aço SAE 1020", ["1,5 mm", "2,0 mm", "3,0 mm"], "KG", (6.5, 9.8)),
    ("Tubo de aço carbono", ["1/2\"", "3/4\"", "1\""], "M", (18.0, 42.0)),
    ("Mangueira hidráulica", ["R1 1/4\"", "R2 3/8\"", "R2 1/2\""], "M", (22.0, 65.0)),
    ("Filtro de ar", ["FA-120", "FA-180", "FA-240"], "PC", (35.0, 140.0)),
    ("Filtro de óleo", ["FO-08", "FO-12", "FO-20"], "PC", (22.0, 70.0)),
    ("Embalagem papelão", ["caixa P", "caixa M", "caixa G"], "PC", (1.8, 7.5)),
    ("Pallet de madeira", ["PBR 1,00x1,20"], "PC", (38.0, 62.0)),
    ("Filme stretch", ["500 mm x 25 µm"], "RL", (42.0, 78.0)),
    ("Etiqueta térmica", ["100x50", "100x150"], "RL", (18.0, 55.0)),
    ("Eletrodo revestido", ["E6013 2,5 mm", "E7018 3,25 mm"], "KG", (24.0, 48.0)),
    ("Arame MIG", ["ER70S-6 0,8 mm", "ER70S-6 1,0 mm"], "KG", (17.0, 29.0)),
]

PREFIXOS = ["Metalúrgica", "Distribuidora", "Comercial", "Indústria", "Usinagem", "Ferragens",
            "Lubrificantes", "Embalagens", "Rolamentos", "Suprimentos"]
NUCLEOS = ["Alvorada", "Boa Vista", "Cerrado", "Delta Sul", "Estrela Norte", "Ferro Velho", "Graúna",
           "Horizonte", "Ipê Roxo", "Jatobá", "Lagoa Azul", "Mandacaru", "Nascente", "Oriente",
           "Pedra Branca", "Quaresma", "Rio Claro", "Serra Alta", "Tabocas", "Vale Verde"]
SUFIXOS = ["Ltda", "S.A.", "Eireli", "ME", "Ltda EPP"]
UFS = ["PE", "PE", "PE", "SP", "SP", "SP", "SP", "MG", "PR", "SC", "RS", "BA", "CE", "PB", "GO"]
CENTROS_CUSTO = ["CC-1100 Produção", "CC-1200 Manutenção", "CC-1300 Ferramentaria",
                 "CC-2100 Logística", "CC-2200 Expedição", "CC-3100 Qualidade", "CC-4100 Segurança"]


def sql_str(v: str) -> str:
    return "N'" + v.replace("'", "''") + "'"


def sql_dt(d: datetime) -> str:
    return "'" + d.strftime("%Y-%m-%dT%H:%M:%S") + "'"


def dec(x: float, casas: int) -> str:
    return str(Decimal(str(round(x, casas))))


def gerar(rng: random.Random) -> dict[str, list[tuple]]:
    # ----------------------------------------------------------------- Materiais
    materiais = []
    catalogo = [(f, v, u, p) for f, vs, u, p in FAMILIAS for v in vs]
    for i in range(1, N_MATERIAIS + 1):
        fam, var, un, faixa = catalogo[(i - 1) % len(catalogo)]
        lote = (i - 1) // len(catalogo)
        desc = f"{fam} {var}" + (f" - lote técnico {lote}" if lote else "")
        consumo_dia = rng.uniform(0.5, 60)
        lead = rng.randint(5, 45)
        seg = round(consumo_dia * rng.uniform(3, 10))
        pp = round(consumo_dia * lead + seg)
        materiais.append((i, f"MAT-{i:06d}", desc, un, None, pp, seg, faixa, consumo_dia,
                          HOJE - timedelta(days=rng.randint(0, 365), minutes=rng.randint(0, 1440))))

    # Classe ABC pelo valor de consumo anual estimado (consumo x preço médio): 20% A, 30% B, 50% C
    valor = sorted(materiais, key=lambda m: -(m[8] * sum(m[7]) / 2))
    classes = {}
    for pos, m in enumerate(valor):
        classes[m[0]] = "A" if pos < 0.2 * N_MATERIAIS else ("B" if pos < 0.5 * N_MATERIAIS else "C")

    # ----------------------------------------------------------------- Fornecedores
    fornecedores, usados = [], set()
    for i in range(1, N_FORNECEDORES + 1):
        while True:
            nome = f"{rng.choice(PREFIXOS)} {rng.choice(NUCLEOS)} {rng.choice(SUFIXOS)}"
            if nome not in usados:
                usados.add(nome)
                break
        uf = rng.choice(UFS)
        lead = rng.randint(3, 12) if uf == "PE" else rng.randint(7, 35)
        fornecedores.append((i, f"FOR-{i:05d}", nome, uf, lead,
                             HOJE - timedelta(days=rng.randint(0, 400), minutes=rng.randint(0, 1440))))

    # ----------------------------------------------------------------- Pedidos de compra
    pedidos, id_item = [], 0
    for n in range(N_PEDIDOS):
        pedido = 4500000001 + n
        forn = rng.choice(fornecedores)
        emissao = HOJE - timedelta(days=rng.randint(0, 180), hours=rng.randint(0, 10))
        for item in range(1, rng.randint(1, 5) + 1):
            id_item += 1
            mat = rng.choice(materiais)
            qtd = rng.choice([10, 20, 25, 50, 100, 200, 250, 500, 1000]) if mat[3] == "PC" else rng.randint(5, 300)
            preco = rng.uniform(*mat[7])
            entrega = emissao + timedelta(days=forn[4] + rng.randint(-2, 10))
            atualizado = min(HOJE, emissao + timedelta(days=rng.randint(0, 20)))
            pedidos.append((id_item, pedido, item * 10, mat[0], forn[0], qtd, preco, emissao, entrega, atualizado))

    # ----------------------------------------------------------------- Movimentos de estoque
    movimentos = []
    for i in range(1, N_MOVIMENTOS + 1):
        mat = rng.choice(materiais)
        tipo = rng.choices(["ENTRADA", "SAIDA", "AJUSTE"], weights=[30, 65, 5])[0]
        base = mat[8] * rng.uniform(0.5, 8)
        qtd = round(base if tipo != "AJUSTE" else base * rng.choice([-0.1, -0.05, 0.05]), 3)
        if mat[3] in ("PC", "PAR", "PCT", "FL", "RL"):
            qtd = float(round(qtd)) or 1.0
        data = HOJE - timedelta(days=rng.randint(0, 90), minutes=rng.randint(0, 1440))
        cc = "CC-2100 Logística" if tipo == "ENTRADA" else rng.choice(CENTROS_CUSTO)
        movimentos.append((i, data, mat[0], tipo, qtd, cc, data + timedelta(minutes=rng.randint(0, 120))))

    return {"materiais": materiais, "classes": classes, "fornecedores": fornecedores,
            "pedidos": pedidos, "movimentos": movimentos}



# ----------------------------------------------------------------------------- saída raw (.txt)
def _dt(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def tabelas_raw(d: dict) -> dict[str, tuple[list[str], list[list]]]:
    """Mesmas colunas do ERP_Almoxarifado do Desafio 2 (onprem/sql/01_create_database.sql)."""
    mats = [[m[0], m[1], m[2], m[3], d["classes"][m[0]], m[5], m[6], _dt(m[9])] for m in d["materiais"]]
    forn = [[f[0], f[1], f[2], f[3], f[4], _dt(f[5])] for f in d["fornecedores"]]
    peds = [[p[0], p[1], p[2], p[3], p[4], dec(p[5], 3), dec(p[6], 4), _dt(p[7].replace(hour=0)),
             _dt(p[8].replace(hour=0)), _dt(p[9])] for p in d["pedidos"]]
    movs = [[m[0], _dt(m[1]), m[2], m[3], dec(m[4], 3), m[5], _dt(m[6])] for m in d["movimentos"]]
    return {
        "Materiais": (["IdMaterial", "CodMaterial", "Descricao", "Unidade", "ClasseABC", "PontoPedido",
                       "EstoqueSeguranca", "DataAtualizacao"], mats),
        "Fornecedores": (["IdFornecedor", "CodFornecedor", "RazaoSocial", "UF", "LeadTimeMedioDias",
                          "DataAtualizacao"], forn),
        "PedidosCompra": (["IdPedidoItem", "Pedido", "Item", "IdMaterial", "IdFornecedor", "Quantidade",
                           "PrecoUnitario", "DataEmissao", "DataEntregaPrevista", "DataAtualizacao"], peds),
        "MovimentosEstoque": (["IdMovimento", "DataMovimento", "IdMaterial", "TipoMovimento", "Quantidade",
                               "CentroCusto", "DataAtualizacao"], movs),
    }


def escrever_txt(d: dict) -> list[tuple[str, int, int]]:
    out = []
    for nome, (cols, linhas) in tabelas_raw(d).items():
        arq = OUT / "raw" / "erp_almoxarifado" / nome / f"{nome}.txt"
        arq.parent.mkdir(parents=True, exist_ok=True)
        with arq.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="|", quotechar='"', escapechar="\\", doublequote=False,
                           quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
            w.writerow(cols)
            w.writerows(linhas)
        out.append((arq.relative_to(OUT).as_posix(), len(linhas), arq.stat().st_size))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--resumo", action="store_true")
    args = ap.parse_args()
    d = gerar(random.Random(SEED))
    print(f"Materiais={len(d['materiais'])} Fornecedores={len(d['fornecedores'])} "
          f"PedidosCompra={len(d['pedidos'])} MovimentosEstoque={len(d['movimentos'])}")
    if not args.resumo:
        for nome, n, size in escrever_txt(d):
            print(f"Gravado data/out/{nome}: {n} linhas, {size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
