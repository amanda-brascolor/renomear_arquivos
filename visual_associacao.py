"""Imagem de desempenho da associacao, para leitores nao tecnicos.

Le diagnostico_associacao.csv (saida de associacao.py) e desenha so numeros
agregados: nenhum nome, valor ou codigo de documento entra na imagem.

Uso: python visual_associacao.py [entrada.csv] [saida.png] [periodo]
Exemplo: python visual_associacao.py diagnostico_associacao_fev.csv visuais/desempenho_associacao_fev2026.png "Fevereiro/2026"
"""
import csv, collections, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
entrada = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "diagnostico_associacao.csv"
saida = Path(sys.argv[2]) if len(sys.argv) > 2 else BASE / "visuais" / "desempenho_associacao_jan2026.png"
saida.parent.mkdir(exist_ok=True)
periodo = sys.argv[3] if len(sys.argv) > 3 else "Janeiro/2026"
rows = [r for r in csv.DictReader(open(entrada, encoding="utf-8-sig"))
        if not r["lote"].startswith("arquivos_pdf") and r["conferencia_gabarito"] != "SEM_GABARITO"
        and r["status"] != "SEM_ESPELHO"]  # dia sem _ESPELHO: nao ha com o que associar

GRUPOS = [  # (rotulo leigo, tipos)
    ("Comprovante de pagamento de boleto", {"COMPROVANTE_PAGAMENTO_BOLETO"}),
    ("Boleto (cobrança)", {"BOLETO_COBRANCA"}),
    ("Comprovante de transferência / Pix", {"COMPROVANTE_TRANSFERENCIA"}),
    ("Nota fiscal", {"NOTA_FISCAL"}),
    ("Tipo ainda não reconhecido", {"NAO_IDENTIFICADO"}),
    ("Tributos e guias de arrecadação", {"COMPROVANTE_PAGAMENTO_TRIBUTO", "DOCUMENTO_ARRECADACAO"}),
    ("Férias", {"AVISO_RECIBO_FERIAS"}),
    ("Recibo de autônomo", {"RECIBO_AUTONOMO"}),
    ("Outros (internos, faturas)", {"ADMINISTRATIVO_INTERNO", "FATURA"}),
]
FAIXA = "Um arquivo para vários títulos (fretes)"
por = collections.defaultdict(collections.Counter)
for r in rows:
    if " " in r["gabarito"]:
        g = FAIXA
    else:
        g = next((n for n, t in GRUPOS if r["tipo"] in t), "Outros (internos, faturas)")
    por[g][r["conferencia_gabarito"]] += 1
ordem = [n for n, _ in GRUPOS[:5]] + [FAIXA] + [n for n, _ in GRUPOS[5:]]
tot = collections.Counter(r["conferencia_gabarito"] for r in rows)
N = sum(tot.values()); C, R, E = tot["CERTO"], tot["REVISAO"], tot["ERRADO"]

# tokens (paleta de status de referencia)
BG, INK, INK2, GRID = "#ffffff", "#191919", "#666666", "#e7e7e7"
VERDE, AMBAR, VERM = "#0aac23", "#fbb315", "#dc3c3d"
F = "C:/Windows/Fonts/"
def fonte(nome, t): return ImageFont.truetype(F + nome, t)
f_tit, f_sub = fonte("segoeuib.ttf", 46), fonte("segoeui.ttf", 26)
f_hero, f_hero2 = fonte("segoeuib.ttf", 120), fonte("segoeui.ttf", 30)
f_big, f_lab, f_sm, f_smb = fonte("segoeuib.ttf", 34), fonte("segoeui.ttf", 25), fonte("segoeui.ttf", 22), fonte("segoeuib.ttf", 22)

W, H = 1800, 1900
img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img)
M = 80
pct = lambda x, n: f"{100 * x / n:.1f}".replace(".", ",") + "%"

d.text((M, 60), "Associação automática de documentos ao _ESPELHO", font=f_tit, fill=INK)
d.text((M, 122), f"{periodo} · {N:,} documentos conferidos contra a renomeação feita à mão".replace(",", "."),
       font=f_sub, fill=INK2)

