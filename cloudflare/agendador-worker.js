// Cloudflare Worker que dispara o workflow "Publicar no Instagram" de hora em hora.
// O agendamento do GitHub Actions atrasa ou pula execuções; o Cron do Cloudflare é pontual.
// Configuração no painel do Cloudflare:
//   - Secret GH_TOKEN: token do GitHub (fine-grained) só deste repositório, permissão "Actions: Read and write"
//   - Gatilho Cron: "5 * * * *"  (todo minuto 5 de cada hora)
const REPO = "thiagofukumori/insta-pet-auto";
const WORKFLOW = "publicar.yml";

async function disparar(env) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "achadinhos4patas-agendador",
    },
    body: JSON.stringify({ ref: "main", inputs: { teste: "false" } }),
  });
  return r.status; // 204 = ok
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(disparar(env).then((s) => console.log("dispatch", s)));
  },
  async fetch(request, env) {
    return new Response("agendador ativo", { status: 200 });
  },
};
