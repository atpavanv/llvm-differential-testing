from __future__ import annotations

import json
import random
import re
import subprocess
import tempfile
import time
from collections import OrderedDict
from pathlib import Path

from flask import Flask, Response, redirect, render_template, request, url_for

app = Flask(__name__)

LAST_REPORT: dict = {}
OPT_LEVELS = ["O0", "O1", "O2", "O3"]
ARITHMETIC_SYMBOLS = {"add": "+", "sub": "-", "mul": "*"}
ICMP_SYMBOLS = {"eq": "==", "sgt": ">", "slt": "<"}


def home_context() -> dict:
    return {
        "mode": "auto",
        "tests": 50,
        "custom_ir": "",
        "sample_ir": "",
        "results": [],
        "matches": 0,
        "mismatches": 0,
        "executed_tests": 0,
        "compiler_bug_detected": False,
        "download_ready": False,
        "expected_result": "",
        "operations_detected": [],
        "expression_trace": [],
        "intermediate_values": [],
        "symbol_table_items": [],
        "execution_times": {level.lower(): 0 for level in OPT_LEVELS},
        "project_title": "Assignment 19 — LLM-Guided LLVM IR Test Generation for Differential Testing",
    }


def clean_line(line: str) -> str:
    stripped = line.strip()
    if not stripped or stripped.startswith("```"):
        return ""
    return stripped.split(";")[0].strip()


def normalize_ir_text(ir_text: str) -> str:
    return "\n".join(
        line
        for line in (clean_line(raw) for raw in ir_text.splitlines())
        if line
    )


def resolve_operand(token: str, variables: dict[str, int]) -> int:
    value = token.strip().rstrip(",")
    if value in {"true", "false"}:
        return 1 if value == "true" else 0
    if value.startswith("%"):
        if value not in variables:
            raise ValueError(f"Undefined LLVM variable: {value}")
        return variables[value]
    return int(value)


def compare_values(left: int, right: int, predicate: str) -> bool:
    if predicate == "eq":
        return left == right
    if predicate == "sgt":
        return left > right
    if predicate == "slt":
        return left < right
    raise ValueError(f"Unsupported icmp predicate: {predicate}")


def parse_basic_blocks(ir_text: str) -> OrderedDict[str, list[str]]:
    blocks: OrderedDict[str, list[str]] = OrderedDict()
    inside_main = False
    current_block: str | None = None

    for raw_line in ir_text.splitlines():
        line = clean_line(raw_line)
        if not line:
            continue
        if line.startswith("define ") and "@main" in line:
            inside_main = True
            current_block = "entry"
            blocks.setdefault(current_block, [])
            continue
        if inside_main and line == "}":
            break
        if not inside_main:
            continue
        if line.endswith(":"):
            current_block = line[:-1].strip()
            blocks.setdefault(current_block, [])
            continue
        if current_block is None:
            current_block = "entry"
            blocks.setdefault(current_block, [])
        blocks[current_block].append(line)

    return blocks


