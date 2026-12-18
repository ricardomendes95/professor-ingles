# Contexto de origem do projeto `professor-ingles`

Fonte: conversa compartilhada no claude.ai — https://claude.ai/share/ab3bc99d-5dbf-4e02-98b2-2f946cbc7cbc (26/10/2026).
Este documento consolida tudo o que foi pedido, decidido e entregue nessa conversa.

---

## 1. O problema / objetivo

- Ricardo gosta de conversar com o Claude por áudio e de praticar inglês com ele, mas o chat não permite progresso:
  - o contexto do chat é pequeno e "zera";
  - não há uma rotina planejada que leve do zero à fluência em conversação.
- Objetivo: uma aplicação em que o Claude seja um **professor particular de inglês**, que fala e ouve com a mesma fluidez do modo de voz do chat, tem material didático e acompanha o aluno todos os dias.

## 2. Esclarecimentos técnicos importantes

- **O modo de voz do chat não ouve a pronúncia de verdade.** A voz é transcrita para texto, o Claude responde em texto e um sintetizador lê de volta. A "correção de pronúncia" no chat é um palpite baseado em erros comuns. A API do Claude é só texto.
- Num app próprio dá para plugar uma avaliação de pronúncia real (que analisa o áudio).
- **Memória de longo prazo:** um banco de dados guarda o progresso; a cada sessão o contexto do professor é montado com onde o aluno parou, erros recentes e a fila de revisão.
- **Fluidez:** pipeline microfone → transcrição (streaming) → Claude → voz (TTS), com streaming nas pontas.

## 3. Primeira proposta (versão nuvem — descartada por custo)

- Front: Next.js 14 + Web Audio API.
- STT: Deepgram ou Azure Speech (alternativa grátis: Web Speech API).
- Cérebro: Claude via API, com system prompt (persona + lição atual + progresso) e tool use para atualizar o progresso.
- Pronúncia: Azure Pronunciation Assessment (nota por fonema; tier grátis ~5h/mês).
- TTS: Azure Neural, ElevenLabs ou OpenAI TTS (grátis: SpeechSynthesis do navegador).
- Persistência: Postgres — trilha CEFR (A1→C1), lições, progresso, repetição espaçada, log de erros.

## 4. Restrições definidas pelo usuário

- Orçamento apertado, **uso pessoal, rodar localmente**, stack livre desde que **gratuita**.
- **Ricardo tem TDAH**: o método convencional é lento para ele; o material precisa ser dinâmico e prático, baseado em pesquisa sobre métodos novos.
- Hardware: **32 GB RAM, RTX 3050 4 GB, Intel i7**.
- Cérebro: **Claude** (tem conta Pro pessoal e conta Max da empresa).
- Nível atual: **muito baixo** — entende pouca coisa; **leitura bem ruim**.
- Tempo disponível: **no máximo 30 min/dia** (pode reduzir se não funcionar).

## 5. Pesquisa: ensino de inglês para TDAH

- Adultos com TDAH aprendendo idioma tendem a preferir sessões individuais e personalizadas, com aprendizado **oral e multissensorial** — ou seja, um tutor por voz.
- Contato **curto, frequente e variado** funciona melhor do que sessões longas e pesadas.
- Não há evidência forte de que TDAH reduza a capacidade de aprender um idioma.
- **Shadowing** (repetir junto com o áudio): revisão de 44 estudos indica ganhos em compreensibilidade, inteligibilidade, sotaque, fluência e prosódia.

Consequências de design:
- Missões diárias curtas, quebradas em blocos de 2–3 min que se alternam (conversa → shadowing → mini-desafio → revisão).
- XP e sequência de dias (gamificação / dopamina).
- Revisão espaçada automática dos erros.
- Conversas sobre a vida real do aluno, não frases artificiais.

## 6. Opções avaliadas para o "cérebro"

- A API do Claude não tem plano grátis.
- Alternativas consideradas: Gemini Flash (grátis na nuvem, mas os prompts podem ser usados para treino) e Ollama (100% local, mais fraco, exige GPU).
- **Decisão final:** usar o Claude pela **assinatura Pro pessoal**, via **Claude Agent SDK**, que autentica com o mesmo login do Claude Code. A Anthropic indica esse login para uso individual — um app pessoal usado só pelo Ricardo se encaixa. Recomendação: usar a conta **Pro pessoal**, não a Max da empresa.

## 7. Stack local escolhida

- **STT:** faster-whisper, modelo **small/medium** (cabe na RTX 3050 4 GB).
- **TTS:** **Kokoro**, rodando na CPU.
- **Pronúncia:** avaliação local comparando o que foi falado com a frase esperada, palavra por palavra (mede inteligibilidade, não analisa fonemas em detalhe).
- **Cérebro:** Claude via Claude Agent SDK (assinatura Pro).
- Persistência local do progresso e das anotações da professora.

## 8. O que foi entregue (app `professor-ingles`)

### Formato das aulas
- **Missões de 15 min**, duas por dia (30 min no total). Cada missão tem 4 blocos curtos:
  1. **Aquecimento:** a professora fala em português e o aluno responde em inglês.
  2. **Frases novas:** ouvir e repetir junto (shadowing).
  3. **Conversa:** ~5 min de role-play por voz.
  4. **Desafio relâmpago:** 8 segundos por frase.
- Botão **"Pular bloco"** sempre disponível.

### Acessibilidade (leitura difícil)
- Voz primeiro; explicações em português; pouquíssimo texto na tela — só a frase atual em letra grande.

### Pronúncia
- Cada palavra fica **verde, amarela ou vermelha**; a frase recebe nota de **0 a 100**.
- A nota mede se dá para entender o que foi dito; não é uma análise fonética detalhada.

### Memória de longo prazo
- O app guarda o progresso e reapresenta frases no momento da revisão (repetição espaçada).
- No fim de cada missão a professora anota os erros frequentes; essas anotações entram no contexto da aula seguinte.

### Trilha
- **14 unidades**, de "Hi, my name is" até contar uma história e dar update na daily.
- A próxima unidade só abre quando a atual é dominada.

### Como rodar (no WSL)
1. `bash setup.sh`
2. Abrir o Claude Code com `npx @anthropic-ai/claude-code`, digitar `/login` e entrar com a conta **Pro pessoal**.
3. `bash start.sh`
4. Abrir `http://localhost:8765` no Chrome.
(Detalhes no `README.md`.)

### Status de testes na entrega
- **Testado:** lógica, interface, fluxo da missão, geração real de áudio da professora (TTS); testes automatizados passaram.
- **Não testado:** conversa real com o Claude (depende do login do usuário) e reconhecimento de fala (o download do modelo Whisper foi bloqueado no ambiente de build).
- Ponto de maior risco na primeira execução: a parte de conversa com o Claude. Erros do terminal devem ser analisados e corrigidos.

## 9. Ideias da proposta original ainda não implementadas (possível evolução)

- Avaliação de pronúncia por fonema (ex.: Azure Pronunciation Assessment), caso se aceite algum custo.
- Trilha CEFR completa A1→C1 (hoje são 14 unidades iniciais).
- Tool use para a professora atualizar o progresso diretamente no banco.
