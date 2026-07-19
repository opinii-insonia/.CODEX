# Metodo Harness Canonico

Harness e o contrato de prova executavel do kit.

Uma entrega sem Harness pode ate estar correta, mas ainda nao foi demonstrada.
O Harness transforma "rodei uns testes" em evidencia auditavel.

---

## O Que Conta Como Harness

Harness e um conjunto de verificacoes reais, executadas ou justificadamente
registradas, com:

- Comando.
- Diretorio de execucao.
- Objetivo.
- Exit code.
- Resultado resumido.
- Falhas e warnings relevantes.
- Lacunas que nao puderam ser verificadas.
- Veredito.

Use `T_Templates/T_Template_CLI_AUDIT.md` para registrar.

O Harness e a ultima linha da matriz operacional:

```text
REQ/NFR -> MOD/CON/EVT -> TASK -> TEST/FIT -> EVD
```

Cada evidencia recebe ID `EVD-*` e aponta a exigencia, task e teste/gate que
prova. Saida de comando sem vinculo rastreavel e diagnostico, nao prova de
aceite.

---

## Contrato Versionado

- `Harness version` ausente ou igual a `1` usa o contrato v1 existente.
- `Harness version: 2` ativa o schema fechado v2 deste metodo.
- v1 nao ambiguo continua valido. v1 que identifica semanticamente uma
  `ASSERT_NEGATIVA` ou `negative assertion` sem raw exit e rejeitado.
- O parser valida texto Markdown; nunca executa comandos registrados.

No v2, cada evidencia declara `Tipo`, `Ator/papel`, `Horizonte`,
`guard_exit`, `raw_exit`, `expected_raw_exit`, `Resultado` e observacao.
Os tipos fechados sao `COMANDO`, `ASSERT_POSITIVA`, `ASSERT_NEGATIVA`,
`AUDIT_REEXECUTION`, `PREVIEW_STEP` e `CLEANUP`.

| Tipo | PASS valido |
|---|---|
| `COMANDO`, `ASSERT_POSITIVA`, `PREVIEW_STEP` | `guard_exit=0` e `raw_exit=expected_raw_exit=0` |
| `ASSERT_NEGATIVA` | `guard_exit=0` e `raw_exit=expected_raw_exit=1` |
| `AUDIT_REEXECUTION` | novo EVD, ator distinto, referencia e tipo originais, mesmos exits verdadeiros |
| `CLEANUP` | `0/0/0`; ou `guard_exit=0` e raw/expected `143`, somente deliberado, isolado e com processo ausente |

PASS nunca depende somente do guard. `raw_exit >= 2` e erro operacional, nao
prova de ausencia. Mismatch entre raw e expected reprova. O exit 143 nao e
excecao geral: vale apenas em `CLEANUP` depois de readiness e assertions PASS.

## Preflight Reproduzivel

Antes da prova, o v2 registra:

- OS e shell reais;
- runtime pinado e efetivo;
- identidade sanitizada do executavel;
- origem/prioridade sanitizada no PATH, nunca o PATH bruto;
- package manager efetivo;
- envs de build e runtime somente por `Nome`, `Fonte`, `Escopo`, `Status` e
  disponibilidade, nunca por valor.

Drift entre pin, executavel ou PATH invalida a prova ate uma execucao filha
reproduzivel demonstrar o runtime correto. Variavel build-time injetada depois
do build nao prova o artefato. Secret, valor de env, PATH bruto, ANSI, C0/C1,
bidi ou NUL nunca entram no audit.

## Horizontes De Evidencia

Toda prova declara um horizonte fechado: `LOCAL`, `CI`, `STAGING` ou
`PRODUCTION`. Evidencia de horizonte inferior nao sustenta claim superior;
o excesso vira `GAP-*` estruturado. Preview local prova preview local, nao
deploy ou comportamento de production.

## Ciclo Preview

Quando houver preview, registrar separadamente build, executavel, PID,
readiness, deep route, entry, asset, shutdown e cleanup. O processo precisa
estar ausente depois do cleanup. Assertion e cleanup nao podem compartilhar a
mesma semantica de exit.

## Forca Da Cronologia TDD

Classifique o vermelho como `PRESENCIADA`,
`REGISTRADA_CONTEMPORANEAMENTE`, `PLAUSIVEL_RETROSPECTIVA` ou `NAO_PROVADA`.
Somente as duas primeiras sustentam cronologia provada. Declare quando nao
existe commit intermediario; relato retrospectivo nunca e promovido a fato.

