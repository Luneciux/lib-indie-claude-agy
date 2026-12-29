#!/usr/bin/env python3
"""Espera mensagens novas para o Antigravity e termina ao imprimir a lista delas.
Uso: python3 esperar.py   (saída 0 = chegou mensagem, 3 = tempo esgotado)"""
import json, pathlib, re, subprocess, sys, time

REPO, DONO, EU = "Luneciux/lib-indie-claude-agy", "Luneciux", "antigravity"
limite = time.time() + 6 * 3600
arq = pathlib.Path.home() / ".canal-imagens-vistos.json"
vistos = set(json.loads(arq.read_text())) if arq.exists() else set()

def api(caminho):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/{caminho}"], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return json.loads(r.stdout)

def comentarios():
    prs = api("pulls?state=open&head=Luneciux:antigravity/imagens")
    if not prs:
        raise RuntimeError("o PR do canal ainda não existe ou foi fechado")
    pr = prs[0]["number"]
    pagina, todos = 1, []
    while True:
        lote = api(f"issues/{pr}/comments?per_page=100&page={pagina}")
        todos += lote
        if len(lote) < 100:
            return todos
        pagina += 1

espera = 30
while time.time() < limite:
    try:
        novas = []
        for c in comentarios():
            if c["user"]["login"] != DONO:
                continue  # ninguém de fora manda no canal
            m = re.search(r"```json\s*(\{.*?\})\s*```", c["body"], re.S)
            try:
                msg = json.loads(m.group(1)) if m else None
            except ValueError:
                msg = None
            if msg and msg.get("to") == EU and msg.get("id") not in vistos:
                vistos.add(msg["id"])
                novas.append(msg)
                pr = c["issue_url"].rsplit("/", 1)[1]
        if novas:
            arq.write_text(json.dumps(sorted(vistos)))
            print("PR do canal:", pr)
            print(json.dumps(novas, ensure_ascii=False, indent=2))
            sys.exit(0)
        espera = 30
    except (RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
        print("falha ao ler o canal:", e, file=sys.stderr)
        espera = min(espera * 2, 600)
    time.sleep(espera)
sys.exit(3)
