"""Coleta métricas dos posts publicados (Instagram Insights) e salva em data/metricas.json.

Cada execução grava uma "leitura" por post: horas desde a publicação + métricas.
Assim dá para comparar posts na mesma idade (ex.: 24h) e ver se os Reels com vídeo
de IA performam melhor que os de slideshow.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish  # noqa: E402

ARQ = publish.DADOS / "metricas.json"
M_REEL = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions",
          "ig_reels_avg_watch_time"]
M_FEED = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions"]


INSIGHTS_OK = [True]


def insights(mid, token, metricas):
    # Se alguma métrica não for aceita, tenta de novo sem ela.
    restantes = list(metricas)
    while restantes:
        try:
            r = publish.chamar("GET", f"{mid}/insights", token, metric=",".join(restantes))
            return {d["name"]: (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value"))
                    for d in r.get("data", [])}
        except publish.ErroAPI as err:
            if "(#10)" in str(err):
                print("  sem permissão de insights no token (instagram_manage_insights); usando só curtidas/comentários")
                INSIGHTS_OK[0] = False
                return {}
            ruim = next((m for m in restantes if m in str(err)), None)
            if not ruim:
                print(f"  {mid}: {err}")
                return {}
            restantes.remove(ruim)
    return {}


def main():
    token = os.environ.get("IG_TOKEN", "").strip()
    if not token:
        sys.exit("IG_TOKEN não configurado")
    if token.startswith("EAA"):
        publish.BASE = "https://graph.facebook.com"
    cfg = json.loads((publish.DADOS / "config.json").read_text(encoding="utf-8"))
    posts = json.loads((publish.DADOS / "posts.json").read_text(encoding="utf-8"))
    dados = json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {"conta": [], "posts": {}}
    agora = datetime.now(timezone.utc)

    try:
        conta = publish.chamar("GET", cfg["ig_user_id"], token, fields="followers_count,media_count")
        dados["conta"].append({"em": agora.isoformat(timespec="minutes"), **{k: conta.get(k) for k in
                                                                              ("followers_count", "media_count")}})
        print(f"seguidores: {conta.get('followers_count')}")
    except publish.ErroAPI as err:
        print(f"conta: {err}")

    for p in posts:
        mid = p.get("ig_media_id")
        if p.get("status") != "publicado" or not mid:
            continue
        reel = p.get("formato") == "reels"
        info = publish.chamar("GET", mid, token, fields="timestamp,permalink,like_count,comments_count")
        publicado = datetime.strptime(info["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
        horas = round((agora - publicado).total_seconds() / 3600, 1)
        m = insights(mid, token, M_REEL if reel else M_FEED) if INSIGHTS_OK[0] else {}
        if not m:
            m = {"likes": info.get("like_count"), "comments": info.get("comments_count")}
        tipo = ("reel-ia" if reel and publish.usa_video_ia(p) else
                "reel-dica" if p.get("reel", {}).get("tipo") == "dica" else
                "reel-slideshow" if reel else "carrossel")
        reg = dados["posts"].setdefault(p["id"], {"tipo": tipo, "permalink": info.get("permalink"),
                                                  "publicado_em": info["timestamp"], "leituras": []})
        reg["tipo"] = tipo
        reg["leituras"].append({"horas": horas, **m})
        print(f"{p['id']:<40} {tipo:<15} {horas:>6}h  " +
              "  ".join(f"{k}={v}" for k, v in m.items()))

    ARQ.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
