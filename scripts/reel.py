"""Gera os Reels (docs/media/<id>/reel.mp4 + capa.jpg) dos posts com "formato": "reels".

- Se existir vídeo em assets/produtos/<codigo>/ (ex.: uso.mp4): abertura com o gancho
  + o seu vídeo (até 45s, ajustado para 9:16) + cartão final "link na bio".
- Se não existir vídeo: slideshow com as fotos do produto, um ponto por cena.
- Sem foto e sem vídeo, o Reel não é gerado (e não será publicado).

Uso: python scripts/reel.py [post_id ...] [--todos]
Precisa de Google Chrome, ffmpeg e Pillow.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402

W, H = 1080, 1920
FPS = 30
MAX_VIDEO = 45
e = render.e


def css(t):
    return render.css(t).replace(f"width: {render.W}px; height: {render.H}px", f"width: {W}px; height: {H}px") + f"""
body {{ padding: 140px 80px 260px; }}
.foto {{ height: 900px; object-fit: cover; }}
.ponto {{ font-size: 64px; line-height: 1.2; font-weight: 800; }}
.contain {{ object-fit: contain; background: #fff; }}
"""


def frame_html(t, cfg, corpo, tema):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css(t)}</style></head>
<body class="{e(tema)}"><div class="topo"><span>{e(cfg['nome_marca'])}</span><span>{e(cfg['perfil'])}</span></div>
<div class="conteudo">{corpo}</div></body></html>"""


def screenshot(html_txt, destino, tmp, chrome):
    arq = Path(tmp) / (destino.stem + ".html")
    png = Path(tmp) / (destino.stem + ".raw.png")
    arq.write_text(html_txt, encoding="utf-8")
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--allow-file-access-from-files", f"--window-size={W},{H}", "--force-device-scale-factor=1",
                    "--virtual-time-budget=3000", f"--screenshot={png}", arq.as_uri()],
                   check=True, capture_output=True, timeout=120)
    Image.open(png).convert("RGB").crop((0, 0, W, H)).save(destino)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True, timeout=600)


def cena_estatica(png, segundos, saida):
    frames = int(segundos * FPS)
    ffmpeg("-i", str(png), "-f", "lavfi", "-t", str(segundos), "-i", "anullsrc=r=44100:cl=stereo",
           "-vf", f"scale={W*2}:{H*2},zoompan=z='min(zoom+0.0005,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                  f":d={frames}:s={W}x{H}:fps={FPS},format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "128k",
           "-t", str(segundos), "-shortest", str(saida))


def tem_audio(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def cena_video(video, saida):
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,"
          f"fps={FPS},format=yuv420p")
    if tem_audio(video):
        ffmpeg("-i", str(video), "-t", str(MAX_VIDEO), "-vf", vf, "-af", "aresample=44100", "-ac", "2",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "128k", str(saida))
    else:
        ffmpeg("-i", str(video), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(MAX_VIDEO),
               "-vf", vf, "-map", "0:v", "-map", "1:a", "-shortest",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "128k", str(saida))


