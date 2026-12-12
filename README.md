# Automação de posts pet no Instagram

Publica carrosséis de produtos pet (afiliado Mercado Livre) no Instagram de forma automática, com GitHub Actions + GitHub Pages. Custo zero.

## Como funciona

| Parte | Onde fica |
|---|---|
| Produtos, códigos (PET01…) e links de afiliado | `data/products.json` |
| Fila de posts: data/hora, slides, legenda, hashtags, status | `data/posts.json` |
| Nome do perfil, nome da marca, endereço do site | `data/config.json` |
| Imagens JPEG 1080x1350 geradas | `docs/media/<id-do-post>/` |
| Página "link na bio" (busca por código) | `docs/index.html` → `site_url` |
| Prévia de todos os posts para revisão | `site_url/previa.html` |

O site (página da bio, prévia e mídias da pasta `docs/`) é publicado pelo Cloudflare Pages em https://achadinhos4patas.pages.dev a cada push (configuração em `wrangler.toml`).

Workflows:

- **Gerar imagens e site**: roda quando `data/` muda. Renderiza os carrosséis, atualiza as páginas e salva no repositório.
- **Publicar no Instagram**: roda de hora em hora. Publica no máximo 1 post vencido por vez. Só publica se todos os produtos do post tiverem `link_afiliado` e as imagens já estiverem no ar. Post com mais de 24h de atraso vira `atrasado` e não sai.
- **Stories**: logo depois de cada post sai um Story. Reel vai como vídeo; carrossel vai com `story.jpg` (capa + código do produto). Desligue com `"stories": false` em `data/config.json`. A API não permite adesivo de link.
- **Renovar token do Instagram**: toda segunda renova o token (que vale 60 dias).

Sem o secret `IG_TOKEN`, nada é publicado (modo seguro).

## Configuração (uma vez)

### 1. Instagram profissional
No app do Instagram: Configurações → Tipo de conta e ferramentas → Mudar para conta profissional (Criador de conteúdo serve). Não precisa de página no Facebook.

### 2. App na Meta e token
1. Em <https://developers.facebook.com/apps> → **Criar app** → caso de uso de **Instagram** ("Gerenciar mensagens e conteúdo no Instagram").
2. No painel do app: **Instagram → Configuração da API com login do Instagram**.
3. Em **Gerar tokens de acesso**, clique em **Adicionar conta**, entre com o seu Instagram e aceite as permissões (`instagram_business_basic` e `instagram_business_content_publish`). Se pedir, aceite o convite de testador no Instagram (Configurações → Apps e sites).
4. Clique em **Gerar token** e copie. Esse é o token de longa duração.

Como o app só publica na sua própria conta, não precisa de revisão da Meta.

### 3. Secrets do repositório
Settings → Secrets and variables → Actions → New repository secret:

- `IG_TOKEN`: o token do passo 2.
- `GH_PAT`: um token do GitHub para o workflow conseguir salvar o token renovado. Crie em <https://github.com/settings/personal-access-tokens/new> (fine-grained), acesso só a este repositório, permissão **Secrets: Read and write**.

### 4. Ajustes
- `data/config.json`: troque `perfil` pelo seu @ e confira `site_url`.
- `data/products.json`: cole o `link_afiliado` de cada produto (gerado em "Gerar link" no painel de afiliados do ML).
- No perfil do Instagram, coloque o `site_url` como link da bio.

### 5. Testar
Actions → **Publicar no Instagram** → Run workflow com "Só testar o token" marcado. O log deve mostrar `conta: @seuperfil`.

## Fotos e vídeos dos produtos

Coloque os arquivos em `assets/produtos/<CÓDIGO>/` (ex.: `assets/produtos/PET05/1.jpg`):

- **Fotos** (`.jpg`, `.png`, `.webp`): a primeira aparece na capa e no slide do produto. Todas entram no Reel.
- **Vídeo de uso** (`.mp4`, `.mov`): se existir, o Reel usa esse vídeo (até 45s, ajustado para 9:16) entre a abertura e o cartão final.
- Sem foto nem vídeo, o Reel daquele produto não é gerado nem publicado. O carrossel sai com o emoji.

Cada produto tem um Reel às 12h no dia do seu carrossel (posts com `"formato": "reels"`).

## Página da bio (confiança e SEO)

`scripts/build_site.py` gera a página com foto de perfil, selos de confiança, aviso de afiliado, busca por código, foto e preço de referência de cada produto, "Quem somos", perguntas frequentes, dados estruturados (schema.org), `robots.txt` e `sitemap.xml`. Os textos ficam no topo do script (`TAGLINE`, `SOBRE`, `FAQ`).

Campos opcionais em `data/products.json` para mostrar a nota real do anúncio (copie do Mercado Livre, nunca invente):

```json
"nota": 4.8,
"avaliacoes": 1234
```

Outros campos opcionais por produto:

- `"para": ["cao", "gato"]`: em quais filtros (Cães, Gatos) o produto aparece. Sem o campo, aparece nos dois.
- `"selo": "Réveillon: fogos"` e `"selo_ate": "2027-01-01"`: etiqueta de temporada. Até essa data o produto sobe para o topo com o selo; depois o selo some e ele vai para o fim da lista, sem precisar republicar o site.

A página também tem um botão "Mandar pra um amigo" (WhatsApp).

Link direto para um produto: `site_url/#PET05` (filtra e destaca o produto).

## Uso no dia a dia

- **Revisar**: abra `site_url/previa.html`.
- **Pausar tudo**: `"publicacao_pausada": true` em `data/config.json`.
- **Pular um post**: mude o `status` dele para `"pausado"`.
- **Reagendar**: mude `quando` e deixe `status` como `"agendado"`.
- **Novo post**: copie um bloco em `data/posts.json` com novo `id`. Tipos de slide: `capa`, `lista`, `texto`, `produto`, `cta`.
- Os horários estão em horário de Brasília (`-03:00`). O agendamento do GitHub pode atrasar alguns minutos.

## Rodar localmente

```bash
pip install pillow
python scripts/render.py      # precisa do Google Chrome
python scripts/build_site.py
```

## Vídeos de IA a partir do anúncio (piloto)

`scripts/video_ia.py` usa a foto real do anúncio como referência e gera um vídeo curto estilo UGC
(pessoa usando o produto com o pet) pelo Gemini Omni Flash. Precisa do segredo `GEMINI_API_KEY`
(chave do Google AI Studio com faturamento ativo). Rode pelo workflow **Vídeo de IA (piloto)**:
com destino `piloto` o vídeo e uma prévia do Reel vão para `assets/ia-piloto/`, sem entrar nos posts;
com destino `produto` o vídeo vai para `assets/produtos/<COD>/ia-1.mp4` e passa a ser usado no Reel.