# --- hero ---
y = 200
d.text((M, y), pct(C, C + E), font=f_hero, fill=INK)
hx = M + d.textlength(pct(C, C + E), font=f_hero) + 36
d.text((hx, y + 30), "de acerto quando o sistema decide sozinho", font=f_hero2, fill=INK)
d.text((hx, y + 78), f"{C} certos em {C + E} decisões. Na dúvida, ele não chuta: separa para uma pessoa conferir.",
       font=f_sm, fill=INK2)

# --- barra 100% ---
y = 400
d.text((M, y), "O que aconteceu com cada documento", font=f_big, fill=INK)
y += 60; bw = W - 2 * M; bh = 64; x = M; GAP = 4
for n, cor in ((C, VERDE), (R, AMBAR), (E, VERM)):
    w = bw * n / N
    d.rounded_rectangle((x, y, x + w - GAP, y + bh), radius=6, fill=cor)
    x += w
# rotulos abaixo da barra
legs = [(VERDE, "Acertou", C, "ligou ao título certo"),
        (AMBAR, "Pediu conferência", R, "ficou em dúvida e separou para revisão"),
        (VERM, "Errou", E, "ligou ao título errado*")]
lx = M; ly = y + bh + 22
for cor, nome, n, desc in legs:
    d.rounded_rectangle((lx, ly + 6, lx + 22, ly + 28), radius=4, fill=cor)
    d.text((lx + 34, ly), f"{nome}: {n} ({pct(n, N)})", font=f_lab, fill=INK)
    d.text((lx + 34, ly + 34), desc, font=f_sm, fill=INK2)
    lx += 560

# --- por tipo ---
y = 700
d.text((M, y), "Por tipo de documento", font=f_big, fill=INK)
d.text((M, y + 46), "Cada barra mostra todos os documentos daquele tipo; o número à direita é a taxa de acerto total.",
       font=f_sm, fill=INK2)
y += 100
LW = 520; BX = M + LW; BW = W - M - BX - 290
maxn = max(sum(por[g].values()) for g in ordem)
rh, rgap = 44, 18
for g in ordem:
    c = por[g]; n = sum(c.values())
    d.text((M, y + 6), g, font=f_lab, fill=INK)
    x = BX
    for k, cor in (("CERTO", VERDE), ("REVISAO", AMBAR), ("ERRADO", VERM)):
        if c[k]:
            w = BW * c[k] / maxn
            d.rounded_rectangle((x, y, x + max(w - 3, 2), y + rh), radius=4, fill=cor)
            x += w
    d.text((x + 14, y + 8), f"{n} docs", font=f_sm, fill=INK2)
    d.text((W - M - d.textlength(pct(c['CERTO'], n), font=f_smb), y + 8), pct(c["CERTO"], n), font=f_smb, fill=INK)
    y += rh + rgap

# --- notas ---
y += 14
d.line((M, y, W - M, y), fill=GRID, width=2); y += 20
NOTAS = {
    "Janeiro/2026": [
        "* Nos 12 erros restantes, o sistema tem evidência mais forte que o nome manual. 4 nomes manuais já foram corrigidos com a área.",
        "As primeiras regras foram ajustadas com janeiro e as de dezembro, com os dois meses; em fevereiro o acerto foi de 99,2%.",
        "Nenhum arquivo foi renomeado. A revisão restante depende de decisões da área (folha, internos) ou de OCR melhor.",
    ],
    "Fevereiro/2026": [
        "As primeiras regras foram ajustadas com janeiro; as de 14 e 15/12 usaram também fevereiro (não é mais teste independente).",
        "Os dias 24, 25 e 26 ficaram de fora (37 documentos): essas pastas não têm _ESPELHO. Nenhum arquivo foi renomeado.",
        "* 3 erros confirmados pela área; nos outros 3, o sistema tem evidência mais forte. 1 nome manual corrigido com a área.",
    ],
}
notas = NOTAS.get(periodo, ["Nenhum arquivo foi renomeado."])
for t in notas:
    d.text((M, y), t, font=f_sm, fill=INK2); y += 34

img = img.crop((0, 0, W, y + 40))
img.save(saida, optimize=True)
print(saida, img.size, dict(tot))
