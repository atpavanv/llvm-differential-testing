# Assignment 19 - LLM-Guided LLVM IR Test Generation for Differential Testing

## Project Summary

This repository contains a research prototype for differential testing of LLVM IR across optimization levels.

It supports two workflows:

* Auto-generate LLVM IR and run a batch of random test cases.
* Paste custom LLVM IR and interpret it once with a symbol-table driven interpreter.

The dashboard compiles and executes LLVM IR at O0, O1, O2, and O3, then compares the actual outputs to the interpreter-computed expected result.

The goal is to make compiler bugs easier to detect, explain, and document.

## What Visitors Should Know

* This is a research/demo project, not a production compiler tool.
* Auto mode is for batch differential testing.
* Custom mode is for one LLVM IR program at a time.
* The custom interpreter supports `add`, `sub`, `mul`, `icmp eq`, `icmp sgt`, `icmp slt`, `br`, and `ret`.
* The dashboard shows traces, intermediate values, symbol table state, expected result, optimization outputs, execution timing, and mismatch status.

## Main Features

* Flask web dashboard
* Auto Generate LLVM IR mode
* User Supplied LLVM IR mode
* Symbol-table based LLVM IR interpreter
* Automatic detection of add, sub, mul, icmp, and branch operations
* O0/O1/O2/O3 differential execution
* Match / Mismatch / Compile Error reporting
* Execution time graph for optimization levels
* Downloadable JSON report
* Research workflow diagram
* Project information section for visitors

## User Modes

### Auto Generate LLVM IR

This mode generates N random test cases.

Use this when you want:

* repeated compiler stress testing
* batch comparison across optimization levels
* quick research experiments on generated IR patterns

### User Supplied LLVM IR

This mode runs exactly one LLVM IR test case.

Use this when you want:

* to analyze a specific program
* to inspect the expression trace
* to validate one compiler behavior in detail

## Supported LLVM IR Behavior

The interpreter evaluates these instruction types:

* `add`
* `sub`
* `mul`
* `icmp eq`
* `icmp sgt`
* `icmp slt`
* `br`
* `ret`

It resolves variables through a symbol table, for example:

```text
variables[%a] = 20
variables[%b] = 40
variables[%c] = 800
```

## Example Trace

For this LLVM IR:

```llvm
define i32 @main() {
entry:
		%a = add i32 15,5
		%b = sub i32 50,10
		%c = mul i32 %a,%b
		%cmp = icmp sgt i32 %c,500
		br i1 %cmp,label %true,label %false

true:
		ret i32 %c

false:
		ret i32 0
}
```

The dashboard computes:

```text
15 + 5 = 20
50 - 10 = 40
20 * 40 = 800
800 > 500 = TRUE
Branch to true
Return 800
```

Expected result: `800`

## Output Rules

The dashboard shows:

* Operations Detected
* Expression Trace
* Intermediate Values
* Expected Result
* O0 Output
* O1 Output
* O2 Output
* O3 Output
* Match / Mismatch / COMPILE ERROR

Important behavior:

* A mismatch is only reported when O0, O1, O2, and O3 all compile and at least one output differs.
* If compilation fails at any optimization level, the row is marked `COMPILE ERROR`.
* Compile failures are not counted as compiler mismatches.

## Research Workflow

```mermaid
flowchart LR
		A[Generate LLVM IR] --> B[Compile O0/O1/O2/O3]
		B --> C[Execute]
		C --> D[Compare Outputs]
		D --> E[Detect Compiler Bugs]
```

## Project Structure

```text
llvm_project/
	app.py                  Flask backend and LLVM interpreter
	README.md               Project guide and research overview
	compare.py              Legacy script for command-line comparison
	compile.py              Legacy compiler helper
	executor.py             Legacy execution helper
	generate.py             Legacy IR generator
	llm_generate.py         LLM-assisted IR generation helper
	logger.py               Logging helper
	templates/
		dashboard.html        Main research dashboard
		index.html            Landing page / project overview
	static/                 Static assets
	test.ll                 Scratch LLVM IR sample
```

## Tech Stack

* Python
* Flask
* LLVM / Clang
* HTML, CSS, Bootstrap
* Chart.js
* Mermaid
* GitHub

## Setup

If the virtual environment already exists, activate it first:

```bash
cd /root/llvm_project
source venv/bin/activate
```

Install dependencies if needed:

```bash
pip install flask
```

Make sure `clang` is installed and available on your `PATH`.

## Run the Web App

```bash
cd /root/llvm_project
source venv/bin/activate
python3 app.py
```

Open the dashboard in your browser at the local Flask address printed in the terminal.

## Using the Dashboard

1. Choose Auto Generate LLVM IR or User Supplied LLVM IR.
2. Paste LLVM IR into the custom input area for one-off analysis.
3. Run analysis.
4. Review the trace, symbol table, output comparison, and timing graph.
5. Download the JSON report if you need to keep the results.

## Report Download

The download button exports the latest run as JSON. The report includes:

* run mode
* number of executed tests
* matches and mismatches
* compile error count
* sample IR
* per-row comparison results
* timing data

## Notes for Researchers

* Auto mode is best for batch exploration of compiler behavior.
* Custom mode is best for debugging one IR program and understanding why a result was produced.
* The interpreter is intentionally narrow and focused on the supported instructions listed above.
* The repository is presented as a research prototype, so explainability is favored over complete LLVM language coverage.

## Troubleshooting

* If the app fails to start, check that you activated `venv`.
* If `clang` is missing, install LLVM/Clang for your system.
* If a custom IR program does not parse, the dashboard will show a parse error instead of crashing.
* If a compile step fails, the table will show `COMPILE ERROR` for that case.

## Example Commands

```bash
# start the dashboard
source venv/bin/activate
python3 app.py

# inspect the repository status
git status

# view the latest commit
git log --oneline -1
```

## License / Usage

Use this repository for coursework, experimentation, and research demonstrations related to LLVM IR differential testing.