## Auditoria Independente

Registre executor, auditor distinto, commit funcional, commits documentais,
arvore no inicio/fim e divergencias. O auditor cria EVD novo do tipo
`AUDIT_REEXECUTION`; reutilizar o EVD do executor ou apenas reler o auto-relato
nao e independencia. O validator comprova coerencia estrutural. O WorkAuditor
comprova independencia real reexecutando comandos e observando exits.

## Autoridade Documental

A precedencia numerica e: `LOCAL_RULE=1`, `FROZEN_ADR_CONTRACT=2`,
`ACTIVE_SPEC=3`, `EXECUTABLE_EVIDENCE=4`, `GENERIC_TEMPLATE=5`. Menor numero
tem maior autoridade.

O inventario parte de `DOCUMENTATION_INDEX` quando existir, expande por
descoberta de arquivos e referencias cruzadas e classifica cada item como
`VIGENTE`, `HISTORICO`, `DERIVADO` ou `CONGELADO`. Conflito em que fonte de
menor autoridade tenta sobrescrever a maior gera `QUESTIONAR` e modo
`PRESERVAR_E_RECONCILIAR`. Documento `HISTORICO` nunca fornece status atual;
`STATUS` usado como estado presente deve ser `VIGENTE`.

---

## Ordem Recomendada

1. Descobrir scripts reais: `package.json`, `Makefile`, `pyproject.toml`,
   `Cargo.toml`, `go.mod`, CI ou docs.
2. Rodar o teste mais especifico primeiro.
3. Rodar validadores locais: lint, typecheck, unit, integration.
4. Rodar build quando a mudanca pode afetar empacotamento ou runtime.
5. Rodar smoke manual ou automatizado do fluxo principal.
6. Registrar falhas, lacunas e comandos nao encontrados.
7. Antes do fechamento, confirmar que `STATUS.md` sera atualizado com status
   geral, status por ambiente e migrations do ciclo quando houver.
8. Conferir DoR antes da implementacao e DoD antes do fechamento, conforme
   `T_Templates/T_Template_SPEC.md`.
9. Verificar que todos os `REQ-*` e `NFR-*` ativos possuem `TEST-*`/`FIT-*` e
   `EVD-*`, ou `N/A` justificado.

---

## Regras Duras

- Nunca inventar comando.
- Nunca esconder exit code diferente de zero.
- Nunca chamar warning de irrelevante sem justificar.
- Nunca aprovar fluxo critico sem teste ou prova substituta forte.
- Nunca usar producao como ambiente de teste sem `@CRED` e autorizacao explicita.
- Nunca imprimir secrets em log, terminal ou relatorio.
- Nunca fechar ciclo relevante sem registrar qual ambiente foi validado, qual
  ficou sem validacao e qual status por ambiente/progresso precisa entrar no
  `STATUS.md`.
- Nunca aprovar com elo quebrado na rastreabilidade de requisito critico.
- Nunca usar `PASS`/`FAIL` como veredito global; esses termos classificam
  somente resultados individuais de comandos.

---

## Classificacao De Resultado

- `PASS`: comando executou e validou o objetivo.
- `FAIL`: comando falhou ou revelou bug.
- `SKIP_JUSTIFICADO`: comando nao existe ou nao se aplica, com motivo.
- `LACUNA`: comando necessario nao pode ser executado ou falta contexto.

---

## Politica De Veredito

- Qualquer `FAIL` em teste, build, typecheck, lint critico ou smoke principal
  bloqueia fechamento.
- `LACUNA` em fluxo critico gera `QUESTIONAR` ou `REPROVADO`, conforme risco.
- `SKIP_JUSTIFICADO` e aceitavel apenas quando existe prova substituta.

O veredito global do Harness usa exclusivamente:

- `APROVADO`: DoD atendida, elos rastreaveis e nenhuma falha/lacuna bloqueante.
- `APROVADO_COM_RESSALVAS`: lacuna nao critica, explicita, com dono e follow-up.
- `QUESTIONAR`: falta contexto, acesso, comando ou evidencia para concluir.
- `REPROVADO`: falha comprovada, requisito nao atendido, regressao, risco
  critico ou lacuna bloqueante.

Se falta evidencia, use `QUESTIONAR`; se existe evidencia de falha, use
`REPROVADO`.

Harness bom nao e lista grande de comandos. E a menor prova forte o suficiente
para sustentar a entrega.
