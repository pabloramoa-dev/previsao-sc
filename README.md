# Previsão SC

Pipeline para @previsaosc, adaptado do motor do Previsão PE. Cadastro de 295 municípios, 24 regiões geográficas imediatas e 7 intermediárias do IBGE. A previsão municipal se refere à sede cadastrada. As coordenadas são do projeto kelvins/municipios-brasileiros (MIT). A malha municipal em assets/sc vem da API oficial do IBGE.

- **6h, Bira** — Grande Florianópolis, Litoral Sul, Serra Catarinense, Extremo Oeste, Litoral Norte e Baixo e Médio Vale do Itajaí.
- **10h, plantão** — busca avisos do INMET e da Defesa Civil via IDAP. Publica em Reel e tenta replicar em Story quando houver aviso oficial elegível. Narra municípios pelo nome até dez, e informa a quantidade acima disso.
- **18h, Bia** — Sul Carbonífero, Meio-Oeste, Oeste, Vale do Rio do Peixe, Planalto Norte e Alto Vale do Itajaí.

Os 12 grupos aparecem ao longo das duas edições. O rodízio troca os municípios destacados em cada grupo. O perfil editorial em config/estado.yaml registra riscos locais como ressaca, cheias do Itajaí-Açu, geada e temporais de granizo. A malha está disponível para uso cartográfico. Os boletins usam o quadro regional do motor e o cenário de litoral.

## Ativação

1. Envie o código para a branch main de pabloramoa-dev/previsao-sc e confira a execução do CI.
2. Em Settings → Secrets and variables → Actions, configure IG_USER_ID e IG_ACCESS_TOKEN da conta profissional. Defina EXPECTED_IG_USERNAME como previsaosc. Execute Token Health e confirme a identidade retornada pela Meta.
3. Rode a coleta e o plantão com simular=true e publicar=false. Revise os artefatos e o relatório de fontes. O plantão consulta o IDAP quando o aviso estadual é disponibilizado ali. Epagri/Ciram e feeds estaduais diretos não estão integrados.
4. Defina AUTOMATION_ENABLED=true para habilitar a rotina. Confira as execuções dos dois boletins e do plantão no horário de Brasília, incluindo o media_id da primeira publicação. O GitHub Actions pode atrasar disparos agendados.
5. Para atendimento a comentários e mensagens, conecte um serviço e um webhook Meta exclusivos de SC. A implantação do serviço exige as credenciais do perfil.

Validação local: python -m scripts.validar_estado, python -m scripts.sc.validar_territorio, python scripts/isolation_guard.py, python -m pytest -q.
