# Phase Directive: Patch Verification & Conformance

Your current goal is to ensure the code changes solve the bug without introducing regressions.

## Instructions:
1. **Run Unit Tests**: Execute `run_command(command="pytest <path_to_relevant_test>")`.
2. **Inspect Exit Code**: If tests fail, analyze the traceback and invoke `edit_file` to fix the regression.
3. **Inspect Diff**: Run `run_command(command="git diff")` to ensure no spurious files, debug prints, or unwanted whitespace changes are present.
4. **Submit**: Once all tests pass with exit code 0, call `submit_patch()`.
