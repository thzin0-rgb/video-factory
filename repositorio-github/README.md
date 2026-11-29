# Free Video Factory — vídeo vertical 100% grátis

Roteiro → voz → imagens/vídeos → legenda → MP4 1080x1920 (Reels/TikTok/Shorts).

## Instalar (uma vez)
1. Python 3.10+ e FFmpeg (ffmpeg.org; no Windows: `winget install ffmpeg`)
2. `pip install -r requirements.txt`
3. Chave grátis do Pexels: pexels.com/api (opcional, dá vídeos de fundo)

## Usar
```
python free_video_factory.py exemplo_roteiro.json -o video.mp4 --pexels SUA_CHAVE
python free_video_factory.py roteiro.json --assets minhas_midias/        # sem Pexels
python free_video_factory.py roteiro.json --pexels CHAVE --music trilha.mp3 --rate +8%
```
Sem nenhuma mídia, usa fundo em degradê (ainda funciona).
Roteiro: veja `exemplo_roteiro.json` (campos `text` e `keyword` por cena; `media` opcional).
Peça ao Claude no chat: "escreva um roteiro neste formato sobre [tema]" — sai de graça.

## Limites (leia)
- Não gera vídeo por IA: usa vídeos/fotos de banco (Pexels) e narração. Para educação financeira, receitas e dicas funciona bem; para cenas "inventadas" não.
- edge-tts usa a voz de leitura do Edge: sem custo e sem chave, mas não é API oficial e pode mudar/quebrar.
- Mídia do Pexels: confira a licença de cada uso. Música: use só trilhas livres.
- Plataformas (YouTube etc.) podem limitar monetização de conteúdo em massa/repetitivo. Varie roteiros e formato.
- Testado aqui: montagem, legenda, foto com zoom e vídeo em loop (com voz "silent"). edge-tts e Pexels precisam de internet e não puderam ser testados no meu ambiente.

## Rodar sozinho todo dia (GitHub Actions, grátis)
1. Crie um repositório no GitHub e envie esta pasta (inclusive `.github/`).
2. Settings > Secrets and variables > Actions > New secret: `PEXELS_API_KEY`.
3. Os roteiros ficam em `roteiros/` (33 prontos: 001 a 033, um por dia = mais de 1 mês). Para mais, adicione .json na mesma pasta; a ordem é pelo nome.
4. O fluxo roda todo dia às 12h (Brasília) e também ao clicar em Actions > "Gerar vídeo" > Run workflow.
5. Baixe o vídeo em Actions > execução > Artifacts (fica 14 dias). O roteiro usado é anotado em `usados.json`.
- Mudar horário: edite o `cron` (em UTC; Brasília = UTC-3).
- Acabaram os roteiros? O fluxo só avisa e não gera nada. Peça mais ao Claude.
- Minutos grátis: repositório público costuma ser ilimitado; privado tem cota mensal. Confira em github.com/pricing.
- Não posta sozinho: baixe e publique (postar via API exige login OAuth por plataforma).

## Enviar para o GitHub pelo navegador (sem instalar git)
1. github.com > New repository > nome `video-factory` > Public > Create.
2. "uploading an existing file": arraste o CONTEÚDO desta pasta (roteiros, free_video_factory.py, proximo.py, requirements.txt, README.md). Commit changes.
3. A pasta `.github` costuma ser ignorada no arrastar. Crie o arquivo à mão: Add file > Create new file > nome `.github/workflows/gerar-video.yml` (digitando as barras ele cria as pastas) > cole o conteúdo do arquivo `gerar-video.yml` > Commit.
4. Settings > Secrets and variables > Actions > New repository secret: `PEXELS_API_KEY`.
5. Aba Actions > "Gerar vídeo (grátis)" > Run workflow.
