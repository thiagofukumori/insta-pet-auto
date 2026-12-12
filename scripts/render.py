"""Gera as imagens JPEG (1080x1350) de cada post em docs/media/<id>/<n>.jpg.

Uso: python scripts/render.py            -> renderiza posts novos ou que mudaram
     python scripts/render.py --todos    -> renderiza tudo de novo (menos os já publicados)
     python scripts/render.py <post_id>  -> renderiza um post
Precisa do Google Chrome (ou Chromium) e do Pillow.
"""
import hashlib
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"
MIDIA = RAIZ / "docs" / "media"
FONTES = RAIZ / "assets" / "fonts"
FOTOS = RAIZ / "assets" / "produtos"
EXT_FOTO = {".jpg", ".jpeg", ".png", ".webp"}
EXT_VIDEO = {".mp4", ".mov", ".m4v", ".webm"}
W, H = 1080, 1350

TEMAS = {
    "natal":     {"fundo": "#FFF6EC", "destaque": "#C8102E", "secundaria": "#1F6B45", "texto": "#2B1D14"},
    "reveillon": {"fundo": "#0F1B3D", "destaque": "#F2C14E", "secundaria": "#7FA7FF", "texto": "#FFFFFF"},
    "verao":     {"fundo": "#E8F8F5", "destaque": "#0E9384", "secundaria": "#F59E0B", "texto": "#10302C"},
    "geral":     {"fundo": "#FFF4E8", "destaque": "#E8590C", "secundaria": "#7048E8", "texto": "#2B1D14"},
}

e = html.escape


def fotos_produto(codigo):
    """Fotos em assets/produtos/<codigo>/, em ordem alfabética (ex.: 1.jpg, 2.jpg)."""
    pasta = FOTOS / codigo
    return sorted(p for p in pasta.glob("*") if p.suffix.lower() in EXT_FOTO) if pasta.exists() else []


def videos_produto(codigo):
    pasta = FOTOS / codigo
    return sorted(p for p in pasta.glob("*") if p.suffix.lower() in EXT_VIDEO) if pasta.exists() else []


def assinatura_arquivos(arquivos):
    h = hashlib.sha256()
    for a in arquivos:
        h.update(a.name.encode())
        h.update(hashlib.sha256(a.read_bytes()).digest())
    return h.hexdigest()


def chrome_bin():
    for nome in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(nome):
            return shutil.which(nome)
    raise SystemExit("Chrome/Chromium não encontrado")


def css(t):
    return f"""
@font-face {{ font-family: Inter; src: url('file://{FONTES}/Inter-Regular.otf'); font-weight: 400; }}
@font-face {{ font-family: Inter; src: url('file://{FONTES}/Inter-SemiBold.otf'); font-weight: 600; }}
@font-face {{ font-family: Inter; src: url('file://{FONTES}/Inter-Bold.otf'); font-weight: 700; }}
@font-face {{ font-family: Inter; src: url('file://{FONTES}/Inter-ExtraBold.otf'); font-weight: 800; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ font-family: Inter, 'Noto Color Emoji', sans-serif; background: {t['fundo']}; color: {t['texto']};
       display: flex; flex-direction: column; padding: 96px 88px 72px; }}
.topo {{ display: flex; justify-content: space-between; font-size: 30px; font-weight: 600; opacity: .75; }}
.conteudo {{ flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 40px; }}
.emoji {{ font-size: 190px; line-height: 1; }}
h1 {{ font-size: 96px; line-height: 1.05; font-weight: 800; letter-spacing: -2px; }}
h2 {{ font-size: 64px; line-height: 1.1; font-weight: 800; letter-spacing: -1px; color: {t['destaque']}; }}
.sub {{ font-size: 44px; line-height: 1.3; font-weight: 600; color: {t['destaque']}; }}
p {{ font-size: 46px; line-height: 1.45; }}
ul {{ list-style: none; display: flex; flex-direction: column; gap: 26px; }}
li {{ font-size: 44px; line-height: 1.3; font-weight: 600; padding-left: 64px; position: relative; }}
li::before {{ content: ''; position: absolute; left: 0; top: 14px; width: 30px; height: 30px; border-radius: 50%;
             background: {t['secundaria']}; }}
.cartao {{ background: rgba(255,255,255,.65); border-radius: 48px; padding: 48px 56px; display: flex; flex-direction: column; gap: 20px;
          border: 4px solid {t['destaque']}; }}
.reveillon .cartao {{ background: rgba(255,255,255,.06); }}
.codigo {{ display: inline-block; align-self: flex-start; background: {t['destaque']}; color: {t['fundo']}; font-weight: 800;
          font-size: 40px; padding: 14px 30px; border-radius: 999px; letter-spacing: 2px; }}
.preco {{ font-size: 48px; font-weight: 700; color: {t['secundaria']}; }}
.cta-codigos {{ display: flex; flex-wrap: wrap; gap: 20px; }}
.rodape {{ display: flex; justify-content: space-between; align-items: center; font-size: 30px; font-weight: 600; }}
.foto {{ width: 100%; border-radius: 36px; object-fit: cover; background: #fff; display: block; }}
.foto-capa {{ height: 560px; }}
.foto-produto {{ height: 400px; object-fit: contain; }}
.barra {{ height: 10px; width: 160px; border-radius: 10px; background: {t['destaque']}; }}
"""


