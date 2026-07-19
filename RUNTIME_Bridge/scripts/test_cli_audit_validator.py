from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import validate_cli_audit as validator


def audit(
    *,
    command_rows: str,
    trace_rows: str,
    verdict: str = "APROVADO",
    context_requirements: str = "REQ-001",
    gaps: str = "- N/A - nenhuma lacuna",
    failures: str = "- N/A - nenhuma falha",
    reservation: str = "",
    cycle_close: str | None = None,
) -> str:
    closing = cycle_close if cycle_close is not None else """
**Status geral atualizado em `STATUS.md`:** SIM
**Status por ambiente atualizado em `STATUS.md`:** SIM
**Ambientes sem validacao e motivo:** N/A - todos os ambientes aplicaveis foram validados
**Migrations do ciclo:** N/A - nenhuma migration neste ciclo
**Diretorio canonico de migrations confirmado:** N/A - nenhuma migration neste ciclo
**Lacunas de replicacao do banco:** N/A - nenhuma lacuna de replicacao
"""
    return f"""# CLI Audit Harness

## Contexto

**Tarefa:** validar runtime P1
**Spec/tasks:** SPEC-101 / TASK-001
**Requisitos/NFRs:** {context_requirements}
**Modulos/contratos:** MOD-001 / CON-001
**Branch/commit:** codex/p1 / {'a' * 40}
**Diretorio raiz:** .
**Ambientes afetados:** infra
**Arquivos alterados:** RUNTIME_Bridge/scripts/gate.py
**Data:** 2026-07-16

## Comandos Executados

| # | Evidencia | Comando | CWD | Objetivo | Exit code | Resultado | Observacao/prova substituta |
|---:|---|---|---|---|---:|---|---|
{command_rows}

## Rastreabilidade Demonstrada

| Requisito | Modulo/contrato | Task | Teste/gate | Evidencia | Resultado |
|---|---|---|---|---|---|
{trace_rows}

## Lacunas

{gaps}

## Fechamento De Ciclo

{closing}

## Falhas

{failures}

## Veredito

**Veredito:** {verdict}
**Justificativa:** veredito sustentado pelos comandos e pela rastreabilidade
**Proximo passo:** revisar e integrar o resultado
{reservation}
"""


