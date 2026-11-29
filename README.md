# OACI — Observatório Astronômico Computacional Independente

Versão experimental 0.2.1 • [Painel](https://mesquita1991.github.io/oaci/) • [Execuções](https://github.com/mesquita1991/oaci/actions) • [Evidências](https://github.com/mesquita1991/oaci/releases).

**Busca por inéditas bloqueada. Nenhuma descoberta confirmada.** Não confundir dados simulados, falhas de aquisição ou um sinal periódico com descoberta validada.

## Protocolo piloto
- 150 RRab Gaia DR3 (50 por faixa G 15–16, 16–17, 17–18); 150 controles SDSS Stripe 82 v4.2 (g SDSS em faixas equivalentes aproximadas, não fotometricamente idênticas a G Gaia).
- Registros da mesma região, seleção anterior aos resultados ZTF DR24. Controles relativamente estáveis, não estabilidade absoluta; época e movimento próprio podem afetar cruzamentos. Validação inicial exclusiva de RRab.
- Uma curva ZTF g escolhida por distância angular e número de épocas válidas, sem otimização pela potência. Lomb–Scargle ponderado; janela espectral e picos alternativos diagnósticos, não eliminação completa de aliases.
- Prepare / predict / score em jobs separados. Identificadores mascarados; rótulos não fornecidos ao job de predição; hashes congelados antes da avaliação. Não constitui cegamento humano independente.
- Metas provisórias: >=100 avaliáveis de cada classe, sensibilidade >=80%, especificidade >=95%, recuperação do período >=80% entre RRab detectadas (tolerância 1%). IC95% exatos, perdas e desempenho ponta a ponta registrados. Qualquer ajuste exige nova coorte independente. Mesmo se aprovado, revisão externa e confirmação em levantamento independente serão necessárias antes de mineração.
- SQLite incremental e artefatos por execução; arquivo de evidências em GitHub Releases condicionado ao êxito do arquivamento; o catálogo SDSS completo é referenciado por URL/hash, não redistribuído integralmente. Não equivale a preservação arquivística permanente nem DOI.
- Benchmark por despacho manual ou alteração de código. O workflow independente de saúde está configurado para uma sondagem diária, sem mineração nem coleta em massa. Não se fazem submissões automáticas ao VSX.

## Operação e auditoria
[Auditoria de 29/11/2026](docs/audit-2026-11-29.md). A disponibilidade do portal e a execução computacional não significam validação científica. Os espelhos ESA, ARI e AIP são consultados com validação de esquema e proveniência; falhas não contam como resultados negativos.

## Fontes
[Gaia DR3](https://gea.esac.esa.int/archive/) · [SDSS Stripe 82 v4.2](https://faculty.washington.edu/ivezic/sdss/catalogs/stripe82.html) · [ZTF API](https://irsa.ipac.caltech.edu/docs/program_interface/ztf_lightcurve_api.html). Atribuir crédito aos projetos e respectivas publicações ao reutilizar dados.

Versões 0.1.0 e 0.2.0 foram entregues como arquivos ZIP locais; a migração integral desses arquivos históricos ao GitHub ainda não foi concluída.
