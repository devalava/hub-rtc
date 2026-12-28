# Roteiro do Hub RTC

O que já foi feito e o que falta. O que muda para quem usa fica no [CHANGELOG](../CHANGELOG.md);
o que o Hub ainda não faz, em [Limitações conhecidas](../README.md#limitações-conhecidas).

## Fases

| Fase | Conteúdo | Situação |
| --- | --- | --- |
| 0 | Motores oficiais no Docker | Pronta |
| 1 | Cálculo do Regime Regular (API e tela) | Pronta |
| 2 | Publicação: repositório público, CI, tela no Pages, Hub via Tailscale Funnel | Pronta |
| 3 | Completar o Regime Regular: alíquotas nominais (2027+), Imposto Seletivo, NBS, tipo de documento, exportação do resultado em CSV | Pronta |
| 4 | Simples Nacional | Pronta (NF-e, NFC-e, CT-e e NFS-e; compra governamental fica para depois) |
| 5 | Gerador de DANFSe (PDF a partir do XML da NFS-e) | Pronta |
| 6 | Produção: acesso controlado, servidor da empresa, HTTPS, monitoramento | Em andamento: login pronto (usuário e senha); faltam servidor da empresa, HTTPS e monitoramento |

## Pendências

| Item | O que falta |
| --- | --- |
| Produção | Servidor da empresa, HTTPS e monitoramento |
| Login | Verificação em duas etapas (código no celular) |
| Regime Regular | Exercitar crédito presumido, monofasia e diferimento |
| Simples Nacional | Compra governamental (`tpEnteGov`) |
