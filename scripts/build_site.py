"""Gera as páginas do GitHub Pages:
- docs/index.html   -> página "link na bio" com os produtos e links de afiliado
- docs/previa.html  -> prévia da fila de posts (imagens + legenda) para revisão
"""
import html
from urllib.parse import quote
import json
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"
DOCS = RAIZ / "docs"
e = html.escape

ESTILO = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;background:#FFF4E8;color:#2B1D14;line-height:1.45}
main{max-width:560px;margin:0 auto;padding:28px 16px 56px}
header{text-align:center}
.avatar{width:96px;height:96px;border-radius:50%;object-fit:cover;border:3px solid #E8590C;background:#fff}
h1{font-size:25px;margin-top:10px}
.tag{opacity:.8;margin:4px 0 14px}
.botoes{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-bottom:14px}
.btn{display:inline-block;text-decoration:none;font-weight:700;font-size:15px;border-radius:999px;padding:10px 16px;
     background:#E8590C;color:#fff}
.btn.sec{background:#fff;color:#2B1D14;border:2px solid #E8590C33}
.selos{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:6px 0 18px}
.selo{background:#fff;border-radius:14px;padding:10px 6px;font-size:12.5px;text-align:center;box-shadow:0 1px 3px #0001}
.selo b{display:block;font-size:20px}
.aviso-topo{font-size:13px;background:#fff;border-left:4px solid #E8590C;border-radius:10px;padding:10px 12px;margin-bottom:16px}
h2{font-size:19px;margin:26px 0 10px}
input{width:100%;padding:14px 16px;border-radius:14px;border:2px solid #E8590C33;font-size:17px;margin-bottom:14px;background:#fff}
.item{display:flex;gap:12px;align-items:center;background:#fff;border-radius:18px;padding:12px;margin-bottom:12px;
      text-decoration:none;color:inherit;box-shadow:0 1px 3px #0001}
.item:active{transform:scale(.99)}
.item:target,.item.destaque{outline:3px solid #E8590C}
.foto{width:84px;height:84px;border-radius:12px;object-fit:cover;flex-shrink:0;background:#FFF4E8}
.emoji{font-size:40px;width:84px;height:84px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.info{flex:1;min-width:0}
.topo{display:flex;justify-content:space-between;gap:8px;align-items:flex-start}
.nome{font-weight:700}
.desc{font-size:14px;opacity:.72}
.nota{font-size:13px;margin-top:2px}
.preco{font-weight:800;margin-top:4px}
.preco small{font-weight:400;opacity:.65;font-size:12px}
.ver{font-size:13px;font-weight:700;color:#E8590C;margin-top:2px}
.cod{font-size:12px;font-weight:800;color:#fff;background:#E8590C;border-radius:999px;padding:3px 9px;white-space:nowrap}
.chips{display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap}
.chip{border:2px solid #E8590C33;background:#fff;border-radius:999px;padding:7px 14px;font-size:15px;font-weight:600;cursor:pointer;color:inherit}
.chip.on{background:#E8590C;color:#fff;border-color:#E8590C}
.selo-prod{display:inline-block;font-size:11.5px;font-weight:700;background:#FFE3CC;color:#B33F00;border-radius:6px;padding:2px 7px;margin-bottom:3px}
.btn.zap{background:#1FA855}
.vazio{text-align:center;opacity:.7;display:none}
.caixa{background:#fff;border-radius:18px;padding:16px;box-shadow:0 1px 3px #0001}
.caixa p+p{margin-top:8px}
details{background:#fff;border-radius:14px;padding:12px 14px;margin-bottom:8px;box-shadow:0 1px 3px #0001}
summary{font-weight:700;cursor:pointer}
details p{margin-top:8px;font-size:15px}
footer{font-size:13px;opacity:.7;text-align:center;margin-top:28px}
footer p+p{margin-top:6px}
"""

TAGLINE = "Achadinhos pet bem avaliados no Mercado Livre, com preço bom 🐶🐱"
DESCRICAO = ("Achadinhos pet para cães e gatos: produtos bem avaliados no Mercado Livre, "
             "dicas e ofertas. Digite o código do post (ex.: PET05) e vá direto ao produto.")

SOBRE = [
    "O {marca} é um perfil de curadoria: a gente garimpa no Mercado Livre produtos úteis para cães e gatos "
    "e mostra no Instagram com dicas de uso.",
    "Antes de indicar, olhamos a nota e os comentários de quem já comprou, a reputação do vendedor e o preço. "
    "Produto mal avaliado não entra.",
    "A compra, o pagamento, a entrega e a garantia são todos do Mercado Livre. A gente nunca pede seus dados "
    "nem cobra nada por aqui.",
]

FAQ = [
    ("É seguro comprar pelo link?",
     "Sim. O link leva direto para o anúncio oficial no Mercado Livre. Você compra lá, com a sua conta, "
     "o pagamento protegido e a Compra Garantida do Mercado Livre."),
    ("O que é link de afiliado?",
     "Quando você compra pelo nosso link, o Mercado Livre nos paga uma pequena comissão. "
     "O preço para você é o mesmo, sem nenhum custo extra. É isso que mantém o perfil no ar."),
    ("Por que o preço do anúncio é diferente?",
     "Os preços desta página são uma referência do dia em que o produto foi indicado. "
     "Promoções e estoque mudam rápido, então o valor que vale é o que aparece no Mercado Livre."),
    ("O produto chegou com problema. E agora?",
     "Fale com o vendedor pela sua conta do Mercado Livre ou abra uma reclamação lá. "
     "A devolução e o reembolso seguem as regras do Mercado Livre."),
    ("Como falo com vocês?",
     "Manda uma mensagem no Instagram {perfil}. Também aceitamos sugestões de produtos!"),
]


def carregar(nome):
    return json.loads((DADOS / nome).read_text(encoding="utf-8"))


EXT_FOTO = {".jpg", ".jpeg", ".png", ".webp"}


def miniatura(codigo):
    """Gera docs/produtos/<CÓDIGO>.jpg (quadrada, 240px) a partir da 1ª foto do produto. Devolve o caminho relativo."""
    pasta = RAIZ / "assets" / "produtos" / codigo
    fotos = sorted(p for p in pasta.glob("*") if p.suffix.lower() in EXT_FOTO) if pasta.exists() else []
    if not fotos:
        return None
    destino = DOCS / "produtos" / f"{codigo}.jpg"
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image, ImageOps
        with Image.open(fotos[0]) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im = ImageOps.pad(im, (240, 240), color=(255, 255, 255))
            im.save(destino, "JPEG", quality=82, optimize=True)
    except Exception as erro:  # sem Pillow ou foto ruim: usa o emoji
        print(f"miniatura {codigo}: {erro}")
        return None
    return f"produtos/{codigo}.jpg"


def copiar_marca():
    origem = RAIZ / "assets" / "marca" / "foto-perfil.jpg"
    if not origem.exists():
        return None
    try:
        from PIL import Image, ImageOps
        with Image.open(origem) as im:
            im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (400, 400))
            im.save(DOCS / "foto-perfil.jpg", "JPEG", quality=85, optimize=True)
            im.resize((180, 180)).save(DOCS / "apple-touch-icon.png")
            im.resize((48, 48)).save(DOCS / "favicon.png")
    except Exception as erro:
        print(f"foto de perfil: {erro}")
        (DOCS / "foto-perfil.jpg").write_bytes(origem.read_bytes())
    return "foto-perfil.jpg"


def texto_nota(p):
    nota, qtd = p.get("nota"), p.get("avaliacoes")
    if not nota:
        return ""
    extra = f" ({e(str(qtd))} avaliações)" if qtd else ""
    return f'<div class="nota">⭐ {e(str(nota).replace(".", ","))}{extra} no Mercado Livre</div>'


def pagina_bio(cfg, produtos, foto_perfil=None, miniaturas=None):
    miniaturas = miniaturas or {}
    marca, perfil, url = cfg["nome_marca"], cfg["perfil"], cfg["site_url"].rstrip("/") + "/"
    insta = "https://www.instagram.com/" + perfil.lstrip("@") + "/"
    ativos = [p for p in produtos if p.get("link_afiliado")]
    itens = []
    for p in ativos:
        mini = miniaturas.get(p["codigo"])
        visual = (f'<img class="foto" src="{e(mini)}" alt="{e(p["nome"])}" loading="lazy" width="84" height="84">'
                  if mini else f'<div class="emoji" aria-hidden="true">{e(p["emoji"])}</div>')
        preco = (f'<div class="preco">{e(p["preco"])} <small>referência*</small></div>' if p.get("preco") else "")
        para = " ".join(p.get("para", ["cao", "gato"]))
        selo = (f'<div class="selo-prod" data-ate="{e(p.get("selo_ate", ""))}">{e(p["selo"])}</div>'
                if p.get("selo") else "")
        itens.append(
            f'<a class="item" id="{e(p["codigo"])}" data-para="{e(para)}" data-ate="{e(p.get("selo_ate", "") if p.get("selo") else "")}" href="{e(p["link_afiliado"])}" target="_blank" rel="noopener sponsored" '
            f'data-busca="{e((p["codigo"] + " " + p["nome"] + " " + p.get("descricao", "")).lower())}">'
            f'{visual}<div class="info">{selo}<div class="topo"><div class="nome">{e(p["nome"])}</div>'
            f'<div class="cod">{e(p["codigo"])}</div></div><div class="desc">{e(p.get("descricao", ""))}</div>'
            f'{texto_nota(p)}{preco}<div class="ver">Ver no Mercado Livre →</div></div></a>')
    lista = "\n".join(itens) or '<p class="tag">Produtos chegando em breve 🐾</p>'
    sobre = "".join(f"<p>{e(t.format(marca=marca, perfil=perfil))}</p>" for t in SOBRE)
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(r.format(marca=marca, perfil=perfil))}</p></details>"
                  for q, r in FAQ)
    img_og = url + (foto_perfil or "")
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "@id": url + "#marca", "name": marca, "url": url,
             "logo": img_og if foto_perfil else None, "sameAs": [insta]},
            {"@type": "WebSite", "name": marca, "url": url, "inLanguage": "pt-BR", "publisher": {"@id": url + "#marca"}},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q,
                 "acceptedAnswer": {"@type": "Answer", "text": r.format(marca=marca, perfil=perfil)}} for q, r in FAQ]},
            {"@type": "ItemList", "name": f"Achadinhos pet · {marca}", "itemListElement": [
                {"@type": "ListItem", "position": i, "name": f'{p["codigo"]} · {p["nome"]}',
                 "url": f'{url}#{p["codigo"]}'} for i, p in enumerate(ativos, 1)]},
        ],
    }
    if not foto_perfil:
        ld["@graph"][0].pop("logo")
    ld_json = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    avatar = (f'<img class="avatar" src="{e(foto_perfil)}" alt="Logo {e(marca)}" width="96" height="96">'
              if foto_perfil else '<div style="font-size:64px">🐾</div>')
    titulo = f"{marca} · Achadinhos pet do Mercado Livre"
    icones = ('<link rel="icon" type="image/png" href="favicon.png"><link rel="apple-touch-icon" href="apple-touch-icon.png">'
              if foto_perfil else "")
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(DESCRICAO)}">
<link rel="canonical" href="{e(url)}">
<meta name="theme-color" content="#E8590C">{icones}
<meta property="og:type" content="website"><meta property="og:locale" content="pt_BR">
<meta property="og:site_name" content="{e(marca)}"><meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(DESCRICAO)}"><meta property="og:url" content="{e(url)}">
{f'<meta property="og:image" content="{e(img_og)}">' if foto_perfil else ''}
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{ld_json}</script>
<style>{ESTILO}</style></head><body><main>
<header>{avatar}
<h1>{e(marca)}</h1><p class="tag">{e(TAGLINE)}</p>
<div class="botoes"><a class="btn" href="{e(insta)}" target="_blank" rel="noopener">📸 Seguir {e(perfil)}</a>
<a class="btn zap" href="https://wa.me/?text={e(quote("Olha esses achadinhos pet do Mercado Livre 🐾 " + url))}" target="_blank" rel="noopener">Mandar pra um amigo</a>
<a class="btn sec" href="#sobre">Quem somos</a></div></header>
<div class="selos">
<div class="selo"><b>🛒</b>Compra feita no Mercado Livre</div>
<div class="selo"><b>🛡️</b>Compra Garantida do ML</div>
<div class="selo"><b>💸</b>Sem custo extra pra você</div></div>
<p class="aviso-topo">📌 <b>Transparência:</b> os links abaixo são de afiliado. Se você comprar, o Mercado Livre nos paga
uma comissão e o preço continua o mesmo pra você.</p>
<h2>🔎 Achou o código no post?</h2>
<input id="busca" type="search" placeholder="Ex.: PET05, colete, gato…" autocomplete="off" aria-label="Buscar produto por código ou nome">
<div class="chips" role="group" aria-label="Filtrar por pet">
<button class="chip on" data-f="">Todos</button><button class="chip" data-f="cao">🐶 Cães</button><button class="chip" data-f="gato">🐱 Gatos</button></div>
<div id="lista">{lista}</div>
<p class="vazio" id="vazio">Não achamos esse código 🐾 Confira no post ou chama a gente no direct.</p>
<p class="desc" style="margin-top:4px">*Preço de referência do dia da indicação. Promoções mudam rápido: o valor final é o do Mercado Livre.</p>
<h2 id="sobre">🐾 Quem somos</h2>
<div class="caixa">{sobre}</div>
<h2>❓ Perguntas frequentes</h2>
{faq}
<footer><p>{e(marca)} · <a href="{e(insta)}" target="_blank" rel="noopener">{e(perfil)}</a></p>
<p>Participamos do Programa de Afiliados do Mercado Livre. Não somos o vendedor dos produtos:
preços, estoque, entrega e garantia são de responsabilidade do Mercado Livre e de cada vendedor.</p></footer>
</main><script>
const b=document.getElementById('busca'),v=document.getElementById('vazio'),L=document.getElementById('lista');
let pet='';
// selo de temporada: na época, sobe para o topo; depois da data, some o selo e o item vai para o fim
const hoje=new Date().toISOString().slice(0,10),itens=[...document.querySelectorAll('.item')];
const peso=a=>!a.dataset.ate?1:(a.dataset.ate>=hoje?0:2);
itens.forEach(a=>{{if(peso(a)===2){{const s=a.querySelector('.selo-prod');if(s)s.remove();}}}});
itens.map((a,i)=>[peso(a),i,a]).sort((x,y)=>x[0]-y[0]||x[1]-y[1]).forEach(x=>L.appendChild(x[2]));
function filtrar(){{const q=b.value.trim().toLowerCase();let n=0;
itens.forEach(a=>{{const ok=a.dataset.busca.includes(q)&&(!pet||a.dataset.para.includes(pet));a.style.display=ok?'':'none';if(ok)n++;}});
v.style.display=n?'none':'block';}}
b.addEventListener('input',filtrar);
document.querySelectorAll('.chip').forEach(c=>c.addEventListener('click',()=>{{
document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===c));pet=c.dataset.f;filtrar();}}));
const h=decodeURIComponent(location.hash.slice(1)).trim();
if(h&&h!=='sobre'){{b.value=h;filtrar();const a=document.getElementById(h.toUpperCase());if(a)a.classList.add('destaque');}}
</script></body></html>"""


def robots_e_sitemap(cfg):
    url = cfg["site_url"].rstrip("/") + "/"
    (DOCS / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nDisallow: /previa.html\nDisallow: /media/\n\nSitemap: {url}sitemap.xml\n",
        encoding="utf-8")
    (DOCS / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"<url><loc>{e(url)}</loc><changefreq>daily</changefreq></url>\n</urlset>\n",
        encoding="utf-8")


def pagina_previa(cfg, produtos, posts):
    prods = {p["codigo"]: p for p in produtos}
    blocos = []
    for post in sorted(posts, key=lambda p: p["quando"]):
        quando = datetime.fromisoformat(post["quando"]).strftime("%d/%m %H:%M")
        if post.get("formato") == "reels":
            if (DOCS / "media" / post["id"] / "reel.mp4").exists():
                imgs = (f'<video controls preload="none" poster="media/{e(post["id"])}/capa.jpg" '
                        f'src="media/{e(post["id"])}/reel.mp4"></video>')
            else:
                imgs = (f'<p class="alerta">🎬 Reel sem foto/vídeo ainda: coloque arquivos em '
                        f'assets/produtos/{e(post["produtos"][0] if post["produtos"] else "")}/</p>')
        else:
            n = len(post["slides"])
            imgs = "".join(f'<img loading="lazy" src="media/{e(post["id"])}/{i}.jpg">' for i in range(1, n + 1))
        faltando = [c for c in post["produtos"] if not prods.get(c, {}).get("link_afiliado")]
        alerta = (f'<p class="alerta">⚠️ Falta link de afiliado: {", ".join(faltando)} (não será publicado)</p>'
                  if faltando and post["status"] == "agendado" else "")
        legenda = e(post["legenda"] + "\n\n" + " ".join(post["hashtags"]))
        blocos.append(f"""<section><h2>{quando} · {('💡 Reel de dica' if post.get('reel', {}).get('tipo') == 'dica' else '🎬 Reel') if post.get('formato') == 'reels' else '🖼️ Carrossel'} · {e(post['id'])} <span class="st {e(post['status'])}">{e(post['status'])}</span></h2>
{alerta}<div class="imgs">{imgs}</div><pre>{legenda}</pre></section>""")
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Prévia dos posts</title><style>
body{{font-family:system-ui,sans-serif;background:#f6f6f6;margin:0;padding:24px}}
section{{background:#fff;border-radius:16px;padding:16px;margin:0 auto 24px;max-width:1100px}}
h2{{font-size:18px;margin:0 0 10px}} .imgs{{display:flex;gap:8px;overflow-x:auto}}
.imgs img,.imgs video{{height:320px;border-radius:8px}} pre{{white-space:pre-wrap;font-family:inherit;background:#fafafa;padding:12px;border-radius:8px}}
.st{{font-size:12px;padding:3px 8px;border-radius:999px;background:#ddd}} .publicado{{background:#c3f0ca}} .erro{{background:#ffc9c9}}
.alerta{{color:#c92a2a;font-weight:600}}
</style></head><body><h1 style="text-align:center">Prévia da fila · {len(posts)} posts</h1>{''.join(blocos)}</body></html>"""


def main():
    cfg = carregar("config.json")
    produtos = carregar("products.json")
    posts = carregar("posts.json")
    DOCS.mkdir(exist_ok=True)
    foto = copiar_marca()
    minis = {p["codigo"]: miniatura(p["codigo"]) for p in produtos}
    (DOCS / "index.html").write_text(pagina_bio(cfg, produtos, foto, minis), encoding="utf-8")
    robots_e_sitemap(cfg)
    (DOCS / "previa.html").write_text(pagina_previa(cfg, produtos, posts), encoding="utf-8")
    (DOCS / ".nojekyll").write_text("")
    print("site gerado")


if __name__ == "__main__":
    main()
