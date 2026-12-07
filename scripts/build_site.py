"""Gera as páginas do GitHub Pages:
- docs/index.html   -> página "link na bio" com os produtos e links de afiliado
- docs/previa.html  -> prévia da fila de posts (imagens + legenda) para revisão
"""
import html
import json
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"
DOCS = RAIZ / "docs"
e = html.escape

ESTILO = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;background:#FFF4E8;color:#2B1D14;line-height:1.4}
main{max-width:560px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:26px;text-align:center}
.sub{text-align:center;opacity:.75;margin:6px 0 20px}
input{width:100%;padding:14px 16px;border-radius:14px;border:2px solid #E8590C33;font-size:17px;margin-bottom:18px}
.item{display:flex;gap:14px;align-items:center;background:#fff;border-radius:18px;padding:14px 16px;margin-bottom:12px;
      text-decoration:none;color:inherit;box-shadow:0 1px 3px #0001}
.item:active{transform:scale(.99)}
.emoji{font-size:34px;width:44px;text-align:center}
.info{flex:1}
.nome{font-weight:700}
.desc{font-size:14px;opacity:.7}
.cod{font-size:13px;font-weight:800;color:#fff;background:#E8590C;border-radius:999px;padding:4px 10px;white-space:nowrap}
.aviso{font-size:13px;opacity:.65;text-align:center;margin-top:24px}
"""


def carregar(nome):
    return json.loads((DADOS / nome).read_text(encoding="utf-8"))


def pagina_bio(cfg, produtos):
    itens = []
    for p in produtos:
        if not p.get("link_afiliado"):
            continue
        itens.append(
            f'<a class="item" href="{e(p["link_afiliado"])}" target="_blank" rel="noopener sponsored" '
            f'data-busca="{e((p["codigo"] + " " + p["nome"]).lower())}">'
            f'<div class="emoji">{e(p["emoji"])}</div><div class="info"><div class="nome">{e(p["nome"])}</div>'
            f'<div class="desc">{e(p["descricao"])}</div></div><div class="cod">{e(p["codigo"])}</div></a>')
    lista = "\n".join(itens) or '<p class="sub">Produtos chegando em breve 🐾</p>'
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(cfg['nome_marca'])}</title>
<style>{ESTILO}</style></head><body><main>
<h1>{e(cfg['nome_marca'])} 🐶🐱</h1><p class="sub">Digite o código que apareceu no post</p>
<input id="busca" placeholder="Ex.: PET05 ou colete" autocomplete="off">
<div id="lista">{lista}</div>
<p class="aviso">Links de afiliado do Mercado Livre: posso ganhar uma comissão, sem custo extra pra você.
Preços e disponibilidade são do anúncio no Mercado Livre.</p>
</main><script>
const b=document.getElementById('busca');
b.addEventListener('input',()=>{{const q=b.value.trim().toLowerCase();
document.querySelectorAll('.item').forEach(a=>a.style.display=a.dataset.busca.includes(q)?'':'none');}});
const h=decodeURIComponent(location.hash.slice(1));if(h){{b.value=h;b.dispatchEvent(new Event('input'));}}
</script></body></html>"""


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
    (DOCS / "index.html").write_text(pagina_bio(cfg, produtos), encoding="utf-8")
    (DOCS / "previa.html").write_text(pagina_previa(cfg, produtos, posts), encoding="utf-8")
    (DOCS / ".nojekyll").write_text("")
    print("site gerado")


if __name__ == "__main__":
    main()
