# Template CLI Audit Harness

Use este template para registrar a prova executavel de uma entrega.

## Contexto

**Harness version:** 2
**Tarefa:**  
**Spec/tasks:** SPEC- / TASK-
**Requisitos/NFRs:** REQ- / NFR-
**Modulos/contratos:** MOD- / CON- / EVT-
**Branch/commit:**  
**Diretorio raiz:**  
**Ambientes afetados:** back / front / admin / mobile / infra / packages / outro / N/A
**Arquivos alterados:**  
**Data:**  
**Horizonte da evidencia:** LOCAL | CI | STAGING | PRODUCTION
**Horizonte alegado:** LOCAL | CI | STAGING | PRODUCTION
**TDD red:** PRESENCIADA | REGISTRADA_CONTEMPORANEAMENTE | PLAUSIVEL_RETROSPECTIVA | NAO_PROVADA
**Cronologia TDD alegada:** PROVADA | NAO_PROVADA
**Commit intermediario ausente:** NAO - commits | SIM - motivo verificavel
**Executor:**
**Auditor independente:**
**Commit funcional:**
**Commits documentais:** hashes | N/A - motivo verificavel
**Arvore no inicio:**
**Arvore no fim:**
**Divergencias da auditoria:** N/A - nenhuma | divergencias concretas
**Fonte de status atual:** STATUS.md ou equivalente VIGENTE

`Harness version` ausente significa v1. Audits v1 nao ambiguos preservam a
tabela legivel de comando/CWD/objetivo/exit/resultado. Assertion negativa v1
explicitamente identificada sem raw exit e ambigua e deve migrar para v2.

## Preflight Reproduzivel

| Runtime | OS | Shell | Pin | Efetivo | Executavel sanitizado | PATH origem/prioridade | Package manager | Drift status |
|---|---|---|---|---|---|---|---|---|
| Node | Windows/Linux/macOS | PowerShell/bash/zsh |  |  | nome sem path bruto | origem-prioridade sem PATH bruto |  | COMPATIVEL/DRIFT |

| Nome | Fonte | Escopo | Status | Disponibilidade |
|---|---|---|---|---|
| VAR_PUBLICA | manifest/provider/CI | build/runtime | PRESENTE/AUSENTE | ANTES_BUILD/RUNTIME |

Nunca registrar valor, secret ou PATH bruto. O schema de env e fechado em
`Nome`, `Fonte`, `Escopo`, `Status` e `Disponibilidade`.

## Scripts Descobertos

| Fonte | Scripts/comandos relevantes |
|---|---|
| `package.json` |  |
| `Makefile` |  |
| `pyproject.toml` |  |
| CI/docs |  |

## Comandos Executados

| # | Evidencia | Tipo | Ator/papel | Horizonte | Comando | CWD | Objetivo | Guard exit | Raw exit | Expected raw exit | Resultado | Observacao/prova substituta | Reexecuta evidencia | Reexecuta tipo |
|---:|---|---|---|---|---|---|---|---:|---:|---:|---|---|---|---|
| 1 | EVD-001 | COMANDO/ASSERT_POSITIVA/ASSERT_NEGATIVA/AUDIT_REEXECUTION/PREVIEW_STEP/CLEANUP | executor/auditor | LOCAL/CI/STAGING/PRODUCTION |  |  |  |  |  |  | PASS/FAIL/LACUNA/SKIP_JUSTIFICADO | resumo sem dados brutos sensiveis | EVD-NNN ou N/A | tipo original ou N/A |

`ASSERT_NEGATIVA` PASS usa `guard_exit=0`, `raw_exit=1` e
`expected_raw_exit=1`. `AUDIT_REEXECUTION` recebe EVD proprio, ator distinto e
proveniencia. `CLEANUP` 143 so vale se deliberado, isolado e com processo ausente.

## Ciclo Preview