def corpo_slide(s, produtos):
    tipo = s["tipo"]
    if tipo == "capa":
        foto = fotos_produto(s["foto"])[:1] if s.get("foto") else []
        topo = (f'<img class="foto foto-capa" src="{foto[0].as_uri()}">' if foto
                else f'<div class="emoji">{e(s["emoji"])}</div>')
        return (f'{topo}<div class="barra"></div>'
                f'<h1>{e(s["titulo"])}</h1><div class="sub">{e(s["subtitulo"])}</div>')
    if tipo == "lista":
        itens = "".join(f"<li>{e(i)}</li>" for i in s["itens"])
        return f'<h2>{e(s["titulo"])}</h2><ul>{itens}</ul>'
    if tipo == "texto":
        return (f'<div class="emoji" style="font-size:140px">{e(s.get("emoji", "💡"))}</div>'
                f'<h2>{e(s["titulo"])}</h2><p>{e(s["texto"])}</p>')
    if tipo == "produto":
        p = produtos[s["codigo"]]
        foto = fotos_produto(p["codigo"])[:1]
        topo = (f'<img class="foto foto-produto" src="{foto[0].as_uri()}">' if foto
                else f'<div class="emoji" style="font-size:150px">{e(p["emoji"])}</div>')
        return (f'<div class="cartao">{topo}'
                f'<h2>{e(p["nome"])}</h2><p>{e(p["descricao"])}</p>'
                f'<div class="preco">{e(p["preco"])}*</div><div class="codigo">CÓDIGO {e(p["codigo"])}</div>'
                f'<p style="font-size:26px;opacity:.7">*preço pode mudar, confira o valor atual no link</p></div>')
    if tipo == "cta":
        cods = "".join(f'<div class="codigo">{e(c)}</div>' for c in s["codigos"])
        return ('<div class="emoji">🔗</div><h1>Link na bio!</h1>'
                '<p>Toque no link do perfil e procure o código:</p>'
                f'<div class="cta-codigos">{cods}</div>'
                '<p style="font-size:34px;opacity:.8">Salve este post e mande pra quem tem pet 🐶🐱</p>')
    raise ValueError(f"tipo de slide desconhecido: {tipo}")


def html_slide(post, idx, total, cfg, produtos):
    t = TEMAS.get(post.get("tema"), TEMAS["geral"])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css(t)}</style></head>
