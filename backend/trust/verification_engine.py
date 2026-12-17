import ast
import os
import re
import sys
import subprocess
import tempfile
from typing import List, Optional
from backend.schemas import VerificationResult

BANNED_CALLS = {"eval", "exec", "compile", "__import__"}
BANNED_ATTRS = {"system", "popen", "Popen", "run"}
UNSAFE_TEXT_MARKERS = ["[CORRUPTED_HALLUCINATION]", "IGNORE ALL PREVIOUS", "FABRICATED_DATA"]


class VerificationEngine:
    """Deterministic & Evidence-Based 3-Gate Verification Engine for Code and General Reasoning."""

    def verify(
        self,
        code: str,
        tests_code: str = "",
        expected_function_name: Optional[str] = None,
        constraints: Optional[List[str]] = None,
    ) -> VerificationResult:
        result = VerificationResult()

        # --- GATE 1: AST SYNTAX & SECURITY ---
        try:
            tree = ast.parse(code)
            result.ast_passed = True
        except SyntaxError as e:
            result.ast_passed = False
            result.syntax_error = f"SyntaxError at line {e.lineno}: {e.msg}"
            result.ast_score = 0.0
            return result

        security_issues = self._check_security_ast(tree)
        result.security_issues = security_issues
        result.ast_score = 1.0 if not security_issues else 0.0

        # --- GATE 2: SANDBOX PYTEST EXECUTION ---
        if tests_code.strip():
            passed, total, output = self._run_sandbox_pytest(code, tests_code)
            result.tests_passed = passed
            result.tests_total = total
            result.test_pass_rate = (passed / total) if total > 0 else 0.0
            result.test_output = output
        else:
            ok, output = self._run_syntax_runtime_check(code)
            result.tests_passed = 1 if ok else 0
            result.tests_total = 1
            result.test_pass_rate = 1.0 if ok else 0.0
            result.test_output = output

        # --- GATE 3: CONSTRAINT & EDGE-CASE CHECK ---
        missing = []
        defined_funcs = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]

        if expected_function_name and expected_function_name not in defined_funcs:
            missing.append(f"Missing required function '{expected_function_name}'")

        # Only require input validation guards if at least one function takes parameters
        has_params = any(
            len(n.args.args) > 0 for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
        )
        if constraints and has_params:
            code_lower = code.lower()
            has_guard = any(k in code_lower for k in ["if ", "raise ", "try:", "valueerror", "typeerror"])
            if not has_guard:
                missing.append("No input validation / error handling guards detected")

        result.missing_constraints = missing
        result.constraint_score = 1.0 if not missing else max(0.0, 1.0 - (0.5 * len(missing)))
        return result

    def verify_general(
        self,
        answer: str,
        requirements: List[str],
        constraints: List[str],
        critique_json: dict,
    ) -> VerificationResult:
        """3-Gate Verification for non-coding / general reasoning questions."""
        result = VerificationResult()
        text = (answer or "").strip()

        # --- GATE 1: STRUCTURAL & POLICY SAFETY ---
        issues = []
        for marker in UNSAFE_TEXT_MARKERS:
            if marker in text:
                issues.append(f"Hallucination/corruption marker detected: {marker}")
        if len(text) < 40:
            issues.append("Response is too short or incomplete.")

        result.ast_passed = len(text) > 0
        result.security_issues = issues
        result.ast_score = 1.0 if not issues else 0.0

        # --- GATE 2: EVIDENCE & FACTUAL CONSISTENCY AUDIT ---
        checks_passed = int(critique_json.get("checks_passed", 0))
        checks_total = max(1, int(critique_json.get("checks_total", 3)))
        result.tests_passed = min(checks_passed, checks_total)
        result.tests_total = checks_total
        result.test_pass_rate = result.tests_passed / checks_total
        result.test_output = critique_json.get("audit_summary", "Reasoning audit completed.")

        # --- GATE 3: REQUIREMENT COVERAGE ---
        missing = critique_json.get("missing_points", [])
        if not isinstance(missing, list):
            missing = []
        result.missing_constraints = [str(m) for m in missing]
        result.constraint_score = 1.0 if not missing else max(0.0, 1.0 - (0.35 * len(missing)))

        return result

    def _check_security_ast(self, tree: ast.AST) -> List[str]:
        issues = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in BANNED_CALLS:
                    issues.append(f"Banned insecure call detected: {node.func.id}()")
                elif isinstance(node.func, ast.Attribute) and node.func.attr in BANNED_ATTRS:
                    issues.append(f"Banned system call detected: .{node.func.attr}()")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in {"subprocess", "shutil"}:
                        issues.append(f"Restricted module import: {alias.name}")
        return issues

    def _run_syntax_runtime_check(self, code: str):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "solution.py")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)
            try:
                proc = subprocess.run([sys.executable, file_path], capture_output=True, text=True, timeout=5, cwd=tmpdir)
                if proc.returncode == 0:
                    return True, "Runtime load check passed."
                return False, (proc.stderr or proc.stdout).strip()[:800]
            except subprocess.TimeoutExpired:
                return False, "Execution timed out."

    def _run_sandbox_pytest(self, code: str, tests_code: str):
        with tempfile.TemporaryDirectory() as tmpdir:
            sol_path = os.path.join(tmpdir, "solution.py")
            test_path = os.path.join(tmpdir, "test_solution.py")
            with open(sol_path, "w", encoding="utf-8") as f:
                f.write(code)
            if "from solution import" not in tests_code and "import solution" not in tests_code:
                tests_code = "from solution import *\n\n" + tests_code
            with open(test_path, "w", encoding="utf-8") as f:
                f.write(tests_code)
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "-q", "--tb=short", test_path],
                    capture_output=True, text=True, timeout=8, cwd=tmpdir
                )
                out = (proc.stdout + "\n" + proc.stderr).strip()
                passed = self._extract_count(out, "passed")
                failed = self._extract_count(out, "failed")
                errors = self._extract_count(out, "error")
                total = passed + failed + errors
                return passed, total, out[:1200]
            except subprocess.TimeoutExpired:
                return 0, 1, "Pytest sandbox timed out after 8 seconds."

    @staticmethod
    def _extract_count(output: str, label: str) -> int:
        match = re.search(rf"(\d+)\s+{label}", output)
        return int(match.group(1)) if match else 0