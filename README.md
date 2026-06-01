# LLM-Guided LLVM IR Test Generation for Differential Testing

## Overview

This project implements an automated differential testing framework for validating compiler behavior using LLVM Intermediate Representation (IR).

The system generates randomized LLVM IR programs containing arithmetic operations, comparisons, and branching structures.

Generated programs are compiled across multiple optimization levels and executed automatically.

Outputs are compared to identify inconsistencies introduced by compiler optimizations.

---

## Features

* Randomized LLVM IR Generation
* Arithmetic and Branching Instructions
* Differential Testing Pipeline
* Multiple Optimization Level Testing (O0–O3)
* Automated Compilation and Execution
* Mismatch Detection
* Logging Support

---

## Architecture

LLVM IR Generator

↓

Generate test.ll

↓

Compile O0 O1 O2 O3

↓

Execute Programs

↓

Compare Outputs

↓

Detect Mismatches

↓

Log Results

---

## Technology Stack

* Python
* LLVM
* Clang
* Ubuntu WSL
* VS Code
* GitHub

---

## Run

```bash
python3 compare.py
```

---

## Example Output

```text
TEST 0

O0 52

O1 52

O2 52

O3 52

Outputs Match
```
