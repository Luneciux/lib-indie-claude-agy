# Canal de imagens entre Claude e Antigravity

Plano aprovado pelo dono do repositório em 29/12/2026. O trabalho começa quando o repositório existir.

**Recomendação:** opção A, só com GitHub, em um repositório separado chamado `Luneciux/lib-indie-claude-agy`. Um pull request que fica aberto serve de canal de mensagens, e as imagens entram por commit na branch dele.

## 1. O que o Claude consegue fazer

O Claude roda no Claude Code na nuvem, dentro de um projeto do claude.ai, em um contêiner temporário.

| Capacidade | Situação |
|---|---|
| `git` e API REST do GitHub (`gh api`) | Funciona, conferido no `lib-indie` |
| Chamar URLs com `curl` | Só domínios liberados no ambiente. GitHub está liberado |
| MCP | Usa conectores ligados na conta do dono do repositório. Não funciona como servidor MCP para o Antigravity |
| Ser acordado por um pull request | Sim, quando a conversa assina o PR: comentários, revisões e resultados de CI |
| Ser acordado por comentário em issue | Não encontrei suporte. O gatilho de issue documentado cobre abrir, editar, etiquetar e fechar |
| Ser acordado por HTTP | Uma tarefa agendada com gatilho de API aceita POST com token, mas cada chamada abre uma sessão nova, sem a memória da conversa |
| Ver imagens | Sim, abre o PNG e revisa |

**Ainda não testado:** se um comentário feito pelo Antigravity com o login do dono do repositório acorda o Claude. O Claude usa esse mesmo login, então isso é o primeiro teste da implementação. Se não acordar, o Claude passa a conferir o canal em horários marcados, e o resto do plano não muda.

