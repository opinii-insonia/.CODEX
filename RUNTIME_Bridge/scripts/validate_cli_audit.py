#!/usr/bin/env python3
"""Validate a CLI Audit Harness Markdown artifact and its evidence semantics."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from validate_arsenal import _mask_nonsemantic_markdown
from validate_multi_agent import (
    Issue,
    Table,
    _column,
    _concrete,
    _duplicate_metadata_labels,
    _find_table,
    _metadata,
    _plain,
    _section,
    _tables,
)


RESULTS = {"PASS", "FAIL", "LACUNA", "SKIP_JUSTIFICADO"}
VERDICTS = {"APROVADO", "APROVADO_COM_RESSALVAS", "QUESTIONAR", "REPROVADO"}
EVIDENCE_TYPES = {
    "COMANDO",
    "ASSERT_POSITIVA",
    "ASSERT_NEGATIVA",
    "AUDIT_REEXECUTION",
    "PREVIEW_STEP",
    "CLEANUP",
}
HORIZONS = {"LOCAL": 1, "CI": 2, "STAGING": 3, "PRODUCTION": 4}
TDD_RED_CLASSES = {
    "PRESENCIADA",
    "REGISTRADA_CONTEMPORANEAMENTE",
    "PLAUSIVEL_RETROSPECTIVA",
    "NAO_PROVADA",
}
DOCUMENT_CLASSES = {"VIGENTE", "HISTORICO", "DERIVADO", "CONGELADO"}
DOCUMENT_AUTHORITIES = {
    "LOCAL_RULE": 1,
    "FROZEN_ADR_CONTRACT": 2,
    "ACTIVE_SPEC": 3,
    "EXECUTABLE_EVIDENCE": 4,
    "GENERIC_TEMPLATE": 5,
}
MAX_AUDIT_BYTES = 1_048_576
MAX_AUDIT_LINES = 5_000
MAX_AUDIT_TABLES = 64
MAX_TABLE_ROWS = 512
MAX_CELL_CHARS = 4_096
# GAP-731: tres digitos davam 900 identificadores, e o Opinii+ chegou a 14 livres
# em 2026-08-14. Passa a aceitar TRES OU QUATRO, e nao quatro no lugar de tres:
# trocar a largura invalidaria de uma vez todo artefato ja publicado, que e o
# oposto do que se quer de um validador de evidencia historica.
ASCII_EVIDENCE_RE = re.compile(r"EVD-[0-9]{3,4}")
UNSAFE_CODEPOINTS = {
    0x061C,
    0x200E,
    0x200F,
    0x202A,
    0x202B,
    0x202C,
    0x202D,
    0x202E,
    0x2066,
    0x2067,
    0x2068,
    0x2069,
}


@dataclass
class ValidationResult:
    path: Path
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    commands: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, code: str, message: str, line: int | None = None) -> None:
        self.errors.append(Issue(code, str(self.path), message, line))

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "path": str(self.path),
            "commands": self.commands,
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
        }


@dataclass(frozen=True)
class CommandEvidence:
    evidence: str
    command: str
    cwd: str
    objective: str
    exit_code: str
    status: str
    observation: str
    line: int
    evidence_type: str = "COMANDO"
    actor: str = ""
    horizon: str = ""
    guard_exit: str = ""
    raw_exit: str = ""
    expected_raw_exit: str = ""
    reexecutes_evidence: str = ""
    reexecutes_type: str = ""


@dataclass(frozen=True)
class StructuredGap:
    gap_id: str
    description: str
    blocking: bool
    action: str
    owner: str
    deadline: str
    line: int


def _semantic_file(path: Path, result: ValidationResult) -> str:
    try:
        if path.is_symlink() or not path.is_file():
            raise OSError("not a regular file")
        identity_before = (path.stat().st_dev, path.stat().st_ino, path.stat().st_size)
        if identity_before[2] > MAX_AUDIT_BYTES:
            result.error("audit-file-too-large", "Audit exceeds the byte limit.")
            return ""
        raw = path.read_bytes()
        identity_after = (path.stat().st_dev, path.stat().st_ino, path.stat().st_size)
        if identity_before != identity_after or path.is_symlink():
            result.error("audit-file-changed-during-read", "Audit identity changed during safe read.")
            return ""
        if len(raw) > MAX_AUDIT_BYTES:
            result.error("audit-file-too-large", "Audit exceeds the byte limit.")
            return ""
        text = raw.decode("utf-8-sig")
        if len(text.splitlines()) > MAX_AUDIT_LINES:
            result.error("audit-file-too-many-lines", "Audit exceeds the line limit.")
            return ""
        if any(
            (ord(char) < 32 and char not in "\n\r\t")
            or 0x7F <= ord(char) <= 0x9F
            or ord(char) in UNSAFE_CODEPOINTS
            for char in text
        ):
            result.error("unsafe-control-character", "Audit contains a prohibited control character.")
            return ""
        semantic = _mask_nonsemantic_markdown(text)
        tables = _tables(semantic)
        if len(tables) > MAX_AUDIT_TABLES:
            result.error("audit-too-many-tables", "Audit exceeds the table limit.")
            return ""
        for table in tables:
            if len(table.rows) > MAX_TABLE_ROWS:
                result.error("audit-table-too-large", "Audit table exceeds the row limit.", table.line)
                return ""
            if any(len(cell) > MAX_CELL_CHARS for cell in table.headers) or any(
                len(cell) > MAX_CELL_CHARS for row in table.rows for cell in row
            ):
                result.error("audit-cell-too-large", "Audit contains a cell above the safe limit.", table.line)
                return ""
        return semantic
    except (OSError, UnicodeError):
        result.error("unreadable-audit", "Cannot safely read CLI audit as a regular UTF-8 file.")
        return ""


def _actual_bullets(section: str) -> list[str]:
    items = []
    for match in re.finditer(r"(?m)^\s{0,3}-\s+(.+?)\s*$", section):
        value = _plain(match.group(1))
        if value.casefold().startswith(("n/a", "nenhuma", "nenhum", "none")):
            continue
        if _concrete(value):
            items.append(value)
    return items


def _parse_commands(text: str, result: ValidationResult) -> dict[str, CommandEvidence]:
    table = _find_table(text, "evidencia", "comando", "cwd", "objetivo", "exit code", "resultado", "observacao")
    commands: dict[str, CommandEvidence] = {}
    if table is None:
        result.error("missing-command-table", "Commands table with P1 evidence columns is required.")
        return commands
    columns = {
        "evidence": _column(table, "Evidencia"),
        "command": _column(table, "Comando"),
        "cwd": _column(table, "CWD"),
        "objective": _column(table, "Objetivo"),
        "exit": _column(table, "Exit code"),
        "status": _column(table, "Resultado"),
        "observation": _column(table, "Observacao", "prova substituta"),
    }
    if any(index is None for index in columns.values()):
        result.error("invalid-command-columns", "Commands table lacks a required P1 column.", table.line)
        return commands
    for line, row in enumerate(table.rows, table.line + 2):
        values = {key: row[index] for key, index in columns.items() if index is not None}
        evidence = _plain(values["evidence"])
        if not evidence.isascii() or not ASCII_EVIDENCE_RE.fullmatch(evidence):
            result.error("invalid-evidence-id", "Command evidence uses an invalid ASCII EVD-NNN ID.", line)
            continue
        if evidence in commands:
            result.error("duplicate-evidence-id", f"Duplicate evidence ID {evidence}.", line)
            continue
        status = _plain(values["status"]).upper()
        if status not in RESULTS:
            result.error("invalid-command-status", f"{evidence} has invalid result {status!r}.", line)
        for field_name in ("command", "cwd", "objective"):
            if not _concrete(values[field_name]):
                result.error("incomplete-command-evidence", f"{evidence} has missing {field_name}.", line)
        exit_value = _plain(values["exit"])
        numeric_exit = int(exit_value) if re.fullmatch(r"-?\d+", exit_value) else None
        if status == "PASS" and numeric_exit != 0:
            result.error("pass-with-nonzero-exit", f"{evidence} is PASS but exit code is not 0.", line)
        if status == "FAIL" and (numeric_exit is None or numeric_exit == 0):
            result.error("fail-without-nonzero-exit", f"{evidence} is FAIL but lacks a nonzero exit code.", line)
        if status in {"LACUNA", "SKIP_JUSTIFICADO"}:
            if numeric_exit is not None or not _concrete(values["observation"]):
                result.error("unjustified-nonexecution", f"{evidence} {status} requires nonnumeric N/A exit and concrete justification/proof substitute.", line)
        elif not _concrete(values["observation"], allow_na=True):
            result.error("missing-command-observation", f"{evidence} requires a result summary.", line)
        negative_marker = " ".join(
            _plain(values[field_name]) for field_name in ("objective", "observation")
        )
        if re.search(r"\b(?:ASSERT_NEGATIVA|negative assertion)\b", negative_marker, re.I):
            result.error(
                "negative-assertion-missing-raw-exit",
                "A v1 negative assertion is ambiguous without raw and expected raw exits.",
                line,
            )
        commands[evidence] = CommandEvidence(
            evidence,
            values["command"],
            values["cwd"],
            values["objective"],
            exit_value,
            status,
            values["observation"],
            line,
        )
    result.commands = len(commands)
    if not commands:
        result.error("empty-command-table", "At least one concrete command evidence row is required.")
    return commands


def _ascii_token(value: str, allowed: set[str]) -> str | None:
    clean = _plain(value)
    if not clean.isascii() or clean not in allowed:
        return None
    return clean


def _numeric_exit(value: str) -> int | None:
    clean = _plain(value)
    return int(clean) if re.fullmatch(r"-?[0-9]+", clean) else None


def _parse_commands_v2(text: str, result: ValidationResult) -> dict[str, CommandEvidence]:
    table = _find_table(
        text,
        "evidencia",
        "tipo",
        "ator/papel",
        "horizonte",
        "guard exit",
        "raw exit",
        "expected raw exit",
        "resultado",
        "reexecuta evidencia",
        "reexecuta tipo",
    )
    commands: dict[str, CommandEvidence] = {}
    if table is None:
        result.error("missing-command-table", "Harness v2 command evidence table is required.")
        return commands
    expected_headers = (
        "#",
        "Evidencia",
        "Tipo",
        "Ator/papel",
        "Horizonte",
        "Comando",
        "CWD",
        "Objetivo",
        "Guard exit",
        "Raw exit",
        "Expected raw exit",
        "Resultado",
        "Observacao/prova substituta",
        "Reexecuta evidencia",
        "Reexecuta tipo",
    )
    actual_headers = tuple(_plain(header).casefold() for header in table.headers)
    if actual_headers != tuple(header.casefold() for header in expected_headers):
        result.error("invalid-command-columns", "Harness v2 command table has an invalid closed schema.", table.line)
        return commands
    columns = {
        "evidence": _column(table, "Evidencia"),
        "type": _column(table, "Tipo"),
        "actor": _column(table, "Ator/papel"),
        "horizon": _column(table, "Horizonte"),
        "command": _column(table, "Comando"),
        "cwd": _column(table, "CWD"),
        "objective": _column(table, "Objetivo"),
        "guard": _column(table, "Guard exit"),
        "raw": _column(table, "Raw exit"),
        "expected": _column(table, "Expected raw exit"),
        "status": _column(table, "Resultado"),
        "observation": _column(table, "Observacao", "prova substituta"),
        "reexecutes_evidence": _column(table, "Reexecuta evidencia"),
        "reexecutes_type": _column(table, "Reexecuta tipo"),
    }
    if any(index is None for index in columns.values()):
        result.error("invalid-command-columns", "Harness v2 command table has an invalid closed schema.", table.line)
        return commands

    for line, row in enumerate(table.rows, table.line + 2):
        values = {key: row[index] for key, index in columns.items() if index is not None}
        evidence = _plain(values["evidence"])
        if not evidence.isascii() or not ASCII_EVIDENCE_RE.fullmatch(evidence):
            result.error("invalid-evidence-id", "Command evidence uses an invalid ASCII EVD-NNN ID.", line)
            continue
        evidence_type = _ascii_token(values["type"], EVIDENCE_TYPES)
        if evidence_type is None:
            result.error("invalid-evidence-type", "Command evidence uses an invalid closed evidence type.", line)
            continue
        horizon = _ascii_token(values["horizon"], set(HORIZONS))
        if horizon is None:
            result.error("invalid-evidence-horizon", "Command evidence uses an invalid closed horizon.", line)
            continue
        if evidence in commands:
            result.error("duplicate-evidence-id", "Command evidence ID is duplicated.", line)
            continue
        status = _ascii_token(_plain(values["status"]).upper(), RESULTS)
        if status is None:
            result.error("invalid-command-status", "Command evidence uses an invalid closed result.", line)
            status = ""
        for field_name in ("actor", "command", "cwd", "objective"):
            if not _concrete(values[field_name]):
                result.error("incomplete-command-evidence", f"Command evidence has missing {field_name}.", line)
        guard = _numeric_exit(values["guard"])
        raw = _numeric_exit(values["raw"])
        expected = _numeric_exit(values["expected"])
        effective_type = evidence_type
        if evidence_type == "AUDIT_REEXECUTION":
            declared_reexecution_type = _ascii_token(values["reexecutes_type"], EVIDENCE_TYPES)
            if declared_reexecution_type not in {None, "AUDIT_REEXECUTION"}:
                effective_type = declared_reexecution_type

        if status == "PASS":
            if not _concrete(values["observation"]):
                result.error("missing-command-observation", "PASS evidence requires a concrete observation.", line)
            if guard != 0:
                result.error("guard-exit-mismatch", "PASS evidence requires guard_exit 0.", line)
            if raw is None:
                if effective_type == "ASSERT_NEGATIVA":
                    result.error(
                        "negative-assertion-missing-raw-exit",
                        "Negative assertion requires a raw exit.",
                        line,
                    )
                result.error("pass-based-only-on-guard", "PASS cannot be based only on a guard exit.", line)
            if effective_type != "CLEANUP" and raw is not None and raw >= 2:
                result.error("operational-raw-exit", "Raw exit indicates an operational error.", line)
            if effective_type == "ASSERT_NEGATIVA":
                if expected != 1 or raw is not None and raw != 1:
                    result.error("raw-exit-mismatch", "Negative assertion requires raw=expected=1.", line)
            elif effective_type == "CLEANUP":
                valid_cleanup_exit = raw == expected == 0 or raw == expected == 143
                intentional = "DELIBERADO" in _plain(values["observation"]).upper()
                process_absent = "PROCESSO_AUSENTE" in _plain(values["observation"]).upper()
                if not valid_cleanup_exit or not process_absent or raw == 143 and not intentional:
                    result.error("invalid-deliberate-cleanup", "Cleanup exit is not isolated and deliberate.", line)
            elif raw != 0 or expected != 0:
                result.error("raw-exit-mismatch", "Positive evidence requires raw=expected=0.", line)
        elif status == "FAIL":
            if any(value is None for value in (guard, raw, expected)) or guard == 0 and raw == expected:
                result.error("fail-without-nonzero-exit", "FAIL evidence lacks complete observable exits.", line)
        elif status in {"LACUNA", "SKIP_JUSTIFICADO"}:
            if any(value is not None for value in (guard, raw, expected)) or not _concrete(values["observation"]):
                result.error("unjustified-nonexecution", "Nonexecution needs N/A exits and a concrete reason.", line)

        commands[evidence] = CommandEvidence(
            evidence=evidence,
            command=values["command"],
            cwd=values["cwd"],
            objective=values["objective"],
            exit_code=values["guard"],
            status=status,
            observation=values["observation"],
            line=line,
            evidence_type=evidence_type,
            actor=_plain(values["actor"]),
            horizon=horizon,
            guard_exit=_plain(values["guard"]),
            raw_exit=_plain(values["raw"]),
            expected_raw_exit=_plain(values["expected"]),
            reexecutes_evidence=_plain(values["reexecutes_evidence"]),
            reexecutes_type=_plain(values["reexecutes_type"]),
        )

    for evidence in commands.values():
        if evidence.evidence_type != "AUDIT_REEXECUTION":
            continue
        original = commands.get(evidence.reexecutes_evidence)
        reexecutes_type = _ascii_token(evidence.reexecutes_type, EVIDENCE_TYPES)
        if (
            original is None
            or original.evidence_type == "AUDIT_REEXECUTION"
            or reexecutes_type != original.evidence_type
            or evidence.actor.casefold() == original.actor.casefold()
            or evidence.evidence == evidence.reexecutes_evidence
        ):
            result.error("invalid-audit-reexecution", "Audit reexecution lacks valid independent provenance.", evidence.line)
            continue
        if (
            evidence.guard_exit != original.guard_exit
            or evidence.raw_exit != original.raw_exit
            or evidence.expected_raw_exit != original.expected_raw_exit
        ):
            result.error("invalid-audit-reexecution", "Audit reexecution exits do not reproduce the source evidence.", evidence.line)

    if commands and not any(item.evidence_type == "AUDIT_REEXECUTION" for item in commands.values()):
        result.error("invalid-audit-reexecution", "Harness v2 requires a distinct AUDIT_REEXECUTION evidence.")
    result.commands = len(commands)
    if not commands:
        result.error("empty-command-table", "At least one concrete v2 command evidence row is required.")
    return commands


def _validate_traceability(
    text: str,
    commands: dict[str, CommandEvidence],
    declared_requirements: set[str],
    result: ValidationResult,
) -> None:
    table = _find_table(text, "requisito", "modulo/contrato", "task", "teste/gate", "evidencia", "resultado")
    if table is None:
        result.error("missing-traceability", "Traceability table is required.")
        return
    evidence_col = _column(table, "Evidencia")
    outcome_col = _column(table, "Resultado")
    requirement_col = _column(table, "Requisito")
    module_col = _column(table, "Modulo/contrato")
    task_col = _column(table, "Task")
    test_col = _column(table, "Teste/gate")
    seen: set[str] = set()
    seen_requirements: set[str] = set()
    if None in {evidence_col, outcome_col, requirement_col, module_col, task_col, test_col}:
        result.error("invalid-traceability-columns", "Traceability table is incomplete.", table.line)
        return
    for line, row in enumerate(table.rows, table.line + 2):
        requirement = _plain(row[requirement_col])  # type: ignore[index]
        requirement_ids = set(re.findall(r"\b(?:REQ|AC|NFR)-[0-9]{3}\b", requirement))
        seen_requirements.update(requirement_ids & declared_requirements)
        # REUSA a constante em vez de repetir o padrao. Ate o `GAP-731` este
        # literal era uma SEGUNDA copia da largura do identificador, e a largura
        # e a mesma verdade: trocar so uma faria ID novo passar na tabela de
        # comandos e sumir da rastreabilidade, sem erro nenhum.
        evidence_ids = set(ASCII_EVIDENCE_RE.findall(row[evidence_col]))  # type: ignore[index]
        outcome = _plain(row[outcome_col]).upper()  # type: ignore[index]
        if not requirement_ids:
            result.error("invalid-traceability-requirement", f"Traceability row lacks a requirement ID: {requirement!r}.", line)
        if not re.search(r"\b(?:MOD|CON|EVT)-[0-9]{3}\b", row[module_col]):  # type: ignore[index]
            result.error("invalid-traceability-module", "Traceability row lacks MOD/CON/EVT linkage.", line)
        if not re.search(r"\bTASK-[0-9]{3}\b", row[task_col]):  # type: ignore[index]
            result.error("invalid-traceability-task", "Traceability row lacks TASK linkage.", line)
        if not re.search(r"\b(?:TEST|FIT)-[0-9]{3}\b", row[test_col]):  # type: ignore[index]
            result.error("invalid-traceability-test", "Traceability row lacks TEST/FIT linkage.", line)
        if not evidence_ids:
            result.error("traceability-without-evidence", "Traceability row has no EVD ID.", line)
        for evidence in evidence_ids:
            seen.add(evidence)
            if evidence not in commands:
                result.error("unknown-traceability-evidence", f"Traceability references unknown {evidence}.", line)
                continue
            status = commands[evidence].status
            compatible = {
                "PROVADO": {"PASS"},
                "FALHOU": {"FAIL"},
                "LACUNA": {"LACUNA"},
            }
            if outcome in compatible and status not in compatible[outcome]:
                result.error("traceability-result-mismatch", f"{evidence} status {status} cannot support {outcome}.", line)
            elif outcome.startswith("N/A"):
                if not re.search(r"(?:porque|pois|:|-).+", outcome, re.I):
                    result.error("unjustified-traceability-na", "Traceability N/A requires a reason.", line)
            elif outcome not in compatible:
                result.error("invalid-traceability-result", f"Invalid traceability result {outcome!r}.", line)
    for evidence, command in commands.items():
        if command.status in {"PASS", "FAIL", "LACUNA"} and evidence not in seen:
            result.error("unmapped-command-evidence", f"{evidence} is not mapped in traceability.", command.line)
    for missing in sorted(declared_requirements - seen_requirements):
        result.error("unmapped-declared-requirement", f"Declared context requirement {missing} is absent from traceability.")


def _parse_structured_gaps(text: str, result: ValidationResult) -> list[StructuredGap]:
    table = _find_table(text, "id", "lacuna", "bloqueante", "acao", "responsavel", "prazo/criterio")
    if table is None:
        return []
    columns = {
        "id": _column(table, "ID"),
        "description": _column(table, "Lacuna"),
        "blocking": _column(table, "Bloqueante?", "Bloqueante"),
        "action": _column(table, "Acao"),
        "owner": _column(table, "Responsavel"),
        "deadline": _column(table, "Prazo/criterio"),
    }
    if any(index is None for index in columns.values()):
        result.error("invalid-gap-columns", "Structured gaps table is incomplete.", table.line)
        return []
    gaps: list[StructuredGap] = []
    seen: set[str] = set()
    for line, row in enumerate(table.rows, table.line + 2):
        values = {key: row[index] for key, index in columns.items() if index is not None}
        gap_id = _plain(values["id"])
        if not gap_id.isascii() or not re.fullmatch(r"GAP-[0-9]{3}", gap_id):
            result.error("invalid-gap-id", f"Structured gap ID {gap_id!r} must use GAP-NNN.", line)
            continue
        if gap_id in seen:
            result.error("duplicate-gap-id", f"Structured gap {gap_id} is duplicated.", line)
            continue
        seen.add(gap_id)
        blocking_value = _plain(values["blocking"]).upper()
        if blocking_value not in {"SIM", "NAO"}:
            result.error("invalid-gap-blocking", f"{gap_id} Bloqueante? must be SIM or NAO.", line)
        for field_name in ("description", "action", "owner", "deadline"):
            if not _concrete(values[field_name]):
                result.error("incomplete-structured-gap", f"{gap_id} has missing {field_name}.", line)
        gaps.append(
            StructuredGap(
                gap_id,
                values["description"],
                blocking_value == "SIM",
                values["action"],
                values["owner"],
                values["deadline"],
                line,
            )
        )
    return gaps


def _justified_na(value: str) -> bool:
    return bool(re.match(r"^(?:n/a|na)(?:\s*[-:]\s*).+", _plain(value), re.I))


def _validate_cycle_close(meta: dict[str, str], result: ValidationResult) -> list[str]:
    general_key = "status geral atualizado em status.md"
    environments_key = "status por ambiente atualizado em status.md"
    detail_keys = (
        "ambientes sem validacao e motivo",
        "migrations do ciclo",
        "diretorio canonico de migrations confirmado",
        "lacunas de replicacao do banco",
    )
    for key in (general_key, environments_key):
        value = _plain(meta.get(key, ""))
        if value.upper() == "SIM" or _justified_na(value):
            continue
        result.error(
            "incomplete-cycle-close",
            f"Cycle close field {key!r} must be SIM or justified N/A.",
        )
    for key in detail_keys:
        value = meta.get(key, "")
        if not (_concrete(value) or _justified_na(value)):
            result.error("incomplete-cycle-close", f"Cycle close field {key!r} is missing or placeholder.")

    migrations = meta.get("migrations do ciclo", "")
    migration_directory = meta.get("diretorio canonico de migrations confirmado", "")
    if _concrete(migrations) and not _justified_na(migrations) and _justified_na(migration_directory):
        result.error("missing-canonical-migration-directory", "A cycle with migrations requires a concrete canonical migration directory.")

    cycle_gaps: list[str] = []
    unvalidated = meta.get("ambientes sem validacao e motivo", "")
    replication = meta.get("lacunas de replicacao do banco", "")
    if _concrete(unvalidated) and not _justified_na(unvalidated):
        cycle_gaps.append(unvalidated)
    if _concrete(replication) and not _justified_na(replication):
        cycle_gaps.append(replication)
    return cycle_gaps


def _closed_table_schema(table: Table, expected: tuple[str, ...]) -> bool:
    actual = tuple(_plain(header).casefold() for header in table.headers)
    return actual == tuple(header.casefold() for header in expected)


def _validate_preflight_v2(text: str, commands: dict[str, CommandEvidence], result: ValidationResult) -> None:
    table = _find_table(
        text,
        "runtime",
        "os",
        "shell",
        "pin",
        "efetivo",
        "executavel sanitizado",
        "path origem/prioridade",
        "package manager",
        "drift status",
    )
    expected = (
        "Runtime",
        "OS",
        "Shell",
        "Pin",
        "Efetivo",
        "Executavel sanitizado",
        "PATH origem/prioridade",
        "Package manager",
        "Drift status",
    )
    if table is None or not _closed_table_schema(table, expected) or not table.rows:
        result.error("invalid-preflight-schema", "Harness v2 requires the closed preflight runtime schema.")
        return
    pin_col = _column(table, "Pin")
    effective_col = _column(table, "Efetivo")
    executable_col = _column(table, "Executavel sanitizado")
    path_col = _column(table, "PATH origem/prioridade")
    drift_col = _column(table, "Drift status")
    for line, row in enumerate(table.rows, table.line + 2):
        if any(not _concrete(cell) for cell in row):
            result.error("invalid-preflight-schema", "Preflight runtime row requires every field to be concrete.", line)
            continue
        pin = _plain(row[pin_col])  # type: ignore[index]
        effective = _plain(row[effective_col])  # type: ignore[index]
        executable = _plain(row[executable_col])  # type: ignore[index]
        path_origin = _plain(row[path_col])  # type: ignore[index]
        drift = _plain(row[drift_col]).upper()  # type: ignore[index]
        if any(separator in executable or separator in path_origin for separator in ("\\", "/", ":", ";")):
            result.error("invalid-preflight-schema", "Preflight executable and PATH origin must be sanitized.", line)
        if any(re.search(r"(?:[a-z]+://|(?:token|secret|password|api[_-]?key)\s*=)", cell, re.I) for cell in row):
            result.error("invalid-preflight-schema", "Preflight contains a prohibited raw value.", line)
        if drift not in {"COMPATIVEL", "DRIFT"}:
            result.error("invalid-preflight-schema", "Preflight drift status is not a closed value.", line)
        if (pin != effective or drift == "DRIFT") and any(command.status == "PASS" for command in commands.values()):
            result.error("runtime-drift-counted-as-proof", "Runtime drift cannot support PASS evidence.", line)

    env_table = _find_table(text, "nome", "fonte", "escopo", "status", "disponibilidade")
    env_expected = ("Nome", "Fonte", "Escopo", "Status", "Disponibilidade")
    if env_table is None or not _closed_table_schema(env_table, env_expected) or not env_table.rows:
        result.error("invalid-preflight-schema", "Environment inventory must use the closed name/source/scope/status schema.")
        return
    scope_col = _column(env_table, "Escopo")
    availability_col = _column(env_table, "Disponibilidade")
    for line, row in enumerate(env_table.rows, env_table.line + 2):
        if any(not _concrete(cell) for cell in row):
            result.error("invalid-preflight-schema", "Environment inventory row requires every field to be concrete.", line)
            continue
        scope = _plain(row[scope_col]).upper()  # type: ignore[index]
        availability = _plain(row[availability_col]).upper()  # type: ignore[index]
        if any(re.search(r"(?:[a-z]+://|(?:token|secret|password|api[_-]?key)\s*=)", cell, re.I) for cell in row):
            result.error("invalid-preflight-schema", "Environment inventory contains a prohibited raw value.", line)
        if scope == "BUILD" and availability != "ANTES_BUILD":
            result.error("build-time-env-late", "Build-time environment was recorded only after the build.", line)


def _validate_horizons_v2(meta: dict[str, str], commands: dict[str, CommandEvidence], result: ValidationResult) -> None:
    evidence_horizon = _ascii_token(_plain(meta.get("horizonte da evidencia", "")).upper(), set(HORIZONS))
    claim_horizon = _ascii_token(_plain(meta.get("horizonte alegado", "")).upper(), set(HORIZONS))
    if evidence_horizon is None or claim_horizon is None:
        result.error("invalid-evidence-horizon", "Harness v2 requires closed evidence and claim horizons.")
        return
    max_proven = min(
        [HORIZONS[evidence_horizon]]
        + [HORIZONS[command.horizon] for command in commands.values() if command.horizon in HORIZONS]
    )
    if HORIZONS[claim_horizon] > max_proven:
        result.error("horizon-overclaim", "Claim horizon exceeds the demonstrated evidence horizon.")


def _validate_preview_v2(text: str, commands: dict[str, CommandEvidence], result: ValidationResult) -> None:
    preview_heading = re.search(
        r"(?im)^[ \t]{0,3}#{2,6}[ \t]+Ciclo Preview(?:[ \t]+#+)?[ \t]*\r?$",
        text,
    )
    preview_scope = text
    if preview_heading is not None:
        remainder = text[preview_heading.end():]
        next_heading = re.search(r"(?m)^[ \t]{0,3}#{1,6}[ \t]+", remainder)
        preview_scope = remainder[:next_heading.start() if next_heading else None].strip()
    table = _find_table(preview_scope, "etapa", "evidencia", "resultado", "detalhe")
    has_preview_step = any(item.evidence_type == "PREVIEW_STEP" for item in commands.values())
    has_deliberate_process_cleanup = any(
        item.evidence_type == "CLEANUP" and _numeric_exit(item.raw_exit) == 143
        for item in commands.values()
    )
    if not (preview_heading is not None or table is not None or has_preview_step or has_deliberate_process_cleanup):
        return
    if table is None:
        result.error("incomplete-preview-lifecycle", "Harness v2 requires a preview lifecycle table.")
        return
    columns = {
        "step": _column(table, "Etapa"),
        "evidence": _column(table, "Evidencia"),
        "status": _column(table, "Resultado"),
        "detail": _column(table, "Detalhe"),
    }
    required = {"BUILD", "EXECUTAVEL", "PID", "READINESS", "DEEP_ROUTE", "ENTRY", "ASSET", "SHUTDOWN", "CLEANUP"}
    seen: set[str] = set()
    readiness_evidence: set[str] = set()
    for line, row in enumerate(table.rows, table.line + 2):
        step = _plain(row[columns["step"]]).upper()  # type: ignore[index]
        evidence = _plain(row[columns["evidence"]])  # type: ignore[index]
        status = _plain(row[columns["status"]]).upper()  # type: ignore[index]
        detail = _plain(row[columns["detail"]])  # type: ignore[index]
        seen.add(step)
        if step not in required or status != "PASS" or evidence not in commands or not _concrete(detail):
            result.error("incomplete-preview-lifecycle", "Preview lifecycle contains an invalid or unproven step.", line)
        else:
            expected_type = "CLEANUP" if step == "CLEANUP" else "PREVIEW_STEP"
            if commands[evidence].evidence_type != expected_type:
                result.error("incomplete-preview-lifecycle", "Preview stage uses the wrong closed evidence type.", line)
            elif step == "READINESS":
                readiness_evidence.add(evidence)
    if seen != required:
        result.error("incomplete-preview-lifecycle", "Preview lifecycle is missing one or more required steps.")

    cleanup_items = [item for item in commands.values() if item.evidence_type == "CLEANUP" and item.status == "PASS"]
    for cleanup in cleanup_items:
        raw = _numeric_exit(cleanup.raw_exit)
        if raw == 143:
            earlier = [item for item in commands.values() if item.line < cleanup.line]
            readiness_passed = any(
                item.evidence in readiness_evidence
                and item.evidence_type == "PREVIEW_STEP"
                and item.status == "PASS"
                for item in earlier
            )
            assertion_passed = any(item.evidence_type.startswith("ASSERT_") and item.status == "PASS" for item in earlier)
            if not (readiness_passed and assertion_passed):
                result.error("invalid-deliberate-cleanup", "Cleanup 143 requires prior readiness and assertion evidence.", cleanup.line)


def _validate_tdd_v2(meta: dict[str, str], result: ValidationResult) -> None:
    red = _ascii_token(_plain(meta.get("tdd red", "")).upper(), TDD_RED_CLASSES)
    chronology = _plain(meta.get("cronologia tdd alegada", "")).upper()
    if red is None or chronology not in {"PROVADA", "NAO_PROVADA"}:
        result.error("unproven-tdd-chronology", "Harness v2 TDD chronology fields are incomplete.")
        return
    if chronology == "PROVADA" and red not in {"PRESENCIADA", "REGISTRADA_CONTEMPORANEAMENTE"}:
        result.error("unproven-tdd-chronology", "Retrospective TDD evidence cannot prove chronology.")
    if not _concrete(meta.get("commit intermediario ausente", "")):
        result.error("unproven-tdd-chronology", "Intermediate commit presence or absence must be declared.")


def _validate_independent_audit_v2(
    meta: dict[str, str], commands: dict[str, CommandEvidence], result: ValidationResult
) -> None:
    fields = (
        "executor",
        "auditor independente",
        "commit funcional",
        "commits documentais",
        "arvore no inicio",
        "arvore no fim",
        "divergencias da auditoria",
    )
    for field_name in fields:
        if not _concrete(meta.get(field_name, ""), allow_na=field_name in {"commits documentais", "divergencias da auditoria"}):
            result.error("invalid-audit-reexecution", f"Independent audit field {field_name!r} is missing.")
    executor = _plain(meta.get("executor", ""))
    auditor = _plain(meta.get("auditor independente", ""))
    if executor and executor.casefold() == auditor.casefold():
        result.error("self-audit-not-independent", "Executor and independent auditor must be distinct.")
    for command in commands.values():
        if command.evidence_type != "AUDIT_REEXECUTION":
            continue
        if command.actor.casefold() in {"", executor.casefold()}:
            result.error("self-audit-not-independent", "Audit reexecution actor is not independent.", command.line)
        if command.actor.casefold() != auditor.casefold():
            result.error("invalid-audit-reexecution", "Audit reexecution actor does not match the declared auditor.", command.line)


def _validate_document_governance_v2(text: str, meta: dict[str, str], result: ValidationResult) -> None:
    inventory = _find_table(text, "documento", "classificacao", "autoridade", "acao", "descoberto por")
    expected = ("Documento", "Classificacao", "Autoridade", "Acao", "Descoberto por")
    if inventory is None or not _closed_table_schema(inventory, expected):
        result.error("incomplete-document-inventory", "Harness v2 requires the reconciled documentation inventory.")
        return
    columns = {
        "document": _column(inventory, "Documento"),
        "classification": _column(inventory, "Classificacao"),
        "authority": _column(inventory, "Autoridade"),
        "action": _column(inventory, "Acao"),
    }
    documents: dict[str, str] = {}
    for line, row in enumerate(inventory.rows, inventory.line + 2):
        document = _plain(row[columns["document"]])  # type: ignore[index]
        classification = _plain(row[columns["classification"]]).upper()  # type: ignore[index]
        authority = _plain(row[columns["authority"]]).upper()  # type: ignore[index]
        action = _plain(row[columns["action"]]).upper()  # type: ignore[index]
        if classification not in DOCUMENT_CLASSES or authority not in DOCUMENT_AUTHORITIES:
            result.error("incomplete-document-inventory", "Documentation inventory uses an invalid closed value.", line)
            continue
        document_key = document.casefold()
        if document_key in documents:
            result.error("duplicate-document-inventory", "Documentation inventory repeats a normalized document path.", line)
            continue
        documents[document_key] = classification
        if classification == "CONGELADO" and authority == "GENERIC_TEMPLATE" and action in {"SOBRESCREVER", "ATUALIZAR"}:
            result.error("frozen-document-overwrite-risk", "A generic template cannot overwrite a frozen document.", line)

    discovered = _find_table(text, "documento", "fonte de descoberta")
    if discovered is None:
        result.error("incomplete-document-inventory", "Document discovery table is required.")
    else:
        document_col = _column(discovered, "Documento")
        for line, row in enumerate(discovered.rows, discovered.line + 2):
            document = _plain(row[document_col]).casefold()  # type: ignore[index]
            if document not in documents:
                result.error("incomplete-document-inventory", "A discovered document is absent from the reconciled inventory.", line)

    current_status = _plain(meta.get("fonte de status atual", "")).casefold()
    if not current_status or current_status not in documents:
        result.error("historical-status-confusion", "Current status source is absent from the documentation inventory.")
    elif documents[current_status] != "VIGENTE":
        result.error("historical-status-confusion", "Historical documentation cannot be used as current status.")


def validate_cli_audit(path: str | Path) -> ValidationResult:
    audit_path = Path(path).expanduser().absolute()
    result = ValidationResult(audit_path)
    text = _semantic_file(audit_path, result)
    meta = _metadata(text)
    version_value = _plain(meta.get("harness version", "1"))
    if version_value not in {"1", "2"} or not version_value.isascii():
        result.error("invalid-harness-version", "Harness version must be ASCII 1 or 2.")
        version_value = "1"
    for label in sorted(_duplicate_metadata_labels(text)):
        result.error("duplicate-audit-field", f"Audit metadata label {label!r} is duplicated.")
    required_context = (
        "tarefa",
        "spec/tasks",
        "requisitos/nfrs",
        "modulos/contratos",
        "branch/commit",
        "diretorio raiz",
        "ambientes afetados",
        "arquivos alterados",
        "data",
    )
    for field_name in required_context:
        if not _concrete(meta.get(field_name, ""), allow_na=field_name in {"arquivos alterados", "ambientes afetados"}):
            result.error("missing-audit-context", f"Audit context {field_name!r} is missing or placeholder.")
    date_value = _plain(meta.get("data", ""))
    try:
        date.fromisoformat(date_value)
    except ValueError:
        result.error("invalid-audit-date", "Audit date must use ISO YYYY-MM-DD.")

    commands = _parse_commands_v2(text, result) if version_value == "2" else _parse_commands(text, result)
    if version_value == "2":
        _validate_preflight_v2(text, commands, result)
        _validate_horizons_v2(meta, commands, result)
        _validate_preview_v2(text, commands, result)
        _validate_tdd_v2(meta, result)
        _validate_independent_audit_v2(meta, commands, result)
        _validate_document_governance_v2(text, meta, result)
    declared_requirements = set(re.findall(r"\b(?:REQ|NFR)-[0-9]{3}\b", _plain(meta.get("requisitos/nfrs", ""))))
    _validate_traceability(text, commands, declared_requirements, result)
    structured_gaps = _parse_structured_gaps(text, result)
    cycle_gaps = _validate_cycle_close(meta, result)
    gaps = _actual_bullets(_section(text, "Lacunas")) + [gap.description for gap in structured_gaps] + cycle_gaps
    blocking_gaps = [gap for gap in structured_gaps if gap.blocking]
    failures = _actual_bullets(_section(text, "Falhas"))
    verdict_lines = re.findall(r"(?im)^\s{0,3}\*\*Veredito:\*\*\s*\S.*$", text)
    if len(verdict_lines) != 1:
        result.error("verdict-cardinality", "Audit must declare exactly one semantic verdict line.")
    verdict = _plain(meta.get("veredito", "")).upper()
    if verdict not in VERDICTS:
        result.error("invalid-audit-verdict", "Audit must declare exactly one canonical verdict.")
        return result
    if not _concrete(meta.get("justificativa", "")):
        result.error("missing-verdict-justification", "Verdict requires concrete justification.")
    statuses = {command.status for command in commands.values()}
    if "FAIL" in statuses or failures:
        if verdict != "REPROVADO":
            result.error("failure-masked-by-verdict", f"FAIL/explicit failure requires REPROVADO, not {verdict}.")
    if verdict == "APROVADO":
        if statuses & {"FAIL", "LACUNA"} or gaps or failures:
            result.error("approval-masks-gap", "APROVADO cannot contain FAIL, LACUNA, explicit gaps, or failures.")
    elif verdict == "APROVADO_COM_RESSALVAS":
        if "FAIL" in statuses or failures:
            result.error("reservation-masks-failure", "APROVADO_COM_RESSALVAS cannot mask a failure.")
        if blocking_gaps:
            result.error("reservation-masks-blocking-gap", "APROVADO_COM_RESSALVAS cannot mask a blocking structured gap.")
        if not (statuses & {"LACUNA", "SKIP_JUSTIFICADO"} or gaps):
            result.error("reservation-without-gap", "Approval with reservations requires a concrete nonblocking gap.")
        for field_name in ("ressalva", "acao da ressalva", "responsavel pela ressalva", "prazo/criterio da ressalva"):
            if not _concrete(meta.get(field_name, "")):
                result.error("incomplete-reservation", f"Reservation field {field_name!r} is required.")
    elif verdict == "QUESTIONAR":
        if "FAIL" in statuses or failures:
            result.error("questionar-masks-failure", "A proven failure requires REPROVADO.")
        if not ("LACUNA" in statuses or gaps):
            result.error("questionar-without-gap", "QUESTIONAR requires missing evidence/context.")
    elif verdict == "REPROVADO" and not ("FAIL" in statuses or failures or blocking_gaps):
        result.error("reprovado-without-failure", "REPROVADO requires FAIL, an explicit failure, or a structured blocking gap.")

    if verdict != "APROVADO" and not _concrete(meta.get("proximo passo", "")):
        result.error("missing-next-step", f"{verdict} requires a concrete next step.")
    return result


def _print_human(result: ValidationResult) -> None:
    print(f"CLI Audit Harness validation: {'OK' if result.ok else 'FAILED'}")
    print(f"Artifact: {result.path}; commands: {result.commands}")
    for issue in result.errors:
        suffix = f":{issue.line}" if issue.line else ""
        print(f"ERROR [{issue.code}] {issue.path}{suffix}: {issue.message}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="CLI Audit Harness Markdown file")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)
    result = validate_cli_audit(args.path)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