def juntar(cenas, saida):
    entradas = []
    for c in cenas:
        entradas += ["-i", str(c)]
    filtro = "".join(f"[{i}:v][{i}:a]" for i in range(len(cenas))) + f"concat=n={len(cenas)}:v=1:a=1[v][a]"
    ffmpeg(*entradas, "-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(saida))


def gerar_dica(post, cfg, produtos, chrome):
    """Reel de dica: só texto e emoji; no final, produto relacionado (se houver) ou convite para seguir."""
    t = render.TEMAS.get(post.get("tema"), render.TEMAS["geral"])
    r = post["reel"]
    tema = post.get("tema")
    pasta = render.MIDIA / post["id"]
    pasta.mkdir(parents=True, exist_ok=True)
    codigo = post["produtos"][0] if post["produtos"] else None
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cenas = []
        abertura = tmp / "00.png"
        screenshot(frame_html(t, cfg, f'<div class="emoji" style="font-size:280px">{e(r.get("emoji", "🐾"))}</div>'
                                      f'<div class="barra"></div><h1 style="font-size:104px">{e(r["gancho"])}</h1>',
                              tema), abertura, tmp, chrome)
        cenas.append((abertura, 2.5))
        for i, ponto in enumerate(r["pontos"], start=1):
            png = tmp / f"{i:02d}.png"
            screenshot(frame_html(t, cfg, f'<div class="emoji" style="font-size:220px;opacity:.9">{e(r.get("emoji", "🐾"))}</div>'
                                          f'<div class="codigo" style="font-size:64px;padding:18px 44px">{i}</div>'
                                          f'<div class="ponto" style="font-size:76px">{e(ponto)}</div>', tema),
                       png, tmp, chrome)
            cenas.append((png, 3.5))
        final = tmp / "99.png"
        if codigo:
            p = produtos[codigo]
            fotos = render.fotos_produto(codigo)
            topo = (f'<img class="foto contain" style="height:700px" src="{fotos[0].as_uri()}">' if fotos
                    else f'<div class="emoji">{e(p["emoji"])}</div>')
            corpo = (f'<div class="sub">Um achadinho que ajuda:</div>{topo}<h2>{e(p["nome"])}</h2>'
                     f'<div class="codigo" style="font-size:52px">LINK NA BIO · {e(codigo)}</div>'
                     f'<p style="font-size:34px;opacity:.8">Link de afiliado #publi</p>')
        else:
            corpo = (f'<div class="emoji">🐾</div><h1>Curtiu a dica?</h1>'
                     f'<p>Siga <b>{e(cfg["perfil"])}</b> e mande pra quem tem pet!</p>')
        screenshot(frame_html(t, cfg, corpo, tema), final, tmp, chrome)
        cenas.append((final, 3.5))
        mp4s = []
        for i, (origem, seg) in enumerate(cenas):
            out = tmp / f"cena{i:02d}.mp4"
            cena_estatica(origem, seg, out)
            mp4s.append(out)
        juntar(mp4s, pasta / "reel.mp4")
        Image.open(abertura).convert("RGB").save(pasta / "capa.jpg", "JPEG", quality=90)
    print(f"ok reel de dica {post['id']}")
    return True


def gerar(post, cfg, produtos, chrome):
    if post["reel"].get("tipo") == "dica":
        return gerar_dica(post, cfg, produtos, chrome)
    codigo = post["produtos"][0]
    p = produtos[codigo]
    fotos = render.fotos_produto(codigo)
    videos = render.videos_produto(codigo)
    if not fotos and not videos:
        print(f"pulado {post['id']}: sem foto nem vídeo em assets/produtos/{codigo}/")
        return False
    t = render.TEMAS.get(post.get("tema"), render.TEMAS["geral"])
    r = post["reel"]
    pasta = render.MIDIA / post["id"]
    pasta.mkdir(parents=True, exist_ok=True)

    def img(foto, contain=False):
        return f'<img class="foto{" contain" if contain else ""}" src="{foto.as_uri()}">' if foto else \
               f'<div class="emoji" style="font-size:300px">{e(p["emoji"])}</div>'

    foto0 = fotos[0] if fotos else None
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cenas = []
        abertura = tmp / "00.png"
        screenshot(frame_html(t, cfg, f'<h1>{e(r["gancho"])}</h1>{img(foto0)}', post.get("tema")), abertura, tmp, chrome)
        cenas.append((abertura, 2.5))
        if videos:
            cenas.append((videos[0], None))
        else:
            for i, ponto in enumerate(r["pontos"]):
                f = fotos[(i + 1) % len(fotos)] if len(fotos) > 1 else foto0
                png = tmp / f"{i + 1:02d}.png"
                screenshot(frame_html(t, cfg, f'{img(f, contain=True)}<div class="ponto">{e(ponto)}</div>',
                                      post.get("tema")), png, tmp, chrome)
                cenas.append((png, 3.0))
        final = tmp / "99.png"
        screenshot(frame_html(t, cfg,
                              f'<div class="emoji">🔗</div><h1>Link na bio!</h1><h2>{e(p["nome"])}</h2>'
                              f'<div class="codigo" style="font-size:56px">CÓDIGO {e(codigo)}</div>'
                              f'<p style="font-size:36px;opacity:.8">Link de afiliado #publi</p>',
                              post.get("tema")), final, tmp, chrome)
        cenas.append((final, 3.0))

        mp4s = []
        for i, (origem, seg) in enumerate(cenas):
            out = tmp / f"cena{i:02d}.mp4"
            if seg is None:
                cena_video(origem, out)
            else:
                cena_estatica(origem, seg, out)
            mp4s.append(out)
        juntar(mp4s, pasta / "reel.mp4")
        Image.open(abertura).convert("RGB").save(pasta / "capa.jpg", "JPEG", quality=90)
    print(f"ok reel {post['id']} ({'vídeo de uso' if videos else f'{len(fotos)} foto(s)'})")
    return True


def main():
    cfg = json.loads((render.DADOS / "config.json").read_text(encoding="utf-8"))
    produtos = {p["codigo"]: p for p in json.loads((render.DADOS / "products.json").read_text(encoding="utf-8"))}
    posts = json.loads((render.DADOS / "posts.json").read_text(encoding="utf-8"))
    args = sys.argv[1:]
    chrome = render.chrome_bin()
    for post in posts:
        if post.get("formato") != "reels" or post["status"] == "publicado":
            continue
        if args and "--todos" not in args and post["id"] not in args:
            continue
        codigo = post["produtos"][0] if post["produtos"] else None
        arquivos = (render.fotos_produto(codigo) + render.videos_produto(codigo)) if codigo else []
        assinatura = hashlib.sha256(json.dumps(
            [post["reel"], post.get("tema"), cfg["perfil"], cfg["nome_marca"],
             produtos[codigo]["nome"] if codigo else "",
             render.assinatura_arquivos(arquivos), Path(__file__).read_text(encoding="utf-8")],
            sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        arq_hash = render.MIDIA / post["id"] / ".assinatura"
        if not args and arq_hash.exists() and arq_hash.read_text() == assinatura:
            continue
        if gerar(post, cfg, produtos, chrome):
            arq_hash.write_text(assinatura)


if __name__ == "__main__":
    main()
