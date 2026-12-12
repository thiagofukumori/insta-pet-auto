"""Publica no Instagram os posts da fila (data/posts.json) cujo horário já chegou.

Usa a API do Instagram com login do Instagram (graph.instagram.com).
Variáveis de ambiente:
  IG_TOKEN         token de acesso de longa duração (obrigatório para publicar)
  IG_API_VERSION   opcional, padrão v24.0
Uso:
  python scripts/publish.py          -> publica o que estiver vencido (no máximo 1 por execução)
  python scripts/publish.py --teste  -> só confere o token e mostra a conta, sem publicar
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"
VERSAO = os.environ.get("IG_API_VERSION", "v24.0")
BASE = f"https://graph.instagram.com/{VERSAO}"  # trocado para graph.facebook.com se o token for do login do Facebook
JANELA_ATRASO = timedelta(hours=24)
MAX_HASHTAGS = 5  # limite do Instagram desde dez/2025


class ErroAPI(Exception):
    pass


def chamar(metodo, caminho, token, **params):
    params["access_token"] = token
    dados = urllib.parse.urlencode(params).encode()
    url = f"{BASE}/{caminho}"
    if metodo == "GET":
        req = urllib.request.Request(f"{url}?{dados.decode()}")
    else:
        req = urllib.request.Request(url, data=dados, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as err:
        corpo = err.read().decode(errors="replace")
        raise ErroAPI(f"{metodo} {caminho} -> HTTP {err.code}: {corpo}") from None


def url_ok(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (insta-pet-auto)", "Range": "bytes=0-0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status in (200, 206)
    except urllib.error.HTTPError as err:
        print(f"verificação {url}: HTTP {err.code}")
    except Exception as err:
        print(f"verificação {url}: {err}")
    return False


def esperar_container(cid, token, limite=300):
    inicio = time.time()
    while time.time() - inicio < limite:
        st = chamar("GET", cid, token, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise ErroAPI(f"container {cid} terminou com status {st}")
        time.sleep(5)
    raise ErroAPI(f"container {cid} não ficou pronto em {limite}s")


def usa_video_ia(post):
    """Reel de produto cujo vídeo de uso foi gerado por IA (assets/produtos/<COD>/ia-*.mp4)."""
    if post.get("reel", {}).get("tipo") == "dica" or not post.get("produtos"):
        return False
    return any((RAIZ / "assets/produtos" / post["produtos"][0]).glob("ia-*.mp4"))


def publicar_reel(post, cfg, token, ig_id):
    base = cfg["site_url"].rstrip("/") + f"/media/{post['id']}"
    video, capa = f"{base}/reel.mp4", f"{base}/capa.jpg"
    if not (url_ok(video) and url_ok(capa)):
        print(f"vídeo do Reel ainda não está no ar ({video}); tento de novo na próxima execução")
        return None
    legenda = post["legenda"] + "\n\n" + " ".join(post["hashtags"][:MAX_HASHTAGS])
    if usa_video_ia(post):
        legenda = "🤖 Vídeo criado com IA a partir das fotos reais do produto.\n\n" + legenda
    cid = chamar("POST", f"{ig_id}/media", token, media_type="REELS", video_url=video,
                 cover_url=capa, caption=legenda, share_to_feed="true")["id"]
    esperar_container(cid, token, limite=900)
    return chamar("POST", f"{ig_id}/media_publish", token, creation_id=cid)["id"]


def publicar_story(post, cfg, token, ig_id):
    """Story logo após o post: Reel vai como vídeo; carrossel vai com a imagem story.jpg."""
    base = cfg["site_url"].rstrip("/") + f"/media/{post['id']}"
    if post.get("formato") == "reels":
        params = {"video_url": f"{base}/reel.mp4"}
    else:
        params = {"image_url": f"{base}/story.jpg"}
    if not url_ok(next(iter(params.values()))):
        raise ErroAPI("mídia do story não está no ar")
    cid = chamar("POST", f"{ig_id}/media", token, media_type="STORIES", **params)["id"]
    esperar_container(cid, token, limite=600)
    return chamar("POST", f"{ig_id}/media_publish", token, creation_id=cid)["id"]


def publicar(post, cfg, token, ig_id):
    if post.get("formato") == "reels":
        return publicar_reel(post, cfg, token, ig_id)
    base_img = cfg["site_url"].rstrip("/") + f"/media/{post['id']}"
    urls = [f"{base_img}/{i}.jpg" for i in range(1, len(post["slides"]) + 1)]
    faltando = [u for u in urls if not url_ok(u)]
    if faltando:
        print(f"imagens ainda não estão no ar ({faltando[0]}); tento de novo na próxima execução")
        return None
    legenda = post["legenda"] + "\n\n" + " ".join(post["hashtags"][:MAX_HASHTAGS])
    if len(urls) == 1:
        cid = chamar("POST", f"{ig_id}/media", token, image_url=urls[0], caption=legenda)["id"]
    else:
        filhos = []
        for u in urls:
            filhos.append(chamar("POST", f"{ig_id}/media", token, image_url=u, is_carousel_item="true")["id"])
        for f in filhos:
            esperar_container(f, token)
        cid = chamar("POST", f"{ig_id}/media", token, media_type="CAROUSEL",
                     children=",".join(filhos), caption=legenda)["id"]
    esperar_container(cid, token)
    return chamar("POST", f"{ig_id}/media_publish", token, creation_id=cid)["id"]


def main():
    cfg = json.loads((DADOS / "config.json").read_text(encoding="utf-8"))
    produtos = {p["codigo"]: p for p in json.loads((DADOS / "products.json").read_text(encoding="utf-8"))}
    arq_posts = DADOS / "posts.json"
    posts = json.loads(arq_posts.read_text(encoding="utf-8"))
    token = os.environ.get("IG_TOKEN", "").strip()

    if not token:
        print("IG_TOKEN não configurado: nada será publicado (modo seguro).")
        return 0

    global BASE
    if token.startswith("EAA"):
        # Token do login unificado / Facebook: usa graph.facebook.com (versão padrão do app)
        BASE = "https://graph.facebook.com"
        ig_id, nome = None, None
        tentativas = []
        try:
            contas = chamar("GET", "me/assigned_instagram_accounts", token, fields="id,username").get("data", [])
            if contas:
                ig_id, nome = contas[0]["id"], contas[0].get("username")
        except ErroAPI as err:
            tentativas.append(f"assigned_instagram_accounts: {err}")
        if not ig_id:
            try:
                paginas = chamar("GET", "me/accounts", token,
                                 fields="name,instagram_business_account{id,username}").get("data", [])
                contas = [p["instagram_business_account"] for p in paginas if p.get("instagram_business_account")]
                if contas:
                    ig_id, nome = contas[0]["id"], contas[0].get("username")
            except ErroAPI as err:
                tentativas.append(f"accounts: {err}")
        if not ig_id and cfg.get("ig_user_id"):
            ig_id = cfg["ig_user_id"]
            try:
                nome = chamar("GET", ig_id, token, fields="username").get("username")
            except ErroAPI as err:
                tentativas.append(f"{ig_id}: {err}")
                ig_id = None
        if not ig_id:
            raise SystemExit("Não achei a conta do Instagram com este token.\n" + "\n".join(tentativas))
        print(f"conta: @{nome} ({ig_id}, login unificado)")
    else:
        conta = chamar("GET", "me", token, fields="user_id,username")
        ig_id = conta["user_id"]
        print(f"conta: @{conta['username']} (login do Instagram)")

    if "--teste" in sys.argv:
        lim = chamar("GET", f"{ig_id}/content_publishing_limit", token, fields="quota_usage,config")
        print("limite de publicação:", json.dumps(lim))
        return 0

    if cfg.get("publicacao_pausada"):
        print("publicação pausada em data/config.json")
        return 0

    agora = datetime.now(timezone.utc)
    mudou = False
    codigo_saida = 0
    for post in sorted(posts, key=lambda p: p["quando"]):
        if post["status"] != "agendado":
            continue
        quando = datetime.fromisoformat(post["quando"])
        if quando > agora:
            continue
        if agora - quando > JANELA_ATRASO:
            post["status"] = "atrasado"
            post["erro"] = "passou mais de 24h do horário sem publicar; reagende mudando 'quando' e o status"
            mudou = True
            print(f"{post['id']}: marcado como atrasado")
            continue
        sem_link = [c for c in post["produtos"] if not produtos.get(c, {}).get("link_afiliado")]
        if sem_link:
            print(f"{post['id']}: falta link de afiliado em {sem_link}; pulando")
            continue
        try:
            media_id = publicar(post, cfg, token, ig_id)
        except ErroAPI as err:
            post["status"] = "erro"
            post["erro"] = str(err)[:500]
            mudou = True
            codigo_saida = 1
            print(f"{post['id']}: ERRO {err}")
            break
        if media_id:
            post["status"] = "publicado"
            post["ig_media_id"] = media_id
            post["publicado_em"] = agora.isoformat(timespec="seconds")
            post.pop("erro", None)
            mudou = True
            print(f"{post['id']}: publicado ({media_id})")
            if cfg.get("stories", True):
                try:
                    post["story_id"] = publicar_story(post, cfg, token, ig_id)
                    print(f"{post['id']}: story publicado ({post['story_id']})")
                except ErroAPI as err:  # o post já saiu; o story é bônus
                    post["story_erro"] = str(err)[:300]
                    print(f"{post['id']}: story falhou: {err}")
        break  # no máximo 1 post por execução

    if mudou:
        arq_posts.write_text(json.dumps(posts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return codigo_saida


if __name__ == "__main__":
    sys.exit(main())