| Etapa | Evidencia | Resultado | Detalhe |
|---|---|---|---|
| BUILD | EVD- | PASS |  |
| EXECUTAVEL | EVD- | PASS | identidade sanitizada |
| PID | EVD- | PASS |  |
| READINESS | EVD- | PASS |  |
| DEEP_ROUTE | EVD- | PASS |  |
| ENTRY | EVD- | PASS |  |
| ASSET | EVD- | PASS |  |
| SHUTDOWN | EVD- | PASS |  |
| CLEANUP | EVD- | PASS | processo ausente |

## Inventario Documental

| Documento | Classificacao | Autoridade | Acao | Descoberto por |
|---|---|---|---|---|
| STATUS.md | VIGENTE/HISTORICO/DERIVADO/CONGELADO | LOCAL_RULE/FROZEN_ADR_CONTRACT/ACTIVE_SPEC/EXECUTABLE_EVIDENCE/GENERIC_TEMPLATE | PRESERVAR/RECONCILIAR/ATUALIZAR | index/lista/descoberta/crossref |

## Documentos Descobertos

| Documento | Fonte de descoberta |
|---|---|
|  | DOCUMENTATION_INDEX/lista/arquivos/referencia cruzada |

Conflito de autoridade usa `PRESERVAR_E_RECONCILIAR`; `HISTORICO` nunca e
fonte de status atual e documento `CONGELADO` nao e sobrescrito por template.

## Saidas Relevantes

```text
Cole apenas trechos essenciais: erro, warning relevante, resumo de testes ou build.
Nao cole secrets.
```

## Testes E Provas

**Teste especifico:**  
**Teste de regressao:**  
**Build/typecheck/lint:**  
**Smoke:**  

## Rastreabilidade Demonstrada

| Requisito | Modulo/contrato | Task | Teste/gate | Evidencia | Resultado |
|---|---|---|---|---|---|
| REQ-/AC-/NFR- | MOD-/CON-/EVT- | TASK- | TEST-/FIT- | EVD- | PROVADO/FALHOU/LACUNA/N/A |

Todo `N/A` exige justificativa. Elo ausente em fluxo critico impede aprovacao.

## Lacunas

- N/A - nenhuma lacuna livre; use a tabela abaixo para lacuna com ownership.

| ID | Lacuna | Bloqueante? | Acao | Responsavel | Prazo/criterio |
|---|---|---|---|---|---|
| GAP-001 |  | SIM/NAO |  |  | data ISO ou criterio verificavel |

`REPROVADO` sem comando `FAIL` exige ao menos uma lacuna estruturada
`Bloqueante? = SIM`, com acao, responsavel e prazo/criterio concretos.

## Fechamento De Ciclo

**Status geral atualizado em `STATUS.md`:** SIM | N/A - motivo verificavel
**Status por ambiente atualizado em `STATUS.md`:** SIM | N/A - motivo verificavel
**Ambientes sem validacao e motivo:** N/A - todos validados | ambientes + motivo
**Migrations do ciclo:** caminhos | N/A - nenhuma migration
**Diretorio canonico de migrations confirmado:** caminho | N/A - nenhuma migration
**Lacunas de replicacao do banco:** N/A - nenhuma | lacuna concreta

## Falhas

-  

Coerencia obrigatoria dos resultados individuais: no v1, `PASS` usa exit `0`.
No v2, a verdade vem da combinacao tipo + `guard_exit` + `raw_exit` +
`expected_raw_exit`; PASS nunca depende somente do guard. `FAIL` registra a
falha observavel; `LACUNA`/`SKIP_JUSTIFICADO` usam exits `N/A` e justificativa
concreta. Falha comprovada exige o veredito global `REPROVADO`; aprovacao nao
mascara lacuna e ressalva exige acao, responsavel e prazo/criterio.

## Veredito

**Veredito:** APROVADO | APROVADO_COM_RESSALVAS | QUESTIONAR | REPROVADO
**Justificativa:**  
**Proximo passo:** N/A - nenhuma acao | acao concreta
**Ressalva:** N/A - sem ressalva | lacuna nao critica concreta
**Acao da ressalva:** N/A - sem ressalva | acao concreta
**Responsavel pela ressalva:** N/A - sem ressalva | owner
**Prazo/criterio da ressalva:** N/A - sem ressalva | data ISO ou criterio verificavel