def audit_v2(
    *,
    command_rows: str | None = None,
    trace_rows: str | None = None,
    preflight_rows: str | None = None,
    env_rows: str | None = None,
    preview_rows: str | None = None,
    inventory_rows: str | None = None,
    discovered_rows: str | None = None,
    claim_horizon: str = "LOCAL",
    tdd_red: str = "PRESENCIADA",
    tdd_chronology: str = "PROVADA",
    executor: str = "executor",
    auditor: str = "auditor-independente",
    current_status_source: str = "STATUS.md",
    include_preview: bool = True,
) -> str:
    commands = command_rows or """| 1 | EVD-001 | ASSERT_POSITIVA | executor | LOCAL | python -m unittest | . | executar testes | 0 | 0 | 0 | PASS | testes aprovados | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | python -m unittest | . | reexecutar testes | 0 | 0 | 0 | PASS | reexecucao independente aprovada | EVD-001 | ASSERT_POSITIVA |"""
    if include_preview:
        commands += "\n| 90 | EVD-090 | PREVIEW_STEP | executor | LOCAL | check readiness | . | validar readiness | 0 | 0 | 0 | PASS | readiness comprovada | N/A | N/A |"
        commands += "\n| 91 | EVD-091 | CLEANUP | executor | LOCAL | stop preview | . | limpar preview | 0 | 0 | 0 | PASS | PROCESSO_AUSENTE | N/A | N/A |"
    traces = trace_rows or "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 | PROVADO |"
    if include_preview:
        traces += "\n| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-090 | EVD-090 | PROVADO |"
        traces += "\n| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-091 | EVD-091 | PROVADO |"
    preflight = preflight_rows or "| Node | Windows | PowerShell | 24.0.0 | 24.0.0 | node.exe | toolchain-node-priority-1 | pnpm-10 | COMPATIVEL |"
    envs = env_rows or "| VITE_API_URL | manifest | build | PRESENTE | ANTES_BUILD |"
    preview = preview_rows or """| BUILD | EVD-090 | PASS | artefato criado |
| EXECUTAVEL | EVD-090 | PASS | identidade sanitizada |
| PID | EVD-090 | PASS | pid registrado |
| READINESS | EVD-090 | PASS | pronto |
| DEEP_ROUTE | EVD-090 | PASS | rota profunda respondeu |
| ENTRY | EVD-090 | PASS | entry validada |
| ASSET | EVD-090 | PASS | asset validado |
| SHUTDOWN | EVD-090 | PASS | encerramento solicitado |
| CLEANUP | EVD-091 | PASS | processo ausente |"""
    inventory = inventory_rows or """| AGENTS.md | VIGENTE | LOCAL_RULE | PRESERVAR | lista inicial |
| ADR-0001.md | CONGELADO | FROZEN_ADR_CONTRACT | PRESERVAR | referencia cruzada |
| SPEC.md | VIGENTE | ACTIVE_SPEC | RECONCILIAR | lista inicial |
| CLI_AUDIT.md | DERIVADO | EXECUTABLE_EVIDENCE | ATUALIZAR | evidencia executavel |
| TEMPLATE.md | DERIVADO | GENERIC_TEMPLATE | PRESERVAR | lista inicial |
| STATUS.md | VIGENTE | LOCAL_RULE | ATUALIZAR | lista inicial |
| README.md | VIGENTE | LOCAL_RULE | PRESERVAR | descoberta por arquivos |"""
    discovered = discovered_rows or """| AGENTS.md | lista inicial |
| ADR-0001.md | referencia cruzada |
| SPEC.md | lista inicial |
| CLI_AUDIT.md | evidencia executavel |
| TEMPLATE.md | lista inicial |
| STATUS.md | lista inicial |
| README.md | descoberta por arquivos |"""
    preview_section = f"""## Ciclo Preview

| Etapa | Evidencia | Resultado | Detalhe |
|---|---|---|---|
{preview}

""" if include_preview or preview_rows is not None else ""
    return f"""# CLI Audit Harness

## Contexto

**Harness version:** 2
**Tarefa:** validar Harness v2
**Spec/tasks:** SPEC-201 / TASK-001
**Requisitos/NFRs:** REQ-001
**Modulos/contratos:** MOD-001 / CON-001
**Branch/commit:** codex/v2 / {'b' * 40}
**Diretorio raiz:** .
**Ambientes afetados:** packages
**Arquivos alterados:** RUNTIME_Bridge/scripts/validate_cli_audit.py
**Data:** 2026-07-19
**Horizonte da evidencia:** LOCAL
**Horizonte alegado:** {claim_horizon}
**TDD red:** {tdd_red}
**Cronologia TDD alegada:** {tdd_chronology}
**Commit intermediario ausente:** NAO - red e green preservados em commits distintos
**Executor:** {executor}
**Auditor independente:** {auditor}
**Commit funcional:** {'c' * 40}
**Commits documentais:** {'d' * 40}
**Arvore no inicio:** {'e' * 40}
**Arvore no fim:** {'f' * 40}
**Divergencias da auditoria:** N/A - nenhuma divergencia
**Fonte de status atual:** {current_status_source}

## Preflight Reproduzivel

| Runtime | OS | Shell | Pin | Efetivo | Executavel sanitizado | PATH origem/prioridade | Package manager | Drift status |
|---|---|---|---|---|---|---|---|---|
{preflight}

| Nome | Fonte | Escopo | Status | Disponibilidade |
|---|---|---|---|---|
{envs}

## Comandos Executados

| # | Evidencia | Tipo | Ator/papel | Horizonte | Comando | CWD | Objetivo | Guard exit | Raw exit | Expected raw exit | Resultado | Observacao/prova substituta | Reexecuta evidencia | Reexecuta tipo |
|---:|---|---|---|---|---|---|---|---:|---:|---:|---|---|---|---|
{commands}

{preview_section}
## Inventario Documental

| Documento | Classificacao | Autoridade | Acao | Descoberto por |
|---|---|---:|---|---|
{inventory}

## Documentos Descobertos

| Documento | Fonte de descoberta |
|---|---|
{discovered}

## Rastreabilidade Demonstrada

| Requisito | Modulo/contrato | Task | Teste/gate | Evidencia | Resultado |
|---|---|---|---|---|---|
{traces}

## Lacunas

- N/A - nenhuma lacuna

## Fechamento De Ciclo

**Status geral atualizado em `STATUS.md`:** SIM
**Status por ambiente atualizado em `STATUS.md`:** SIM
**Ambientes sem validacao e motivo:** N/A - todos os ambientes aplicaveis foram validados
**Migrations do ciclo:** N/A - nenhuma migration neste ciclo
**Diretorio canonico de migrations confirmado:** N/A - nenhuma migration neste ciclo
**Lacunas de replicacao do banco:** N/A - nenhuma lacuna de replicacao

## Falhas

- N/A - nenhuma falha

## Veredito

**Veredito:** APROVADO
**Justificativa:** veredito sustentado por evidencias v2 e reexecucao independente
**Proximo passo:** integrar o resultado validado
"""


class CLIAuditValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "CLI_AUDIT.md"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write(self, body: str) -> validator.ValidationResult:
        self.path.write_text(body, encoding="utf-8")
        return validator.validate_cli_audit(self.path)

    def test_valid_approved_audit(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | 10 testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_pass_requires_zero_exit(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 2 | PASS | testes falharam |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ))
        self.assertIn("pass-with-nonzero-exit", {issue.code for issue in checked.errors})

    def test_failure_cannot_be_masked_by_approval(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 1 | FAIL | uma regressao |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-001 | FALHOU |",
            failures="- regressao reproduzida em test_gate",
        ))
        codes = {issue.code for issue in checked.errors}
        self.assertIn("failure-masked-by-verdict", codes)
        self.assertIn("approval-masks-gap", codes)

    def test_reservation_requires_structured_followup(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | playwright test | front | validar navegador | N/A | SKIP_JUSTIFICADO | ambiente sem browser; unitario EVD-002 substitui |\n| 2 | EVD-002 | npm test | front | validar unidade | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-002 | TASK-001 | TEST-001 | EVD-002 | PROVADO |",
            verdict="APROVADO_COM_RESSALVAS",
            gaps="- navegador nao validado neste ambiente",
        ))
        self.assertIn("incomplete-reservation", {issue.code for issue in checked.errors})

    def test_complete_reservation_is_valid(self) -> None:
        reservation = """
**Ressalva:** navegador nao disponivel neste runner
**Acao da ressalva:** executar Playwright em staging
**Responsavel pela ressalva:** equipe QA
**Prazo/criterio da ressalva:** antes do merge da PR
"""
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | playwright test | front | validar navegador | N/A | SKIP_JUSTIFICADO | ambiente sem browser; unitario EVD-002 substitui |\n| 2 | EVD-002 | npm test | front | validar unidade | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-002 | TASK-001 | TEST-001 | EVD-002 | PROVADO |",
            verdict="APROVADO_COM_RESSALVAS",
            gaps="- navegador nao validado neste ambiente",
            reservation=reservation,
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_traceability_cannot_reference_unknown_evidence(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-999 | PROVADO |",
        ))
        codes = {issue.code for issue in checked.errors}
        self.assertIn("unknown-traceability-evidence", codes)
        self.assertIn("unmapped-command-evidence", codes)

    def test_traceability_requires_complete_chain_and_context_coverage(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 |  |  |  | EVD-001 | PROVADO |",
            context_requirements="REQ-001 / NFR-001",
        ))
        codes = {issue.code for issue in checked.errors}
        self.assertIn("invalid-traceability-module", codes)
        self.assertIn("invalid-traceability-task", codes)
        self.assertIn("invalid-traceability-test", codes)
        self.assertIn("unmapped-declared-requirement", codes)

    def test_traceability_covers_all_declared_req_and_nfr_ids(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 / NFR-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
            context_requirements="REQ-001 / NFR-001",
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_escaped_pipe_is_valid_inside_command_cell(self) -> None:
        checked = self.write(audit(
            command_rows=r"| 1 | EVD-001 | python -m unittest \| Tee-Object results.txt | . | executar e registrar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_reprovado_accepts_structured_blocking_gap(self) -> None:
        structured_gap = """| ID | Lacuna | Bloqueante? | Acao | Responsavel | Prazo/criterio |
|---|---|---|---|---|---|
| GAP-001 | ambiente critico indisponivel | SIM | restaurar runner e repetir gate | equipe de plataforma | antes do merge |"""
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | integration test | . | validar ambiente critico | N/A | LACUNA | runner indisponivel |",
            trace_rows="| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | LACUNA |",
            verdict="REPROVADO",
            gaps=structured_gap,
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_cycle_close_is_required(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
            cycle_close="",
        ))
        self.assertIn("incomplete-cycle-close", {issue.code for issue in checked.errors})

    def test_fenced_or_commented_contract_does_not_count(self) -> None:
        body = "<!--\n" + audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | ok |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ) + "\n-->"
        checked = self.write(body)
        self.assertIn("missing-command-table", {issue.code for issue in checked.errors})

    def test_duplicate_semantic_verdict_is_rejected(self) -> None:
        body = audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | ok |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ) + "\n**Veredito:** APROVADO\n"
        checked = self.write(body)
        self.assertIn("verdict-cardinality", {issue.code for issue in checked.errors})

    def test_json_shape_is_machine_readable(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ))
        payload = json.loads(json.dumps(checked.to_dict()))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["commands"], 1)

    def test_json_cli_contract_and_exit_code(self) -> None:
        self.path.write_text(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(Path(validator.__file__)), str(self.path), "--json"],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(json.loads(completed.stdout)["ok"])


