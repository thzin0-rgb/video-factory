#!/usr/bin/env python3
"""
Free Video Factory — vídeo vertical (9:16) a custo ZERO:
roteiro (JSON) -> voz (edge-tts) -> imagens/vídeos (Pexels ou sua pasta) -> legenda + montagem (FFmpeg).

Uso:
  python free_video_factory.py exemplo_roteiro.json -o saida.mp4
  python free_video_factory.py roteiro.json --pexels SUA_CHAVE --music musica.mp3
  python free_video_factory.py roteiro.json --assets minhas_midias/      # sem Pexels
  python free_video_factory.py roteiro.json --tts silent --no-network    # teste sem internet
"""
import argparse, asyncio, json, os, random, re, shutil, subprocess, sys
from pathlib import Path

W, H, FPS = 1080, 1920, 30
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
GRADIENTS = [("0x0f2027", "0x2c5364"), ("0x1a1a2e", "0x16213e"), ("0x232526", "0x414345"),
             ("0x42275a", "0x734b6d"), ("0x134e5e", "0x71b280"), ("0x2b1055", "0x7597de")]


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Erro no FFmpeg:\n{' '.join(map(str, cmd))}\n{r.stderr[-1500:]}")
    return r


def duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(r.stdout.strip())


# ───────────────────────── Voz ─────────────────────────
async def _edge(text, voice, rate, out):
    import edge_tts
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:  # versões antigas do edge-tts já emitem WordBoundary por padrão
        comm = edge_tts.Communicate(text, voice, rate=rate)
    audio, words = bytearray(), []
    async for ch in comm.stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            words.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
    if not audio:
        raise RuntimeError("edge-tts não devolveu áudio (sem internet ou serviço indisponível).")
    Path(out).write_bytes(bytes(audio))
    return words


def synth(text, engine, voice, rate, out):
    """Retorna lista de (início, fim, palavra) quando disponível."""
    if engine == "edge":
        return asyncio.run(_edge(text, voice, rate, out))
    # 'silent': só para testar a montagem sem rede
    secs = max(2.0, len(text.split()) * 0.38)
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{secs:.2f}",
         "-c:a", "libmp3lame", str(out)])
    return []


# ───────────────────────── Legenda (ASS) ─────────────────────────
def ts(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build_ass(text, words, dur, font, path, per_chunk=3, upper=True):
    chunks = []
    if words:
        for i in range(0, len(words), per_chunk):
            g = words[i:i + per_chunk]
            chunks.append((g[0][0], g[-1][1], " ".join(w[2] for w in g)))
        # sem "buracos": cada trecho fica até o próximo começar
        chunks = [(a, (chunks[i + 1][0] if i + 1 < len(chunks) else max(b, dur)), t)
                  for i, (a, b, t) in enumerate(chunks)]
    else:  # sem tempos por palavra: distribui proporcionalmente aos caracteres
        ws = text.split()
        groups = [" ".join(ws[i:i + per_chunk]) for i in range(0, len(ws), per_chunk)]
        total, t0 = sum(len(g) for g in groups) or 1, 0.0
        for g in groups:
            d = dur * len(g) / total
            chunks.append((t0, t0 + d, g))
            t0 += d
    lines = []
    for a, b, t in chunks:
        t = t.upper() if upper else t
        t = re.sub(r"[{}\\]", "", t)
        lines.append(f"Dialogue: 0,{ts(a)},{ts(b)},Main,,0,0,0,,{t}")
    Path(path).write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,"
        "MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Main,{font},78,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,70,70,430,1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,Text,Effect\n".replace(",Name,Text,Effect", ",Name,MarginL,MarginR,MarginV,Effect,Text")
        + "\n".join(lines) + "\n", encoding="utf-8")


# ───────────────────────── Imagens/vídeos ─────────────────────────
def pexels_video(keyword, key, cache):
    import requests
    cache.mkdir(parents=True, exist_ok=True)
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                     params={"query": keyword, "orientation": "portrait", "per_page": 15}, timeout=30)
    r.raise_for_status()
    vids = r.json().get("videos", [])
    random.shuffle(vids)
    for v in vids:
        files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 1280]
        if not files:
            continue
        f = min(files, key=lambda x: x["height"])  # menor que já atende => download leve
        dest = cache / f"pexels_{v['id']}.mp4"
        if not dest.exists():
            with requests.get(f["link"], stream=True, timeout=60) as d:
                d.raise_for_status()
                with open(dest, "wb") as fh:
                    shutil.copyfileobj(d.raw, fh)
        return dest
    return None


def pick_local(folder, idx):
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in VIDEO_EXT | IMAGE_EXT)
    return files[idx % len(files)] if files else None


