#!/usr/bin/env python3
"""Escolhe o próximo roteiro ainda não usado em roteiros/ e gera o vídeo.
Sobras são repassadas ao free_video_factory.py (ex.: --pexels, --music, --tts silent)."""
import json, subprocess, sys
from pathlib import Path

base = Path(__file__).parent
usados_f = base / "usados.json"
usados = json.loads(usados_f.read_text()) if usados_f.exists() else []
pend = [p for p in sorted((base / "roteiros").glob("*.json")) if p.name not in usados]
if not pend:
    print("Sem roteiros novos: adicione arquivos em roteiros/. Nada a gerar.")
    sys.exit(0)

alvo = pend[0]
saida = base / "saida" / (alvo.stem + ".mp4")
saida.parent.mkdir(exist_ok=True)
subprocess.run([sys.executable, str(base / "free_video_factory.py"), str(alvo), "-o", str(saida), *sys.argv[1:]], check=True)
usados.append(alvo.name)
usados_f.write_text(json.dumps(usados, indent=2, ensure_ascii=False))
print(f"OK: {saida.name} | restam {len(pend) - 1} roteiro(s)")
