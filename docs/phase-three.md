# Phase 3 - integration, evidence, and testing

Phase 3 integrates execution evidence and final-project validation.

## Implemented tasks

- The VM is used by the normal CSV runtime.
- `assembly` emits a labeled, readable listing of the generated VM instructions
  and their surrounding `let`, `require`, and `keep` row operations. It is VM
  assembly, not native processor assembly.
- Static field lineage records source, derived, policy, and output relationships.
- `run-report` writes valid output, rejected rows with reasons, and lineage JSON.
- Invalid type, failed requirement, malformed width, and expression failures can
  be quarantined without publishing partial temporary files.
- `benchmark` measures the complete tokenize, parse, analyze, optimize, and
  bytecode compilation pipeline over repeatable iterations.
- The test suite covers valid, invalid, boundary, short-circuit, safe-output,
  lineage, quarantine, benchmark, and schema-evolution behavior.

## Commands

```sh
python -m veriflow lineage examples/project_students.vfl
python -m veriflow assembly examples/optimization_students.vfl
python -m veriflow run-report examples/project_students.vfl
python -m veriflow benchmark examples/project_students.vfl --iterations 25
```

`run-report` refuses existing output or report files. The default sidecars are
named from the emitted CSV, such as `selected_students.rejects.csv` and
`selected_students.lineage.json`.

For a file to show in the Phase 3 presentation, run:

```sh
python -m veriflow assembly examples/optimization_students.vfl --output phase3.vasm
```

This command never reads the CSV and refuses to overwrite an existing listing.
The committed [sample listing](../examples/optimization_students.vasm)
corresponds to the source example. Its jump labels resolve the VM's relative
short-circuit offsets; the `.operation` directives describe the row control
executed by the existing CSV runtime.

A reproducible sample is recorded in `benchmark-results.md`.
