# Professor de Inglês 🎧

Sua professora particular de inglês por voz, rodando no seu PC.
**Cérebro:** Claude (sua assinatura Pro) · **Ouvido:** Whisper (local) · **Voz:** Kokoro (local) · **Memória:** SQLite.

## Instalar (uma vez, no WSL)

```bash
cd professor-ingles
bash setup.sh
npx @anthropic-ai/claude-code     # dentro dele: /login  → entre com a conta PRO pessoal → /exit
```

## Usar (todo dia)

```bash
bash start.sh
```
Abra **http://localhost:8765** no Chrome do Windows e libere o microfone. Use fone de ouvido.

## Como é a missão (15 min, 2x por dia = 30 min)

| Bloco | Tempo | O que acontece |
|---|---|---|
| 🔁 Aquecimento | 2 min | Ela fala em português, você responde em inglês (revisão do que está "vencendo") |
| 🆕 Frases novas | 4 min | Ouve e repete. Cada palavra fica verde/amarela/vermelha |
| 💬 Conversa | 5 min | Role-play por voz com as frases da unidade. Pode falar português quando travar |
| ⚡ Desafio | 2 min | Rápido, 8 segundos por frase |

**Espaço** = microfone. **Pular bloco** sempre disponível — se cansou, pula, sem culpa.

## Por que assim (o método)
- **Blocos curtos que se alternam**: a atenção reseta a cada 2–5 min.
- **Frases prontas ("chunks")** em vez de regras: você aprende o que vai falar de verdade.
- **Shadowing** (repetir junto com o áudio): a técnica com melhor evidência para pronúncia e fluência.
- **Revisão espaçada automática**: errou → volta amanhã; acertou → volta em 2, 5, 12 dias…
- **Memória da professora**: ao fim de cada missão o Claude atualiza anotações sobre você (veja na tela inicial).

## Sobre a nota de pronúncia (honestamente)
O Whisper transcreve sua fala **sem saber** a frase certa; o app compara palavra por palavra.
A nota mede se **um ouvinte entenderia você** — ótimo para conversação, mas não é análise de fonema de laboratório.

## Ajustes
Copie `.env.example` para `.env`. Os mais úteis:
- `CLAUDE_MODEL=haiku` se a professora estiver demorando para responder.
- `WHISPER_MODEL=base` se o PC ficar lento; `medium` se a GPU estiver funcionando e quiser mais precisão.
- O currículo fica em `app/curriculum.json` (14 unidades, A0 → A2). Dá pra editar/adicionar.

## Problemas comuns
- **"Não consegui falar com o Claude"** → refaça o `/login` no Claude Code.
- **Microfone não funciona** → abra por `localhost` (não pelo IP); só assim o navegador libera o mic.
- **GPU não pega** → tudo bem, roda na CPU (o log mostra `Whisper ... carregado em cpu`).

Testes: `source .venv/bin/activate && pip install pytest httpx && python -m pytest -q`

## Releases
Não há executável: o app é um serviço local que depende de modelos grandes (~800 MB, baixados pelo `setup.sh`) e do login na sua conta Claude. Use o código-fonte.

## Licença
MIT