<body class="{e(post.get('tema', 'geral'))}">
<div class="topo"><span>{e(cfg['nome_marca'])}</span><span>{idx}/{total}</span></div>
<div class="conteudo">{corpo_slide(post['slides'][idx - 1], produtos)}</div>
<div class="rodape"><span>{e(cfg['perfil'])}</span><span>{'arrasta pro lado →' if idx < total else '#publi'}</span></div>
</body></html>"""


def renderizar(post, cfg, produtos, chrome):
    pasta = MIDIA / post["id"]
    pasta.mkdir(parents=True, exist_ok=True)
    total = len(post["slides"])
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(1, total + 1):
            arq_html = Path(tmp) / f"{i}.html"
            arq_png = Path(tmp) / f"{i}.png"
            arq_html.write_text(html_slide(post, i, total, cfg, produtos), encoding="utf-8")
            subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                            "--allow-file-access-from-files", f"--window-size={W},{H}",
                            "--force-device-scale-factor=1", "--virtual-time-budget=3000",
                            f"--screenshot={arq_png}", arq_html.as_uri()],
                           check=True, capture_output=True, timeout=120)
            Image.open(arq_png).convert("RGB").crop((0, 0, W, H)).save(pasta / f"{i}.jpg", "JPEG", quality=90)
        story(post, cfg, pasta, Path(tmp), chrome)
    # remove sobras se o post encolheu
    for extra in pasta.glob("*.jpg"):
        if extra.stem.isdigit() and int(extra.stem) > total:
            extra.unlink()
    print(f"ok {post['id']} ({total} slides)")


def story(post, cfg, pasta, tmp, chrome):
    """Story 1080x1920 com a capa do carrossel e o convite para ver o post / link na bio."""
    t = TEMAS.get(post.get("tema"), TEMAS["geral"])
    cods = "".join(f'<span class="cod">{e(c)}</span>' for c in post["produtos"])
    rodape = (f'<div class="t2">Link na bio · código</div><div class="cods">{cods}</div>' if post["produtos"]
              else '<div class="t2">Veja o post completo no perfil</div>')
    html_txt = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Inter; src: url('file://{FONTES}/Inter-ExtraBold.otf'); font-weight: 800; }}
@font-face {{ font-family: Inter; src: url('file://{FONTES}/Inter-SemiBold.otf'); font-weight: 600; }}
html,body{{margin:0;width:1080px;height:1920px;overflow:hidden}}
body{{background:{t['fundo']};color:{t['texto']};font-family:Inter,'Noto Color Emoji',sans-serif;display:flex;flex-direction:column;
align-items:center;justify-content:center;gap:44px}}
.t1{{font-size:72px;font-weight:800;color:{t['destaque']}}}
img{{width:900px;border-radius:40px;box-shadow:0 20px 60px rgba(0,0,0,.25)}}
.t2{{font-size:52px;font-weight:600}}
.cods{{display:flex;gap:18px;flex-wrap:wrap;justify-content:center;max-width:960px}}
.cod{{background:{t['destaque']};color:{t['fundo']};font-weight:800;font-size:48px;padding:14px 32px;border-radius:999px}}
.perfil{{font-size:40px;font-weight:600;opacity:.8}}
</style></head><body><div class="t1">NOVO POST 🐾</div><img src="{(pasta / '1.jpg').as_uri()}">
{rodape}<div class="perfil">{e(cfg['perfil'])}</div></body></html>"""
    arq_html, arq_png = tmp / "story.html", tmp / "story.png"
    arq_html.write_text(html_txt, encoding="utf-8")
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--allow-file-access-from-files", "--window-size=1080,1920", "--force-device-scale-factor=1",
                    "--virtual-time-budget=3000", f"--screenshot={arq_png}", arq_html.as_uri()],
                   check=True, capture_output=True, timeout=120)
    Image.open(arq_png).convert("RGB").crop((0, 0, 1080, 1920)).save(pasta / "story.jpg", "JPEG", quality=90)


def main():
    cfg = json.loads((DADOS / "config.json").read_text(encoding="utf-8"))
    produtos = {p["codigo"]: p for p in json.loads((DADOS / "products.json").read_text(encoding="utf-8"))}
    posts = json.loads((DADOS / "posts.json").read_text(encoding="utf-8"))
    args = sys.argv[1:]
    chrome = chrome_bin()
    for post in posts:
        if args and args[0] not in ("--todos",) and post["id"] not in args:
            continue
        if post["status"] == "publicado" or post.get("formato") == "reels":
            continue
        assinatura = hashlib.sha256(json.dumps(
            [post["slides"], post.get("tema"), cfg["perfil"], cfg["nome_marca"],
             [produtos[c] | {"link_afiliado": ""} for c in post["produtos"]],
             [assinatura_arquivos(fotos_produto(c)) for c in post["produtos"]],
             Path(__file__).read_text(encoding="utf-8")], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        arq_hash = MIDIA / post["id"] / ".assinatura"
        if not args and arq_hash.exists() and arq_hash.read_text() == assinatura:
            continue
        renderizar(post, cfg, produtos, chrome)
        arq_hash.write_text(assinatura)


if __name__ == "__main__":
    main()
