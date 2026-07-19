from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parent
KIT_ROOT = SCRIPT_DIR.parents[1]

import sys

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import validate_cli_audit as validator
from test_cli_audit_validator import audit_v2


class EvidenceGovernanceSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.path = self.root / "CLI_AUDIT.md"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def check(self, body: str) -> validator.ValidationResult:
        self.path.write_text(body, encoding="utf-8")
        return validator.validate_cli_audit(self.path)

    def codes(self, body: str) -> set[str]:
        return {issue.code for issue in self.check(body).errors}

    def test_preflight_rejects_secret_or_value_column(self) -> None:
        body = audit_v2().replace(
            "| Nome | Fonte | Escopo | Status | Disponibilidade |\n|---|---|---|---|---|",
            "| Nome | Fonte | Escopo | Status | Disponibilidade | Valor |\n|---|---|---|---|---|---|",
        ).replace(
            "| VITE_API_URL | manifest | build | PRESENTE | ANTES_BUILD |",
            "| DATABASE_URL | shell | runtime | PRESENTE | ANTES_BUILD | postgres://secret |",
        )
        self.assertIn("invalid-preflight-schema", self.codes(body))

    def test_controls_ansi_bidi_nul_c0_and_c1_are_rejected_generically(self) -> None:
        controls = ("\x1b[31m", "\u202e", "\x00", "\x07", "\x85")
        for marker in controls:
            with self.subTest(marker=repr(marker)):
                body = audit_v2().replace("executor", f"exec{marker}utor", 1)
                checked = self.check(body)
                self.assertIn("unsafe-control-character", {issue.code for issue in checked.errors})
                serialized = " ".join(issue.message for issue in checked.errors)
                self.assertNotIn(marker, serialized)

    def test_html_comments_and_indented_code_do_not_supply_contract(self) -> None:
        hidden = "<div>\n" + audit_v2() + "\n</div>\n\n    " + audit_v2().replace("\n", "\n    ")
        codes = self.codes(hidden)
        self.assertIn("missing-audit-context", codes)
        self.assertIn("missing-command-table", codes)

    def test_unicode_confusables_in_closed_enums_and_ids_are_rejected(self) -> None:
        confusable_type = audit_v2().replace("ASSERT_POSITIVA", "ASSERT_POSITIV\u0410")
        self.assertIn("invalid-evidence-type", self.codes(confusable_type))
        confusable_id = audit_v2().replace("EVD-001", "EVD-\uff10\uff10\uff11")
        self.assertIn("invalid-evidence-id", self.codes(confusable_id))

    def test_file_above_limit_is_rejected_before_parsing(self) -> None:
        body = audit_v2() + ("x" * (1_048_577))
        self.assertIn("audit-file-too-large", self.codes(body))

    def test_table_above_row_limit_is_rejected(self) -> None:
        rows = "\n".join(f"| DOC-{index:03d}.md | lista inicial |" for index in range(513))
        body = audit_v2(discovered_rows=rows, inventory_rows="\n".join(
            f"| DOC-{index:03d}.md | VIGENTE | LOCAL_RULE | PRESERVAR | lista inicial |"
            for index in range(513)
        ))
        self.assertIn("audit-table-too-large", self.codes(body))

    def test_cell_above_limit_is_rejected_without_echoing_content(self) -> None:
        marker = "SENSITIVE_MARKER_" + ("x" * 4097)
        body = audit_v2().replace("testes aprovados", marker, 1)
        checked = self.check(body)
        self.assertIn("audit-cell-too-large", {issue.code for issue in checked.errors})
        self.assertNotIn("SENSITIVE_MARKER", " ".join(issue.message for issue in checked.errors))

    def test_symlink_audit_is_rejected(self) -> None:
        target = self.root / "target.md"
        target.write_text(audit_v2(), encoding="utf-8")
        link = self.root / "link.md"
        try:
            link.symlink_to(target)
        except OSError:
            with mock.patch.object(Path, "is_symlink", return_value=True):
                checked = validator.validate_cli_audit(target)
        else:
            checked = validator.validate_cli_audit(link)
        self.assertIn("unreadable-audit", {issue.code for issue in checked.errors})

    def test_audit_reexecution_requires_existing_provenance(self) -> None:
        commands = """| 1 | EVD-001 | ASSERT_POSITIVA | executor | LOCAL | python -m unittest | . | executar testes | 0 | 0 | 0 | PASS | testes aprovados | N/A | N/A |
| 2 | EVD-002 | AUDIT_REEXECUTION | auditor-independente | LOCAL | python -m unittest | . | reexecutar testes | 0 | 0 | 0 | PASS | referencia inexistente | EVD-999 | ASSERT_POSITIVA |"""
        self.assertIn("invalid-audit-reexecution", self.codes(audit_v2(command_rows=commands)))

    def test_parser_source_never_executes_recorded_commands(self) -> None:
        source = (SCRIPT_DIR / "validate_cli_audit.py").read_text(encoding="utf-8")
        forbidden = (
            r"\bsubprocess\b",
            r"\bos\.system\b",
            r"\bshell\s*=\s*True\b",
            r"\beval\s*\(",
            r"\bexec\s*\(",
            r"\bimportlib\b",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, source))


class EvidenceGovernanceContractTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (KIT_ROOT / relative).read_text(encoding="utf-8-sig")

    def test_harness_method_and_template_declare_v2_contract(self) -> None:
        for relative in (
            "SUP_Supervisor/SUP_Method_Harness.md",
            "T_Templates/T_Template_CLI_AUDIT.md",
        ):
            with self.subTest(relative=relative):
                text = self.read(relative)
                for token in (
                    "Harness version",
                    "guard_exit",
                    "raw_exit",
                    "expected_raw_exit",
                    "AUDIT_REEXECUTION",
                    "PRESERVAR_E_RECONCILIAR",
                ):
                    self.assertIn(token, text)

    def test_consumers_reference_preflight_horizons_and_independent_audit(self) -> None:
        consumers = (
            "GSD_DeliveryDiscipline/GSD_Agent_TDDCLIAuditor.md",
            "E_Environment/E_Agent_Environment.md",
            "SUP_Supervisor/SUP_ENV_StatusRadar.md",
            "DOC_Documentation/DOC_Agent_ProjectDocumentationArchitect.md",
            "C10_Maestro/C10_CAMISA10.md",
            "C10_Maestro/C10_DOCUMENTADOR.md",
            "skills/gsd-tdd-cli-harness/SKILL.md",
        )
        for relative in consumers:
            with self.subTest(relative=relative):
                text = self.read(relative).casefold()
                self.assertIn("preflight", text)
                self.assertRegex(text, r"horizonte|local.*production")
                self.assertIn("auditoria independente", text)

    def test_collective_memory_contains_six_generic_learnings(self) -> None:
        text = self.read("F_AgentForge/F_Promoted/COLLECTIVE_MEMORY.md")
        learning_ids = set(re.findall(r"MEM-EVD-00[1-6]", text))
        self.assertEqual(learning_ids, {f"MEM-EVD-{index:03d}" for index in range(1, 7)})
        self.assertNotIn("Opinii", text)


if __name__ == "__main__":
    unittest.main()