# ───────────────────────── Cena ─────────────────────────
def render_scene(i, bg, audio, ass_name, dur, work, font_dir):
    out = work / f"scene_{i:02d}.mp4"
    sub = f"subtitles={ass_name}" + (f":fontsdir={font_dir}" if font_dir else "")
    fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    frames = int((dur + 0.4) * FPS)
    if bg is None:  # degradê
        c0, c1 = random.choice(GRADIENTS)
        inp = ["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={c0}:c1={c1}:speed=0.02:rate={FPS}:duration={dur + 0.4:.2f}"]
        vf = f"setsar=1,{sub}"
    elif bg.suffix.lower() in IMAGE_EXT:  # foto com zoom lento (Ken Burns)
        inp = ["-loop", "1", "-i", str(bg.resolve())]
        vf = (f"scale={int(W * 1.3)}:{int(H * 1.3)}:force_original_aspect_ratio=increase,crop={int(W * 1.3)}:{int(H * 1.3)},"
              f"zoompan=z='min(zoom+0.0007,1.25)':d={frames}:s={W}x{H}:fps={FPS},setsar=1,{sub}")
    else:  # vídeo em loop
        inp = ["-stream_loop", "-1", "-i", str(bg.resolve())]
        vf = f"{fit},fps={FPS},{sub}"
    run(["ffmpeg", "-y", *inp, "-i", audio.name, "-vf", vf, "-t", f"{dur + 0.3:.2f}",
         "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
         str(out.name)], cwd=work)
    return out


def main():
    ap = argparse.ArgumentParser(description="Gera vídeo vertical gratuito a partir de um roteiro JSON.")
    ap.add_argument("roteiro")
    ap.add_argument("-o", "--output", default="saida.mp4")
    ap.add_argument("--tts", choices=["edge", "silent"], default="edge")
    ap.add_argument("--voice", help="voz do edge-tts (padrão: a do roteiro ou pt-BR-AntonioNeural)")
    ap.add_argument("--rate", default="+0%", help="velocidade da voz, ex: +10%%")
    ap.add_argument("--pexels", default=os.getenv("PEXELS_API_KEY"), help="chave grátis de pexels.com/api")
    ap.add_argument("--assets", help="pasta com suas imagens/vídeos (usada se não houver Pexels)")
    ap.add_argument("--music", help="trilha de fundo (mp3/wav), volume baixo")
    ap.add_argument("--font", default="Arial", help="fonte da legenda (Arial no Windows/Mac; 'DejaVu Sans' no Linux)")
    ap.add_argument("--fontsdir", help="pasta de fontes (opcional)")
    ap.add_argument("--no-network", action="store_true", help="não chama Pexels (usa só --assets/degradê)")
    ap.add_argument("--keep", action="store_true", help="mantém a pasta de trabalho")
    a = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} não encontrado. Instale o FFmpeg (ffmpeg.org) e tente de novo.")

    spec = json.loads(Path(a.roteiro).read_text(encoding="utf-8"))
    scenes = spec["scenes"]
    voice = a.voice or spec.get("voice", "pt-BR-AntonioNeural")
    work = Path(a.output).resolve().parent / (Path(a.output).stem + "_work")
    work.mkdir(parents=True, exist_ok=True)
    cache = Path(".cache_pexels")

    parts = []
    for i, sc in enumerate(scenes, 1):
        text = sc["text"].strip()
        audio = work / f"voice_{i:02d}.mp3"
        words = synth(text, a.tts, voice, a.rate, audio)
        dur = duration(audio)

        bg = None
        if sc.get("media"):
            bg = Path(sc["media"])
        elif a.pexels and not a.no_network and sc.get("keyword"):
            try:
                bg = pexels_video(sc["keyword"], a.pexels, cache)
            except Exception as e:  # rede/limite: cai para pasta local ou degradê
                print(f"  ! Pexels falhou na cena {i} ({e}); usando alternativa.")
        if bg is None and a.assets:
            bg = pick_local(a.assets, i - 1)

        ass = work / f"scene_{i:02d}.ass"
        build_ass(text, words, dur, a.font, ass)
        print(f"[{i}/{len(scenes)}] {dur:4.1f}s  fundo={'degradê' if bg is None else bg.name}  \"{text[:50]}\"")
        parts.append(render_scene(i, bg, audio, ass.name, dur, work, a.fontsdir))

    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    joined = work / "joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", joined.name], cwd=work)

    out = Path(a.output).resolve()
    if a.music:
        run(["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", str(Path(a.music).resolve()),
             "-filter_complex", "[1:a]volume=0.07[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", str(out)])
    else:
        shutil.copy(joined, out)
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\nPronto: {out}  ({duration(out):.1f}s)")


if __name__ == "__main__":
    main()
