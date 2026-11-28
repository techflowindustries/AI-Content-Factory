# AI Content Factory — Finance Edition

Automação inicial em nuvem para descobrir pautas de economia, dinheiro, negócios e investimentos, criar roteiros em português brasileiro e renderizar um vídeo vertical de teste.

## Pipeline atual

1. Coleta pautas de Google Trends RSS e Google News RSS.
2. Filtra pautas relacionadas a economia e finanças.
3. Ranqueia por relevância financeira, atualidade e tráfego informado pelo feed.
4. Usa Groq para criar um roteiro original.
5. Gera narração com Edge TTS.
6. Renderiza um MP4 vertical com Python, Pillow e FFmpeg.
7. Armazena pesquisa, ranking, roteiro e vídeo como artifact do GitHub Actions.

> Esta é a primeira etapa funcional. Ainda não integra a montagem documental completa do OpenMontage, não aplica automaticamente a skill Agent Video Editor e não produz a versão long-form. Essas integrações ficam para a próxima fase após validar o pipeline básico.

## Configuração no GitHub

1. Em Settings → Secrets and variables → Actions, crie o secret `GROQ_API_KEY`.
2. Abra a aba Actions e habilite workflows, se solicitado.
3. Selecione **Finance Video Automation** e clique em **Run workflow**.
4. Ao terminar, abra a execução e baixe o artifact `finance-video-...`.

O workflow também está agendado diariamente às 08:00 no horário de Brasília (11:00 UTC). O GitHub pode atrasar execuções agendadas em períodos de alta demanda.

## Execução local (opcional)

- Python 3.12
- FFmpeg
- `pip install -r requirements.txt`
- Configure `GROQ_API_KEY` no ambiente ou em um arquivo `.env` local (nunca faça commit desse arquivo).
- Execute `python main.py`.

## Segurança, direitos e custos

- Nunca coloque chaves de API no código, nos arquivos de configuração ou em commits.
- O repositório está público; use somente GitHub Secrets para credenciais.
- O uso do Groq e do Edge TTS está sujeito a limites, disponibilidade e termos próprios.
- GitHub Actions tem limites de minutos e armazenamento conforme o plano e a visibilidade do repositório.
- O vídeo usa arte gráfica gerada pelo projeto; não baixa nem reutiliza vídeos de terceiros.
- Não há publicação automática no YouTube. A publicação deve ser configurada e aprovada separadamente.
