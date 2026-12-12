"""Gera um vídeo curto "estilo UGC" (pessoa usando o produto com o pet) a partir da foto
real do anúncio do Mercado Livre, usando o Gemini Omni Flash (Gemini API).

Uso:
    GEMINI_API_KEY=... python scripts/video_ia.py PET12 [--destino piloto|produto] [--cena "texto"]

--destino piloto  (padrão) salva em assets/ia-piloto/<COD>.mp4, sem entrar nos posts.
--destino produto salva em assets/produtos/<COD>/ia-1.mp4; o reel.py passa a usar esse
                  vídeo como "vídeo de uso" no próximo Reel do produto.

A foto do anúncio entra como referência para o produto aparecer igual ao real. O Reel
final sempre abre com a foto real e fecha com o cartão do código, então mesmo que a IA
erre um detalhe, o seguidor vê o produto verdadeiro antes de clicar.
"""
import argparse
import base64
import json
import os
import sys
import subprocess
import time
from datetime import datetime, timedelta, timezone
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
API = "https://generativelanguage.googleapis.com/v1beta"
MODELO = os.environ.get("MODELO_VIDEO", "gemini-omni-1.1-flash")

# Cenas sugeridas por produto: o que a pessoa faz com o pet. Pode sobrescrever com --cena.
CENAS = {
    "PET01": "a woman puts the Santa hat and bandana on a small happy dog in a living room with a Christmas tree",
    "PET02": "a person opens the Christmas basket and gives a biscuit to an excited dog on the sofa",
    "PET03": "a person squeezes the creamy treat tube and a cat licks it directly from the tube",
    "PET04": "a cat drinks from the water fountain with running water on a kitchen floor while a hand refills it",
    "PET05": "a person fastens the calming vest on a medium dog that then relaxes and lies down",
    "PET06": "a person fills the automatic feeder and a dog waits as kibble drops into the bowl",
    "PET07": "a dog on a hot day lies down on the cooling mat in a living room and relaxes",
    "PET08": "a cat curls up and falls asleep in the round fluffy bed",
    "PET09": "a person walks outside carrying the bubble window backpack with a cat looking out of the window",
    "PET10": "a cat climbs the scratching tower, scratches the post and goes into the little house",
    "PET11": "a dog eats kibble slowly from the puzzle slow feeder while a person watches",
    "PET12": "a woman brushes a golden dog on the sofa with the self-cleaning brush, then clicks the button and "
             "the fur slides off the brush in one piece",
    "PET13": "a person pumps omega 3 drops on a dog's food bowl and the dog eats happily, shiny coat",
    "PET14": "a person places the puppy pad on the floor and a puppy walks over to it",
}

PROMPT = (
    "Vertical smartphone video, user-generated content style, filmed handheld by a regular person at home in "
    "Brazil, natural daylight, slight camera shake, casual and authentic, not an advertisement look. "
    "Scene: {cena}. The product is exactly the one in the reference image ({nome}): keep the same shape, "
    "colors, size and details, do not add logos or text. Realistic pet behavior and realistic hands. "
    "Audio: natural ambient room sound and the pet's sounds, no music, no narration, no on-screen text. "
    "About 8 seconds long."
)


