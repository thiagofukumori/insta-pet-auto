"""Baixa as fotos listadas em "fotos_url" de data/products.json para assets/produtos/<codigo>/ml-<n>.jpg.

Só baixa o que ainda não existe. Fotos que você colocar manualmente na pasta continuam valendo
(a ordem é alfabética: nomeie como 0.jpg para ela vir antes das fotos do anúncio).
"""
import io
import json
import urllib.request
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "assets" / "produtos"
UA = "Mozilla/5.0 (compatible; insta-pet-auto)"


def main():
    produtos = json.loads((RAIZ / "data" / "products.json").read_text(encoding="utf-8"))
    for p in produtos:
        destino = PASTA / p["codigo"]
        destino.mkdir(parents=True, exist_ok=True)
        for n, url in enumerate(p.get("fotos_url", []), start=1):
            arq = destino / f"ml-{n}.jpg"
            if arq.exists():
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as r:
                    img = Image.open(io.BytesIO(r.read())).convert("RGB")
                img.thumbnail((1400, 1400))
                img.save(arq, "JPEG", quality=90)
                print(f"ok {arq.relative_to(RAIZ)}")
            except Exception as err:  # segue com as outras fotos
                print(f"falhou {p['codigo']} foto {n}: {err}")


if __name__ == "__main__":
    main()
