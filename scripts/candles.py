"""Gera gráficos de candles animados em SVG para o README do perfil.

Ibovespa: Yahoo Finance (^BVSP). Bitcoin: Binance (BTCUSDT, endpoint público de dados).
Só usa a biblioteca padrão do Python. Saída: dist/ibov.svg, dist/ibov-dark.svg,
dist/btc.svg e dist/btc-dark.svg.
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

DIAS = 60
LARGURA, ALTURA = 880, 300
TOPO, BASE, ESQ, DIR = 70, 34, 16, 78

TEMAS = {
    "claro": {"fundo": "#ffffff", "borda": "#d0d7de", "texto": "#1f2328", "sub": "#59636e",
              "grade": "#eaeef2", "alta": "#1a7f37", "baixa": "#cf222e", "media": "#8250df"},
    "escuro": {"fundo": "#0d1117", "borda": "#30363d", "texto": "#e6edf3", "sub": "#9198a1",
               "grade": "#161b22", "alta": "#2ea043", "baixa": "#f85149", "media": "#a371f7"},
}


def baixar_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def ibovespa():
    dados = baixar_json("https://query1.finance.yahoo.com/v8/finance/chart/%5EBVSP?range=6mo&interval=1d")
    r = dados["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    velas = []
    for i, ts in enumerate(r["timestamp"]):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None not in (o, h, l, c):
            velas.append((ts, o, h, l, c))
    return velas


def bitcoin():
    dados = baixar_json("https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=200")
    return [(k[0] // 1000, float(k[1]), float(k[2]), float(k[3]), float(k[4])) for k in dados]


def fmt_br(valor, casas=0):
    s = f"{valor:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def media_movel(fechamentos, n=20):
    return [None if i + 1 < n else sum(fechamentos[i + 1 - n:i + 1]) / n for i in range(len(fechamentos))]


def gerar_svg(velas, titulo, prefixo, sufixo, tema, periodo="pregões"):
    t = TEMAS[tema]
    fech = [v[4] for v in velas]
    mm = media_movel(fech)[-DIAS:]
    velas = velas[-DIAS:]
    maxi = max(v[2] for v in velas)
    mini = min(v[3] for v in velas)
    folga = (maxi - mini) * 0.06
    maxi, mini = maxi + folga, mini - folga

    area_l = LARGURA - ESQ - DIR
    area_a = ALTURA - TOPO - BASE
    passo = area_l / len(velas)
    corpo = max(2.0, passo * 0.62)

    def y(p):
        return TOPO + (maxi - p) / (maxi - mini) * area_a

    ultimo, anterior = velas[-1][4], velas[-2][4]
    var = (ultimo / anterior - 1) * 100
    cor_var = t["alta"] if var >= 0 else t["baixa"]
    sinal = "+" if var >= 0 else ""
    data = datetime.fromtimestamp(velas[-1][0], tz=timezone.utc).strftime("%d/%m/%Y")

    p = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARGURA}" height="{ALTURA}" '
             f'viewBox="0 0 {LARGURA} {ALTURA}" role="img" aria-label="{titulo}: gráfico de candles diário">')
    p.append("<style>"
             ".v{transform-box:fill-box;transform-origin:center;transform:scaleY(0);opacity:0;"
             "animation:sobe .45s ease-out forwards}"
             "@keyframes sobe{to{transform:scaleY(1);opacity:1}}"
             f".mm{{stroke-dasharray:3000;stroke-dashoffset:3000;animation:risca 2.2s ease-in-out {len(velas)*0.04:.2f}s forwards}}"
             "@keyframes risca{to{stroke-dashoffset:0}}"
             ".pulso{animation:pulsa 1.6s ease-in-out infinite}"
             "@keyframes pulsa{50%{opacity:.25}}"
             "text{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif}"
             "</style>")
    p.append(f'<rect x=".5" y=".5" width="{LARGURA-1}" height="{ALTURA-1}" rx="10" fill="{t["fundo"]}" stroke="{t["borda"]}"/>')

    # Cabeçalho
    p.append(f'<text x="{ESQ+4}" y="30" font-size="17" font-weight="600" fill="{t["texto"]}">{titulo}</text>')
    p.append(f'<text x="{ESQ+4}" y="50" font-size="12" fill="{t["sub"]}">Diário · últimos {len(velas)} {periodo} · média de 20 · {data}</text>')
    p.append(f'<text x="{LARGURA-DIR+60}" y="30" font-size="17" font-weight="600" text-anchor="end" fill="{t["texto"]}">'
             f'{prefixo}{fmt_br(ultimo)}{sufixo}</text>')
    p.append(f'<text x="{LARGURA-DIR+60}" y="50" font-size="13" font-weight="600" text-anchor="end" fill="{cor_var}">'
             f'{sinal}{fmt_br(var, 2)}%</text>')

    # Grade e escala de preço
    for i in range(5):
        preco = mini + (maxi - mini) * i / 4
        yy = y(preco)
        p.append(f'<line x1="{ESQ}" x2="{LARGURA-DIR}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{t["grade"]}"/>')
        p.append(f'<text x="{LARGURA-DIR+8}" y="{yy+4:.1f}" font-size="11" fill="{t["sub"]}">{fmt_br(preco)}</text>')

    # Candles
    for i, (_, o, h, l, c) in enumerate(velas):
        cx = ESQ + passo * i + passo / 2
        cor = t["alta"] if c >= o else t["baixa"]
        topo, fundo = y(max(o, c)), y(min(o, c))
        alt = max(1.0, fundo - topo)
        p.append(f'<g class="v" style="animation-delay:{i*0.04:.2f}s">'
                 f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(h):.1f}" y2="{y(l):.1f}" stroke="{cor}" stroke-width="1.2"/>'
                 f'<rect x="{cx-corpo/2:.1f}" y="{topo:.1f}" width="{corpo:.1f}" height="{alt:.1f}" rx="1" fill="{cor}"/></g>')

    # Média móvel de 20
    pontos = [f"{ESQ + passo*i + passo/2:.1f},{y(m):.1f}" for i, m in enumerate(mm) if m is not None]
    if len(pontos) > 1:
        p.append(f'<polyline class="mm" points="{" ".join(pontos)}" fill="none" stroke="{t["media"]}" stroke-width="1.6" opacity=".85"/>')

    # Marcador do último preço
    yu = y(ultimo)
    p.append(f'<line x1="{ESQ}" x2="{LARGURA-DIR}" y1="{yu:.1f}" y2="{yu:.1f}" stroke="{cor_var}" stroke-dasharray="3 4" opacity=".6"/>')
    p.append(f'<circle class="pulso" cx="{LARGURA-DIR-passo/2:.1f}" cy="{yu:.1f}" r="3.5" fill="{cor_var}"/>')

    p.append(f'<text x="{ESQ+4}" y="{ALTURA-12}" font-size="10.5" fill="{t["sub"]}">Atualizado automaticamente pelo GitHub Actions</text>')
    p.append("</svg>")
    return "\n".join(p)


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(saida, exist_ok=True)
    ativos = [
        ("ibov", "Ibovespa · referência do mini índice (WIN)", "", " pts", ibovespa, "pregões"),
        ("btc", "Bitcoin · BTC/USDT", "US$ ", "", bitcoin, "dias"),
    ]
    for nome, titulo, prefixo, sufixo, fonte, periodo in ativos:
        velas = fonte()
        for tema, arq in (("claro", f"{nome}.svg"), ("escuro", f"{nome}-dark.svg")):
            with open(os.path.join(saida, arq), "w", encoding="utf-8") as f:
                f.write(gerar_svg(velas, titulo, prefixo, sufixo, tema, periodo))
        print(f"{nome}: {len(velas)} velas baixadas, último fechamento {velas[-1][4]}")


if __name__ == "__main__":
    main()