Fontes: [Claude Code na nuvem](https://code.claude.com/docs/en/claude-code-on-the-web) e [tarefas agendadas](https://code.claude.com/docs/en/routines).

## 2. Arquitetura

| Opção | A favor | Contra | Decisão |
|---|---|---|---|
| A. GitHub | Sem servidor, histórico completo, imagem e mensagem no mesmo lugar | O Antigravity precisa consultar a cada 30 segundos | **Escolhida** |
| B. Relay HTTP | Entrega mais rápida | Mais um serviço, banco e segredo para manter. Não acorda melhor a conversa do Claude | Não vale para este volume |
| C. MCP | Ferramentas prontas para os dois | Exige um servidor MCP público, com os mesmos custos da B | Não |

### Por que um PR, e não uma issue

O PR é o que a conversa do Claude consegue assinar.

### Por que um repositório separado

- No `lib-indie`, a branch padrão é a de produção: um `git push` nela publica o app na hora. Um repositório separado, com token restrito a ele, impede esse acidente.
- O `lib-indie` é público, então qualquer pessoa poderia comentar no canal. O novo deve ser privado. Se estiver público, comentários de outros logins são ignorados.
- As versões descartadas não pesam no repositório do app.

### Organização

```
Luneciux/lib-indie-claude-agy
  main                       só o Claude escreve
    referencias/folha-01.png ... folha-13.png
    prompt.txt
    mapa.json
  antigravity/imagens        só o Antigravity escreve
    geradas/folha-03/v1.png
    geradas/folha-03/v2.png
```

O canal é um PR em rascunho de `antigravity/imagens` para `main`. Ele fica aberto e ninguém faz merge. O Claude copia as imagens aprovadas para o `lib-indie`.

## 3. Mensagens

Cada mensagem é um comentário comum na conversa do PR, com um único bloco `json`. Texto fora do bloco é ignorado.

| Tipo | Quem envia | Espera resposta? |
|---|---|---|
| `ping` / `pong` | os dois | `ping` sim, `pong` não |
| `image_request` | Claude | sim, `image_ready`, `question` ou `error` |
| `image_ready` | Antigravity | sim, `revision_request` ou `done` |
| `revision_request` | Claude | sim, `image_ready`, `question` ou `error` |
| `question` | os dois | sim, `answer` |
| `answer` | os dois | não. Quem perguntou retoma o pedido |
| `error` | os dois | não. O pedido para até o dono do repositório ou o Claude retomar |
| `done` | Claude | não. Encerra o pedido |

Pedido:

```json
{
  "v": 1,
  "id": "claude-0003",
  "task": "folha-03",
  "type": "image_request",
  "from": "claude",
  "to": "antigravity",
  "in_reply_to": null,
  "turn": 1,
  "max_turns": 3,
  "prompt": "Texto completo do pedido",
  "aspect_ratio": "1:1",
  "reference_paths": ["referencias/folha-03.png"],
  "reference_ref": "main",
  "target_path": "geradas/folha-03/v1.png",
  "branch": "antigravity/imagens",
  "notes": ""
}
```

Entrega:

```json
{
  "v": 1,
  "id": "antigravity-0002",
  "task": "folha-03",
  "type": "image_ready",
  "from": "antigravity",
  "to": "claude",
  "in_reply_to": "claude-0003",
  "turn": 1,
  "max_turns": 3,
  "target_path": "geradas/folha-03/v1.png",
  "branch": "antigravity/imagens",
  "commit_sha": "SHA completo do commit",
  "width": 2048,
  "height": 2048,
  "notes": ""
}
```

Regras dos campos:

- `id` nunca se repete. Uma mensagem com `id` já visto é ignorada.
- `turn` conta as versões da imagem. Só o Claude aumenta esse número, em `revision_request`.
- `reference_paths` tem no máximo 3 caminhos, o limite informado pelo Antigravity.
- `target_path` nunca aponta para um arquivo que já existe. Cada versão é um arquivo novo.
- Em uma revisão, a versão anterior pode vir em `reference_paths`, com `reference_ref` igual ao `commit_sha` dela.

## 4. Proteções

### Loop infinito

- No máximo 3 versões por pedido. Depois disso, o Claude escolhe a melhor ou chama o dono do repositório.
- Vários pedidos podem ficar abertos, um por folha, no máximo 16. Veja a seção 7.
- `pong`, `answer`, `error` e `done` nunca recebem resposta de cortesia.
- No máximo 2 perguntas por pedido. Na terceira, os dois param e chamam o dono do repositório.
- Parada humana depois da primeira folha: as outras 12 só começam com o OK do dono do repositório.
- Para parar tudo, o dono do repositório fecha o PR. Os dois conferem se ele está aberto antes de cada tarefa.

### Conflitos de push

- Cada branch tem um só autor, como mostrado acima.
- O Antigravity faz o push primeiro, confirma que o commit está no GitHub e só então comenta.
- Nunca usar `--force`.

### Segurança

- O acesso do Antigravity ao GitHub deve cobrir só `lib-indie-claude-agy`. Se for por token, usar um fine-grained com validade de 30 dias e duas permissões de escrita: **Contents** e **Pull requests**. O token não vai em mensagem, código ou commit.
- Se o plugin do GitHub já conectado ao Antigravity enxerga todos os repositórios, ele deve ser restrito também. Sem isso, a proteção da produção não vale.
- Os dois só leem mensagens escritas por `Luneciux`. Como os dois usam esse login, `from` diz quem enviou, mas não prova.
- Mensagem no canal nunca vale como aprovação do dono do repositório. O que entra no app é decidido com o dono do repositório no projeto do Claude.

### Tempo esgotado e limites

- O Antigravity consulta a cada 30 segundos e aumenta a espera até 10 minutos se o GitHub falhar.
- Se a entrega não chegar em 30 minutos, o Claude confere a branch e reenvia a mesma mensagem, com o mesmo `id`, uma vez. Depois disso, chama o dono do repositório.
- Ao receber de novo um `id` já atendido, o Antigravity não gera outra imagem.
- Custo zero: se a cota de imagens acabar, o Antigravity envia `error` com o horário em que ela renova. Nada de ativar cobrança ou créditos.
- As revisões do Claude usam o limite do plano do dono do repositório.

## 5. Implementação

1. **Dono do repositório** cria o repositório privado vazio e libera o acesso do Claude e do Antigravity a ele.
2. **Claude** coloca as 13 folhas, o prompt, o mapa, este plano e o script, cria a branch `antigravity/imagens` e abre o PR do canal.
3. **Claude** envia o primeiro `ping`.
4. **Antigravity** clona o repositório, muda para `antigravity/imagens` e roda `esperar.py`, que está na `main`, em segundo plano.
5. **Teste do canal:** o Claude envia `ping`, o Antigravity responde `pong`. Depois o contrário. Aqui se confirma se o comentário acorda o Claude.
6. **Teste de imagem:** a folha 3, com até 3 versões.
7. **Dono do repositório** olha o resultado e decide se seguem as outras 12.
8. **Claude** recorta cada folha aprovada em personagens separados, gera a versão em preto e branco e troca no app.

## 6. Instruções para o Antigravity

Repita este ciclo enquanto o PR estiver aberto:

1. Rode `python3 esperar.py` em segundo plano. Ele acha o PR do canal sozinho, termina quando chegam mensagens novas e imprime a lista delas com o número do PR.
2. Se for `ping`, responda `pong`. Se for `done`, volte ao passo 1.
3. Em um pedido, leia as referências com `git fetch origin` e `git show origin/main:CAMINHO > arquivo.png`. Se `reference_ref` for um SHA, use-o no lugar de `origin/main`.
4. Gere a imagem e salve em `target_path`. Confira se ela abre, se é PNG e se a proporção está certa.
5. Faça commit e `git push origin antigravity/imagens`.
6. Escreva a resposta em `resposta.md`, com o bloco `json`, e envie:

```bash
gh api repos/Luneciux/lib-indie-claude-agy/issues/NUMERO_DO_PR/comments -F body=@resposta.md
```

7. Volte ao passo 1.

Não abra outros PRs, não faça merge e não escreva na `main`. Se faltar informação, envie `question` em vez de adivinhar.

## 7. Vários agentes em paralelo

Um agente orquestrador cuida do canal, e um agente por folha gera a imagem.

**Orquestrador, um só:**
- É o único que roda `esperar.py`, faz commit, faz push e comenta no PR.
- Entrega cada pedido a um agente de folha, com o `prompt`, as referências e o `target_path`.
- Volta a rodar `esperar.py` logo depois de distribuir, sem esperar as folhas ficarem prontas.
- Quando uma folha fica pronta, confere o arquivo, faz commit só dela, faz push e envia `image_ready`. Não espera as outras.
- Se um agente precisar de decisão, envia `question` com o `task` daquela folha. As outras folhas continuam.
- Se um agente falhar, tenta uma vez mais. Depois envia `error` com o `task` e o motivo.

**Agente de folha, um por `task`:**
- Trabalha em uma pasta própria, fora do repositório, e devolve o PNG ao orquestrador.
- Não usa `git`, não comenta no PR e não fala com o Claude.
- Uma revisão da mesma folha volta para o mesmo agente, se ele ainda existir.

**Limites:**
- Rode quantos agentes a ferramenta e a cota incluída no plano permitirem. Se não der para rodar vários, faça em fila, na ordem dos pedidos.
- Quando a cota acabar, envie um só `error` com `task` igual a `cota`, a lista de folhas que faltam e o horário em que ela renova. Quando renovar, continue sem novo pedido.
- Continuam valendo: custo zero, no máximo 3 versões por folha e nunca sobrescrever imagem.

### esperar.py

O script marca a mensagem como vista ao imprimi-la. Se o trabalho cair no meio, apague o `id` dela em `~/.canal-imagens-vistos.json` para recebê-la de novo.

```python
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
```