def unique_operations(operations: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for operation in operations:
        if operation not in seen:
            seen.add(operation)
            ordered.append(operation)
    return ordered


def format_trace_value(value: int | bool) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def interpret_llvm_ir(ir_text: str) -> dict[str, object]:
    blocks = parse_basic_blocks(ir_text)
    if not blocks:
        raise ValueError("No @main definition found")

    variables: dict[str, int] = {}
    operations: list[str] = []
    trace: list[str] = []
    intermediate_values: list[dict[str, object]] = []
    current_block = "entry"
    block_visits: dict[str, int] = {block: 0 for block in blocks}

    while True:
        if current_block not in blocks:
            raise ValueError(f"Missing basic block: {current_block}")

        block_visits[current_block] += 1
        if block_visits[current_block] > 32:
            raise ValueError("Loop limit reached while interpreting LLVM IR")

        instructions = blocks[current_block]
        jumped = False

        for instruction in instructions:
            arithmetic = re.match(
                r"^(%[\w.]+)\s*=\s*(add|sub|mul)\s+i\d+\s+([^,]+)\s*,\s*(.+)$",
                instruction,
            )
            if arithmetic:
                destination, opcode, left_token, right_token = arithmetic.groups()
                left_value = resolve_operand(left_token, variables)
                right_value = resolve_operand(right_token, variables)
                if opcode == "add":
                    result = left_value + right_value
                elif opcode == "sub":
                    result = left_value - right_value
                else:
                    result = left_value * right_value
                variables[destination] = result
                operations.append(opcode.upper())
                trace.append(f"{left_value} {ARITHMETIC_SYMBOLS[opcode]} {right_value} = {result}")
                intermediate_values.append(
                    {
                        "variable": destination,
                        "value": result,
                        "trace": trace[-1],
                    }
                )
                continue

            icmp = re.match(
                r"^(%[\w.]+)\s*=\s*icmp\s+(eq|sgt|slt)\s+i\d+\s+([^,]+)\s*,\s*(.+)$",
                instruction,
            )
            if icmp:
                destination, predicate, left_token, right_token = icmp.groups()
                left_value = resolve_operand(left_token, variables)
                right_value = resolve_operand(right_token, variables)
                boolean_result = compare_values(left_value, right_value, predicate)
                variables[destination] = 1 if boolean_result else 0
                operations.append("ICMP")
                trace.append(
                    f"{left_value} {ICMP_SYMBOLS[predicate]} {right_value} = {format_trace_value(boolean_result)}"
                )
                intermediate_values.append(
                    {
                        "variable": destination,
                        "value": 1 if boolean_result else 0,
                        "trace": trace[-1],
                    }
                )
                continue

            branch_conditional = re.match(
                r"^br\s+i1\s+([^,]+)\s*,\s*label\s+%?([\w.]+)\s*,\s*label\s+%?([\w.]+)$",
                instruction,
            )
            if branch_conditional:
                condition_token, true_block, false_block = branch_conditional.groups()
                condition_value = resolve_operand(condition_token, variables)
                chosen_block = true_block if condition_value else false_block
                operations.append("BRANCH")
                trace.append(f"Branch to {chosen_block}")
                current_block = chosen_block
                jumped = True
                break

            branch_unconditional = re.match(r"^br\s+label\s+%?([\w.]+)$", instruction)
            if branch_unconditional:
                (chosen_block,) = branch_unconditional.groups()
                operations.append("BRANCH")
                trace.append(f"Branch to {chosen_block}")
                current_block = chosen_block
                jumped = True
                break

            ret_instruction = re.match(r"^ret\s+i\d+\s+(.+)$", instruction)
            if ret_instruction:
                return_token = ret_instruction.group(1)
                return_value = resolve_operand(return_token, variables)
                trace.append(f"Return {return_value}")
                return {
                    "operations_detected": unique_operations(operations),
                    "expression_trace": trace,
                    "intermediate_values": intermediate_values,
                    "symbol_table": variables.copy(),
                    "expected_result": return_value,
                    "expected_result_display": str(return_value),
                }

        if not jumped:
            break

    raise ValueError("Unable to reach a return instruction in LLVM IR")


def build_wrapper_source() -> str:
    return """
#include <stdio.h>

extern int llvm_user_main(void);

int main(void) {
    int result = llvm_user_main();
    printf("%d\\n", result);
    return 0;
}
""".strip()


def transform_for_harness(ir_text: str) -> str:
    return re.sub(r"@main\b", "@llvm_user_main", ir_text)


def parse_compiled_output(stdout: str, fallback_returncode: int) -> int | str:
    stripped = stdout.strip()
    if not stripped:
        return fallback_returncode
    try:
        return int(stripped.splitlines()[-1].strip())
    except ValueError:
        return stripped


def compare_values_for_status(actual: int | str, expected: object) -> bool:
    if isinstance(expected, bool):
        expected_value = 1 if expected else 0
    else:
        expected_value = expected

    if isinstance(actual, int) and isinstance(expected_value, int):
        return actual == expected_value
    if isinstance(actual, str) and isinstance(expected_value, str):
        return actual.strip() == expected_value.strip()
    if isinstance(actual, str):
        try:
            return int(actual.strip()) == int(expected_value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return False
    if isinstance(actual, int):
        try:
            return actual == int(expected_value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return False
    return False


def compile_and_run(ir_text: str) -> dict[str, object]:
    outputs: dict[str, int | str] = {}
    timing_ms: dict[str, float] = {}

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        source_file = temp_path / "input.ll"
        wrapper_file = temp_path / "wrapper.c"
        source_file.write_text(transform_for_harness(ir_text), encoding="utf-8")
        wrapper_file.write_text(build_wrapper_source(), encoding="utf-8")

        for opt_level in OPT_LEVELS:
            executable = temp_path / f"out_{opt_level.lower()}"
            start = time.perf_counter()
            compile_process = subprocess.run(
                [
                    "clang",
                    str(source_file),
                    str(wrapper_file),
                    f"-{opt_level}",
                    "-o",
                    str(executable),
                ],
                capture_output=True,
                text=True,
            )
            compile_elapsed = time.perf_counter() - start

            if compile_process.returncode != 0:
                outputs[opt_level.lower()] = f"Compile error: {compile_process.stderr.strip()}"
                timing_ms[opt_level.lower()] = round(compile_elapsed * 1000.0, 3)
                continue

            run_start = time.perf_counter()
            run_process = subprocess.run(
                [str(executable)],
                capture_output=True,
                text=True,
            )
            run_elapsed = time.perf_counter() - run_start
            outputs[opt_level.lower()] = parse_compiled_output(
                run_process.stdout,
                run_process.returncode,
            )
            timing_ms[opt_level.lower()] = round((compile_elapsed + run_elapsed) * 1000.0, 3)

    return {"outputs": outputs, "timing_ms": timing_ms}


def generate_random_case() -> str:
    case_kind = random.choice(["add", "sub", "mul", "icmp"])

    if case_kind == "add":
        left = random.randint(0, 80)
        right = random.randint(0, 80)
        return f"""define i32 @main() {{
entry:
  %x = add i32 {left}, {right}
  ret i32 %x
}}
"""

    if case_kind == "sub":
        left = random.randint(20, 120)
        right = random.randint(0, left)
        return f"""define i32 @main() {{
entry:
  %x = sub i32 {left}, {right}
  ret i32 %x
}}
"""

    if case_kind == "mul":
        left = random.randint(0, 20)
        right = random.randint(0, 20)
        return f"""define i32 @main() {{
entry:
  %x = mul i32 {left}, {right}
  ret i32 %x
}}
"""

    left = random.randint(1, 60)
    right = random.randint(0, 60)
    predicate = random.choice(["eq", "sgt", "slt"])
    true_value = left + right
    false_value = max(0, left - right)
    return f"""define i32 @main() {{
entry:
  %a = add i32 {left}, {right}
  %cmp = icmp {predicate} i32 %a, {right}
  br i1 %cmp, label %true, label %false

true:
  ret i32 {true_value}

false:
  ret i32 {false_value}
}}
"""


def analyze_custom_ir(ir_text: str) -> dict[str, object]:
    try:
        analysis = interpret_llvm_ir(normalize_ir_text(ir_text))
    except Exception as exc:
        return {
            "operations_detected": ["PARSE ERROR"],
            "expression_trace": [str(exc)],
            "intermediate_values": [],
            "symbol_table": {},
            "expected_result": "Parse Error",
            "expected_result_display": "Parse Error",
            "analysis_error": str(exc),
        }

    return analysis


def build_rows(test_cases: list[dict[str, object]]) -> tuple[list[dict[str, object]], int, int, int, dict[str, float]]:
    rows: list[dict[str, object]] = []
    matches = 0
    mismatches = 0
    compile_errors = 0
    timing_totals = {level.lower(): 0.0 for level in OPT_LEVELS}

    for index, case in enumerate(test_cases, start=1):
        ir_text = str(case["ir"])
        analysis = case["analysis"]
        compile_result = compile_and_run(ir_text)
        outputs = compile_result["outputs"]
        timing_ms = compile_result["timing_ms"]

        for level_key, value in timing_ms.items():
            timing_totals[level_key] += value

        expected_result = analysis["expected_result"]
        expected_result_display = analysis.get("expected_result_display", str(expected_result))
        output_values = [outputs[level.lower()] for level in OPT_LEVELS]

        compile_error_values = [value for value in output_values if isinstance(value, str) and value.startswith("Compile error:")]
        if compile_error_values:
            status = "COMPILE ERROR"
            compile_errors += 1
        elif all(compare_values_for_status(value, expected_result) for value in output_values):
            status = "Match"
            matches += 1
        else:
            status = "Mismatch"
            mismatches += 1

        rows.append(
            {
                "test": index,
                "operations_detected": ", ".join(analysis["operations_detected"]),
                "expression_trace": analysis["expression_trace"],
                "intermediate_values": analysis["intermediate_values"],
                "symbol_table": analysis["symbol_table"],
                "expected_result": expected_result_display,
                "o0": output_values[0],
                "o1": output_values[1],
                "o2": output_values[2],
                "o3": output_values[3],
                "status": status,
                "has_compile_error": bool(compile_errors),
                "execution_times": timing_ms,
                "ir": ir_text,
            }
        )

    test_count = max(len(test_cases), 1)
    average_timing = {level: round(total / test_count, 3) for level, total in timing_totals.items()}
    return rows, matches, mismatches, compile_errors, average_timing


def render_dashboard(mode: str = "auto", tests: int = 50, custom_ir: str = ""):
    if mode == "custom":
        ir_text = custom_ir.strip()
        test_cases = [{"ir": ir_text, "analysis": analyze_custom_ir(ir_text)}]
        executed_tests = 1
    else:
        test_cases = []
        for _ in range(tests):
            ir_text = generate_random_case()
            test_cases.append({"ir": ir_text, "analysis": interpret_llvm_ir(normalize_ir_text(ir_text))})
        executed_tests = tests

    sample_ir = test_cases[0]["ir"] if test_cases else custom_ir
    results, matches, mismatches, compile_errors, execution_times = build_rows(test_cases)
    compiler_bug_detected = mismatches > 0
    compile_error_detected = compile_errors > 0
    summary = results[0] if results else {
        "operations_detected": [],
        "expression_trace": [],
        "intermediate_values": [],
        "symbol_table": {},
        "expected_result": "",
        "o0": "",
        "o1": "",
        "o2": "",
        "o3": "",
        "status": "",
    }

    report = {
        "mode": mode,
        "tests_requested": tests,
        "executed_tests": executed_tests,
        "matches": matches,
        "mismatches": mismatches,
        "compile_errors": compile_errors,
        "compiler_bug_detected": compiler_bug_detected,
        "compile_error_detected": compile_error_detected,
        "sample_ir": sample_ir,
        "results": results,
        "execution_times": execution_times,
    }

    global LAST_REPORT
    LAST_REPORT = report

    return render_template(
        "dashboard.html",
        mode=mode,
        tests=tests,
        custom_ir=custom_ir,
        sample_ir=sample_ir,
        results=results,
        matches=matches,
        mismatches=mismatches,
        compile_errors=compile_errors,
        executed_tests=executed_tests,
        compiler_bug_detected=compiler_bug_detected,
        compile_error_detected=compile_error_detected,
        download_ready=bool(results),
        expected_result=summary["expected_result"],
        operations_detected=summary["operations_detected"],
        expression_trace=summary["expression_trace"],
        intermediate_values=summary["intermediate_values"],
        symbol_table_items=list(summary["symbol_table"].items()),
        execution_times=execution_times,
        report=report,
        project_title="Assignment 19 — LLM-Guided LLVM IR Test Generation for Differential Testing",
    )


@app.route("/")
def home():
    return render_template("dashboard.html", **home_context())


@app.route("/run", methods=["POST"])
def run():
    mode = request.form.get("mode", "auto")
    tests = max(1, int(request.form.get("tests", 50)))
    custom_ir = request.form.get("custom_ir", "")

    if mode == "custom":
        tests = 1

    return render_dashboard(
        mode=mode,
        tests=tests,
        custom_ir=custom_ir,
    )


@app.route("/download_report")
def download_report():
    if not LAST_REPORT:
        return redirect(url_for("home"))
    payload = json.dumps(LAST_REPORT, indent=2)
    return Response(
        payload,
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=llvm_differential_report.json"},
    )


if __name__ == "__main__":
    app.run(debug=True)