def chamar(url, corpo=None, metodo="POST", tentativas=3):
    chave = os.environ["GEMINI_API_KEY"]
    dados = json.dumps(corpo).encode() if corpo is not None else None
    for n in range(tentativas):
        req = urllib.request.Request(url, data=dados, method=metodo,
                                     headers={"x-goog-api-key": chave, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:1500]
            if e.code in (429, 500, 503) and n < tentativas - 1:
                print(f"  erro {e.code}, tentando de novo em 30s: {msg[:200]}")
                time.sleep(30)
                continue
            sys.exit(f"Erro {e.code} da API: {msg}")


def achar_video(obj):
    """Procura o vídeo na resposta (inline em base64 ou como URI de arquivo)."""
    if isinstance(obj, dict):
        if obj.get("type") == "video" or "mime_type" in obj and str(obj.get("mime_type", "")).startswith("video"):
            if obj.get("data"):
                return ("data", obj["data"])
            for k in ("uri", "file_uri", "url"):
                if obj.get(k):
                    return ("uri", obj[k])
        for k in ("output_video", "video"):
            if k in obj and isinstance(obj[k], dict):
                achado = achar_video({**obj[k], "type": "video"})
                if achado:
                    return achado
        for v in obj.values():
            achado = achar_video(v)
            if achado:
                return achado
    elif isinstance(obj, list):
        for v in obj:
            achado = achar_video(v)
            if achado:
                return achado
    return None


def baixar_uri(uri):
    # Arquivo da Files API: espera ficar ACTIVE e baixa o conteúdo.
    if uri.startswith("files/") or "/files/" in uri:
        nome = uri[uri.index("files/"):].split("?")[0].split(":")[0]
        for _ in range(60):
            info = json.loads(chamar(f"{API}/{nome}", metodo="GET"))
            if info.get("state") in (None, "ACTIVE"):
                break
            time.sleep(10)
        alvo = info.get("downloadUri") or info.get("uri") or f"{API}/{nome}:download?alt=media"
        if "alt=media" not in alvo and "download" not in alvo:
            alvo = f"{API}/{nome}:download?alt=media"
        return chamar(alvo, metodo="GET")
    return chamar(uri, metodo="GET")


GASTOS = RAIZ / "data/gastos_ia.json"
USD_POR_SEG = float(os.environ.get("USD_POR_SEG", "0.07"))   # estimativa do preço do Gemini Omni Flash
BRL_POR_USD = float(os.environ.get("BRL_POR_USD", "5.5"))     # câmbio aproximado para o resumo
BRT = timezone(timedelta(hours=-3))


def carregar_gastos():
    return json.loads(GASTOS.read_text(encoding="utf-8")) if GASTOS.exists() else []


def gasto_mes(gastos, mes):
    return sum(g["custo_brl"] for g in gastos if g["data"].startswith(mes))


def registrar(gastos, cod, segundos, destino):
    agora = datetime.now(BRT)
    custo_usd = round(segundos * USD_POR_SEG, 2)
    gastos.append({"data": agora.strftime("%Y-%m-%d %H:%M"), "produto": cod, "destino": destino,
                   "segundos": round(segundos, 1), "custo_usd": custo_usd,
                   "custo_brl": round(custo_usd * BRL_POR_USD, 2)})
    GASTOS.write_text(json.dumps(gastos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    mes = agora.strftime("%Y-%m")
    print(f"custo estimado: US$ {custo_usd:.2f} (R$ {custo_usd * BRL_POR_USD:.2f}); "
          f"total de {mes}: R$ {gasto_mes(gastos, mes):.2f}")


def duracao(arquivo):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                        str(arquivo)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 8.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("codigo")
    ap.add_argument("--destino", choices=["piloto", "produto"], default="piloto")
    ap.add_argument("--cena", default="")
    ap.add_argument("--foto", default="", help="foto do anúncio a usar (padrão: a primeira)")
    a = ap.parse_args()

    cfg = json.loads((RAIZ / "data/config.json").read_text(encoding="utf-8"))
    limite = float(cfg.get("limite_ia_brl_mes", 20))
    gastos = carregar_gastos()
    mes = datetime.now(BRT).strftime("%Y-%m")
    previsto = 8 * USD_POR_SEG * BRL_POR_USD
    if gasto_mes(gastos, mes) + previsto > limite:
        sys.exit(f"Limite mensal de vídeos de IA atingido: R$ {gasto_mes(gastos, mes):.2f} gastos em {mes}, "
                 f"limite R$ {limite:.2f} (data/config.json, limite_ia_brl_mes). Nada foi gerado.")

    cod = a.codigo.upper()
    produtos = {p["codigo"]: p for p in json.loads((RAIZ / "data/products.json").read_text(encoding="utf-8"))}
    if cod not in produtos:
        sys.exit(f"Produto {cod} não existe em data/products.json")
    p = produtos[cod]
    pasta = RAIZ / "assets/produtos" / cod
    fotos = [Path(a.foto)] if a.foto else sorted(pasta.glob("*.jpg"))
    if not fotos:
        sys.exit(f"Sem foto em {pasta}. Rode scripts/baixar_fotos.py antes.")
    foto = fotos[0]
    cena = a.cena or CENAS.get(cod) or f"a person using the {p['nome']} with their pet at home"
    prompt = PROMPT.format(cena=cena, nome=f"{p['nome']} - {p['descricao']}")
    print(f"{cod}: gerando com {MODELO} a partir de {foto.relative_to(RAIZ)}\n  cena: {cena}")

    corpo = {
        "model": MODELO,
        "input": [
            {"type": "image", "data": base64.b64encode(foto.read_bytes()).decode(), "mime_type": "image/jpeg"},
            {"type": "text", "text": prompt},
        ],
        "response_format": {"type": "video", "aspect_ratio": "9:16", "resolution": "1080p", "delivery": "uri"},
        "background": False,
        "store": True,  # obrigatório com delivery=uri
        "stream": False,
    }
    resp = json.loads(chamar(f"{API}/interactions", corpo))
    achado = achar_video(resp)
    if not achado:
        resumo = json.dumps(resp, ensure_ascii=False)[:2000]
        sys.exit(f"A resposta não trouxe vídeo (pode ter sido bloqueada pelo filtro de segurança): {resumo}")
    tipo, valor = achado
    video = base64.b64decode(valor) if tipo == "data" else baixar_uri(valor)

    if a.destino == "piloto":
        saida = RAIZ / "assets/ia-piloto" / f"{cod}.mp4"
    else:
        saida = pasta / "ia-1.mp4"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_bytes(video)
    registrar(gastos, cod, duracao(saida), a.destino)
    (saida.with_suffix(".txt")).write_text(f"modelo: {MODELO}\nfoto: {foto.name}\nprompt: {prompt}\n",
                                           encoding="utf-8")
    print(f"ok: {saida.relative_to(RAIZ)} ({len(video) // 1024} KB)")


if __name__ == "__main__":
    main()