class CLIAuditValidatorV2Cases(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "CLI_AUDIT_V2.md"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write(self, body: str) -> validator.ValidationResult:
        self.path.write_text(body, encoding="utf-8")
        return validator.validate_cli_audit(self.path)

    def codes(self, body: str) -> set[str]:
        return {issue.code for issue in self.write(body).errors}

    def test_case_01_negative_assertion_raw_one_is_valid(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_NEGATIVA | executor | LOCAL | rg forbidden bundle | . | provar ausencia | 0 | 1 | 1 | PASS | ausencia confirmada | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | rg forbidden bundle | . | reexecutar prova negativa | 0 | 1 | 1 | PASS | reexecucao independente confirmou ausencia | EVD-001 | ASSERT_NEGATIVA |"""
        checked = self.write(audit_v2(command_rows=commands))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_case_02_negative_assertion_only_guard_zero_is_rejected(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_NEGATIVA | executor | LOCAL | rg forbidden bundle | . | provar ausencia | 0 | N/A | 1 | PASS | guard passou sem raw | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | rg forbidden bundle | . | reexecutar prova negativa | 0 | N/A | 1 | PASS | guard passou sem raw | EVD-001 | ASSERT_NEGATIVA |"""
        codes = self.codes(audit_v2(command_rows=commands))
        self.assertTrue({"negative-assertion-missing-raw-exit", "pass-based-only-on-guard"} & codes)

    def test_case_03_negative_assertion_raw_two_is_operational_error(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_NEGATIVA | executor | LOCAL | rg forbidden bundle | . | provar ausencia | 0 | 2 | 1 | PASS | rg falhou operacionalmente | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | rg forbidden bundle | . | reexecutar prova negativa | 0 | 1 | 1 | PASS | reexecucao confirmou ausencia | EVD-001 | ASSERT_NEGATIVA |"""
        self.assertIn("operational-raw-exit", self.codes(audit_v2(command_rows=commands)))

    def test_case_04_runtime_drift_cannot_count_as_proof(self) -> None:
        preflight = "| Node | Windows | PowerShell | 24.0.0 | 22.0.0 | node.exe | system-node-priority-1 | pnpm-10 | DRIFT |"
        self.assertIn("runtime-drift-counted-as-proof", self.codes(audit_v2(preflight_rows=preflight)))

    def test_case_05_build_time_env_defined_after_build_is_rejected(self) -> None:
        envs = "| VITE_API_URL | shell tardio | build | PRESENTE | APOS_BUILD |"
        self.assertIn("build-time-env-late", self.codes(audit_v2(env_rows=envs)))

    def test_case_06_local_horizon_cannot_claim_production(self) -> None:
        self.assertIn("horizon-overclaim", self.codes(audit_v2(claim_horizon="PRODUCTION")))

    def test_case_07_generic_template_cannot_overwrite_frozen_document(self) -> None:
        inventory = """| AGENTS.md | VIGENTE | LOCAL_RULE | PRESERVAR | lista inicial |
| ADR-0001.md | CONGELADO | GENERIC_TEMPLATE | SOBRESCREVER | referencia cruzada |
| SPEC.md | VIGENTE | ACTIVE_SPEC | RECONCILIAR | lista inicial |
| CLI_AUDIT.md | DERIVADO | EXECUTABLE_EVIDENCE | ATUALIZAR | evidencia executavel |
| TEMPLATE.md | DERIVADO | GENERIC_TEMPLATE | PRESERVAR | lista inicial |
| STATUS.md | VIGENTE | LOCAL_RULE | ATUALIZAR | lista inicial |
| README.md | VIGENTE | LOCAL_RULE | PRESERVAR | descoberta por arquivos |"""
        self.assertIn("frozen-document-overwrite-risk", self.codes(audit_v2(inventory_rows=inventory)))

    def test_case_08_discovered_readme_must_be_in_reconciled_inventory(self) -> None:
        inventory = """| AGENTS.md | VIGENTE | LOCAL_RULE | PRESERVAR | lista inicial |
| ADR-0001.md | CONGELADO | FROZEN_ADR_CONTRACT | PRESERVAR | referencia cruzada |
| SPEC.md | VIGENTE | ACTIVE_SPEC | RECONCILIAR | lista inicial |
| CLI_AUDIT.md | DERIVADO | EXECUTABLE_EVIDENCE | ATUALIZAR | evidencia executavel |
| TEMPLATE.md | DERIVADO | GENERIC_TEMPLATE | PRESERVAR | lista inicial |
| STATUS.md | VIGENTE | LOCAL_RULE | ATUALIZAR | lista inicial |"""
        self.assertIn("incomplete-document-inventory", self.codes(audit_v2(inventory_rows=inventory)))

    def test_case_09_historical_report_cannot_be_current_status(self) -> None:
        inventory = """| AGENTS.md | VIGENTE | LOCAL_RULE | PRESERVAR | lista inicial |
| ADR-0001.md | CONGELADO | FROZEN_ADR_CONTRACT | PRESERVAR | referencia cruzada |
| SPEC.md | VIGENTE | ACTIVE_SPEC | RECONCILIAR | lista inicial |
| CLI_AUDIT.md | DERIVADO | EXECUTABLE_EVIDENCE | ATUALIZAR | evidencia executavel |
| TEMPLATE.md | DERIVADO | GENERIC_TEMPLATE | PRESERVAR | lista inicial |
| STATUS.md | VIGENTE | LOCAL_RULE | ATUALIZAR | lista inicial |
| README.md | VIGENTE | LOCAL_RULE | PRESERVAR | descoberta por arquivos |
| relatorio.md | HISTORICO | EXECUTABLE_EVIDENCE | PRESERVAR | referencia cruzada |"""
        discovered = """| AGENTS.md | lista inicial |
| ADR-0001.md | referencia cruzada |
| SPEC.md | lista inicial |
| CLI_AUDIT.md | evidencia executavel |
| TEMPLATE.md | lista inicial |
| STATUS.md | lista inicial |
| README.md | descoberta por arquivos |
| relatorio.md | referencia cruzada |"""
        body = audit_v2(inventory_rows=inventory, discovered_rows=discovered, current_status_source="relatorio.md")
        self.assertIn("historical-status-confusion", self.codes(body))

    def test_case_10_retrospective_red_is_not_proven_chronology(self) -> None:
        body = audit_v2(tdd_red="PLAUSIVEL_RETROSPECTIVA", tdd_chronology="PROVADA")
        self.assertIn("unproven-tdd-chronology", self.codes(body))

    def test_case_11_self_audit_or_reused_evidence_is_not_independent(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_POSITIVA | executor | LOCAL | python -m unittest | . | executar testes | 0 | 0 | 0 | PASS | testes aprovados | N/A | N/A |
| 2 | EVD-001 | AUDIT_REEXECUTION | executor | LOCAL | python -m unittest | . | alegar reexecucao | 0 | 0 | 0 | PASS | EVD reutilizado | EVD-001 | ASSERT_POSITIVA |"""
        body = audit_v2(command_rows=commands, executor="executor", auditor="executor")
        self.assertIn("self-audit-not-independent", self.codes(body))

    def test_case_12_deliberate_cleanup_143_is_valid(self) -> None:
        commands = """| 1 | EVD-001 | PREVIEW_STEP | executor | LOCAL | check readiness | . | validar readiness | 0 | 0 | 0 | PASS | readiness passou | N/A | N/A |
| 2 | EVD-002 | ASSERT_POSITIVA | executor | LOCAL | check deep route | . | validar rota profunda | 0 | 0 | 0 | PASS | assertion passou | N/A | N/A |
| 3 | EVD-003 | CLEANUP | executor | LOCAL | stop preview | . | cleanup deliberado | 0 | 143 | 143 | PASS | DELIBERADO; PROCESSO_AUSENTE | N/A | N/A |
| 4 | EVD-004 | AUDIT_REEXECUTION | auditor-independente | LOCAL | check deep route | . | reexecutar assertion | 0 | 0 | 0 | PASS | reexecucao independente | EVD-002 | ASSERT_POSITIVA |"""
        traces = "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 / EVD-003 / EVD-004 | PROVADO |"
        preview = """| BUILD | EVD-001 | PASS | artefato criado |
| EXECUTAVEL | EVD-001 | PASS | identidade sanitizada |
| PID | EVD-001 | PASS | pid registrado |
| READINESS | EVD-001 | PASS | pronto |
| DEEP_ROUTE | EVD-001 | PASS | rota profunda respondeu |
| ENTRY | EVD-001 | PASS | entry validada |
| ASSET | EVD-001 | PASS | asset validado |
| SHUTDOWN | EVD-001 | PASS | encerramento solicitado |
| CLEANUP | EVD-003 | PASS | PROCESSO_AUSENTE |"""
        checked = self.write(audit_v2(command_rows=commands, trace_rows=traces, preview_rows=preview))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_case_13_unambiguous_v1_remains_valid(self) -> None:
        checked = self.write(audit(
            command_rows="| 1 | EVD-001 | python -m unittest | . | executar testes | 0 | PASS | testes aprovados |",
            trace_rows="| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_case_14_v2_without_preview_allows_generic_cleanup(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_POSITIVA | executor | LOCAL | python -m unittest | . | executar testes | 0 | 0 | 0 | PASS | testes aprovados | N/A | N/A |
| 2 | EVD-002 | CLEANUP | executor | LOCAL | docker compose down | . | limpar banco efemero | 0 | 0 | 0 | PASS | PROCESSO_AUSENTE | N/A | N/A |
| 3 | EVD-003 | AUDIT_REEXECUTION | auditor-independente | LOCAL | python -m unittest | . | reexecutar testes | 0 | 0 | 0 | PASS | reexecucao independente aprovada | EVD-001 | ASSERT_POSITIVA |"""
        traces = "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 / EVD-003 | PROVADO |"
        checked = self.write(audit_v2(
            command_rows=commands,
            trace_rows=traces,
            include_preview=False,
        ))
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_case_15_preview_step_without_lifecycle_is_rejected(self) -> None:
        commands = """| 1 | EVD-001 | PREVIEW_STEP | executor | LOCAL | check readiness | . | validar readiness | 0 | 0 | 0 | PASS | readiness comprovada | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | check readiness | . | reexecutar readiness | 0 | 0 | 0 | PASS | reexecucao independente | EVD-001 | PREVIEW_STEP |"""
        traces = "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 | PROVADO |"
        body = audit_v2(command_rows=commands, trace_rows=traces, include_preview=False)
        self.assertIn("incomplete-preview-lifecycle", self.codes(body))

    def test_case_16_cleanup_143_without_lifecycle_is_rejected(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_POSITIVA | executor | LOCAL | check assertion | . | validar assertion | 0 | 0 | 0 | PASS | assertion comprovada | N/A | N/A |
| 2 | EVD-002 | CLEANUP | executor | LOCAL | stop process | . | cleanup deliberado | 0 | 143 | 143 | PASS | DELIBERADO; PROCESSO_AUSENTE | N/A | N/A |
| 3 | EVD-003 | AUDIT_REEXECUTION | auditor-independente | LOCAL | check assertion | . | reexecutar assertion | 0 | 0 | 0 | PASS | reexecucao independente | EVD-001 | ASSERT_POSITIVA |"""
        traces = "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 / EVD-003 | PROVADO |"
        body = audit_v2(command_rows=commands, trace_rows=traces, include_preview=False)
        self.assertIn("incomplete-preview-lifecycle", self.codes(body))

    def test_case_17_malformed_preview_section_is_rejected(self) -> None:
        body = audit_v2(include_preview=False).replace(
            "## Inventario Documental",
            """## Ciclo Preview

| Etapa | Evidencia | Resultado |
|---|---|---|
| BUILD | EVD-001 | PASS |

## Inventario Documental""",
        )
        self.assertIn("incomplete-preview-lifecycle", self.codes(body))

    def test_case_18_preview_heading_with_closing_hashes_is_rejected_without_lifecycle(self) -> None:
        body = audit_v2(include_preview=False).replace(
            "## Inventario Documental",
            "## Ciclo Preview ##\n\n## Inventario Documental",
        )
        self.assertIn("incomplete-preview-lifecycle", self.codes(body))

    def test_case_19_complete_preview_with_closing_hashes_is_valid(self) -> None:
        body = audit_v2().replace("## Ciclo Preview", "## Ciclo Preview ##")
        checked = self.write(body)
        self.assertTrue(checked.ok, [issue.to_dict() for issue in checked.errors])

    def test_v1_semantically_negative_without_raw_exit_is_rejected(self) -> None:
        body = audit(
            command_rows="| 1 | EVD-001 | rg forbidden bundle | . | negative assertion de ausencia | 0 | PASS | ASSERT_NEGATIVA guard passou |",
            trace_rows="| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 | PROVADO |",
        )
        self.assertIn("negative-assertion-missing-raw-exit", self.codes(body))

    def test_agt_012_v2_pass_requires_concrete_observation(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_POSITIVA | executor | LOCAL | python -m unittest | . | executar testes | 0 | 0 | 0 | PASS |  | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | python -m unittest | . | reexecutar testes | 0 | 0 | 0 | PASS | reexecucao independente | EVD-001 | ASSERT_POSITIVA |"""
        self.assertIn("missing-command-observation", self.codes(audit_v2(command_rows=commands)))

    def test_agt_012_v2_fail_rejects_na_exits(self) -> None:
        commands = """| 1 | EVD-001 | COMANDO | executor | LOCAL | python -m unittest | . | executar testes | N/A | N/A | N/A | FAIL | falha alegada sem exit | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | python -m unittest | . | reexecutar testes | N/A | N/A | N/A | FAIL | falha alegada sem exit | EVD-001 | COMANDO |"""
        trace = "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 | FALHOU |"
        self.assertIn("fail-without-nonzero-exit", self.codes(audit_v2(command_rows=commands, trace_rows=trace)))

    def test_agt_012_preview_readiness_requires_preview_step_evidence(self) -> None:
        preview = """| BUILD | EVD-001 | PASS | artefato criado |
| EXECUTAVEL | EVD-001 | PASS | identidade sanitizada |
| PID | EVD-001 | PASS | pid registrado |
| READINESS | EVD-001 | PASS | readiness alegada por assertion |
| DEEP_ROUTE | EVD-001 | PASS | rota profunda respondeu |
| ENTRY | EVD-001 | PASS | entry validada |
| ASSET | EVD-001 | PASS | asset validado |
| SHUTDOWN | EVD-001 | PASS | encerramento solicitado |
| CLEANUP | EVD-001 | PASS | processo ausente |"""
        self.assertIn("incomplete-preview-lifecycle", self.codes(audit_v2(preview_rows=preview)))

    def test_agt_012_audit_actor_must_match_independent_auditor_metadata(self) -> None:
        body = audit_v2(auditor="outro-auditor")
        self.assertIn("invalid-audit-reexecution", self.codes(body))

    def test_agt_013_each_preview_stage_requires_its_closed_evidence_type(self) -> None:
        preview = """| BUILD | EVD-001 | PASS | assertion nao prova build |
| EXECUTAVEL | EVD-090 | PASS | identidade sanitizada |
| PID | EVD-090 | PASS | pid registrado |
| READINESS | EVD-090 | PASS | pronto |
| DEEP_ROUTE | EVD-090 | PASS | rota profunda respondeu |
| ENTRY | EVD-090 | PASS | entry validada |
| ASSET | EVD-090 | PASS | asset validado |
| SHUTDOWN | EVD-090 | PASS | encerramento solicitado |
| CLEANUP | EVD-091 | PASS | processo ausente |"""
        self.assertIn("incomplete-preview-lifecycle", self.codes(audit_v2(preview_rows=preview)))

    def test_agt_013_cleanup_zero_or_143_requires_process_absent(self) -> None:
        for raw in (0, 143):
            with self.subTest(raw=raw):
                commands = f"""| 1 | EVD-001 | PREVIEW_STEP | executor | LOCAL | check readiness | . | validar readiness | 0 | 0 | 0 | PASS | readiness passou | N/A | N/A |
| 2 | EVD-002 | ASSERT_POSITIVA | executor | LOCAL | check deep route | . | validar assertion | 0 | 0 | 0 | PASS | assertion passou | N/A | N/A |
| 3 | EVD-003 | CLEANUP | executor | LOCAL | stop preview | . | cleanup deliberado | 0 | {raw} | {raw} | PASS | DELIBERADO | N/A | N/A |
| 4 | EVD-004 | AUDIT_REEXECUTION | auditor-independente | LOCAL | check deep route | . | reexecutar assertion | 0 | 0 | 0 | PASS | reexecucao independente | EVD-002 | ASSERT_POSITIVA |"""
                traces = "| REQ-001 | MOD-001 / CON-001 | TASK-001 | TEST-001 | EVD-001 / EVD-002 / EVD-003 / EVD-004 | PROVADO |"
                preview = """| BUILD | EVD-001 | PASS | artefato criado |
| EXECUTAVEL | EVD-001 | PASS | identidade sanitizada |
| PID | EVD-001 | PASS | pid registrado |
| READINESS | EVD-001 | PASS | pronto |
| DEEP_ROUTE | EVD-001 | PASS | rota profunda respondeu |
| ENTRY | EVD-001 | PASS | entry validada |
| ASSET | EVD-001 | PASS | asset validado |
| SHUTDOWN | EVD-001 | PASS | encerramento solicitado |
| CLEANUP | EVD-003 | PASS | processo ausente alegado sem marcador |"""
                body = audit_v2(command_rows=commands, trace_rows=traces, preview_rows=preview)
                self.assertIn("invalid-deliberate-cleanup", self.codes(body))

    def test_agt_016_runtime_preflight_table_cannot_be_empty(self) -> None:
        body = audit_v2().replace(
            "| Node | Windows | PowerShell | 24.0.0 | 24.0.0 | node.exe | toolchain-node-priority-1 | pnpm-10 | COMPATIVEL |",
            "",
        )
        self.assertIn("invalid-preflight-schema", self.codes(body))

    def test_agt_016_environment_preflight_table_cannot_be_empty(self) -> None:
        body = audit_v2().replace(
            "| VITE_API_URL | manifest | build | PRESENTE | ANTES_BUILD |",
            "",
        )
        self.assertIn("invalid-preflight-schema", self.codes(body))

    def test_agt_016_runtime_preflight_requires_every_field_concrete(self) -> None:
        preflight = "| Node |  |  |  |  |  |  |  | COMPATIVEL |"
        self.assertIn("invalid-preflight-schema", self.codes(audit_v2(preflight_rows=preflight)))

    def test_agt_016_environment_preflight_requires_every_field_concrete(self) -> None:
        envs = "| VITE_API_URL |  | build | PRESENTE | ANTES_BUILD |"
        self.assertIn("invalid-preflight-schema", self.codes(audit_v2(env_rows=envs)))

    def test_agt_016_duplicate_document_path_with_conflicting_classes_is_rejected(self) -> None:
        inventory = """| AGENTS.md | VIGENTE | LOCAL_RULE | PRESERVAR | lista inicial |
| ADR-0001.md | CONGELADO | FROZEN_ADR_CONTRACT | PRESERVAR | referencia cruzada |
| SPEC.md | VIGENTE | ACTIVE_SPEC | RECONCILIAR | lista inicial |
| CLI_AUDIT.md | DERIVADO | EXECUTABLE_EVIDENCE | ATUALIZAR | evidencia executavel |
| TEMPLATE.md | DERIVADO | GENERIC_TEMPLATE | PRESERVAR | lista inicial |
| STATUS.md | HISTORICO | LOCAL_RULE | PRESERVAR | referencia cruzada |
| STATUS.md | VIGENTE | LOCAL_RULE | ATUALIZAR | lista inicial |
| README.md | VIGENTE | LOCAL_RULE | PRESERVAR | descoberta por arquivos |"""
        self.assertIn("duplicate-document-inventory", self.codes(audit_v2(inventory_rows=inventory)))


if __name__ == "__main__":
    unittest.main()
