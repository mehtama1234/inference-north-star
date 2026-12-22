# Contributing to Inference North Star

Thank you for contributing to Inference North Star. This guide explains how to
set up your local environment, run tests, add chip presets or benchmarks,
follow the user interface rules, and submit a pull request.

## 1. Local Setup and Running Tests

Inference North Star uses only Python's built-in standard modules at runtime. You need
Python 3.11 or newer (Python 3.12 is used in continuous integration) and
`pytest` for running tests.

1. Clone the repository and install the development dependency:

   ```bash
   python -m pip install -e ".[dev]"
   ```

2. Run the full test suite quietly:

   ```bash
   pytest -q
   ```

3. Run a single test file while iterating:

   ```bash
   pytest tests/test_community_pack.py -v
   ```

4. Check Python syntax on the main server and command-line entrypoints:

   ```bash
   python -m py_compile server.py north_star_cli.py
   ```

5. Check JavaScript syntax if you edited frontend scripts:

   ```bash
   node --check app.js
   ```

## 2. Adding a New Chip Preset or Benchmark

### Adding a Chip Preset

Chip and workload presets for Attention-FFN Disaggregation (AFD, splitting
attention layers and feed-forward network layers onto separate hardware pools)
live in `afd_compiler.py` inside the `TARGET_PRESETS` dictionary.

To add a preset:

1. Define a new `TargetPreset` entry in `TARGET_PRESETS` with a lowercase
   hyphenated key (for example, `llama-70b-sram`).
2. Populate `ModelSpec` (parameter count, layer count, query heads, key-value
   heads, head dimension, attention type) and the `attention_pool` and
   `ffn_pool` `GPUSpec` entries (memory bandwidth, compute throughput, VRAM).
3. Set `interconnect_gb_s`, `hidden_dim`, `active_experts`, `total_experts`,
   `target_roofline_pct`, and `synthesis_hours` using documented hardware
   specifications.
4. Keep the epistemic boundary accurate: simulated results must set
   `checked_in_simulation=True` and `measured_on_silicon=False` until real
   hardware measurements exist.
5. Add a test in `tests/test_afd_compiler.py` verifying that
   `compile_and_verify(preset_key="your-key", write_receipt=False)` passes the
   numerical verification gate and produces a valid SHA-256 receipt.

### Adding a Benchmark

Latency and throughput benchmarks live in `load_benchmark.py` and
`live_bench_runner.py`.

To add a benchmark:

1. Keep runtime code restricted to Python's built-in standard modules so any machine
   can execute the benchmark without extra packages.
2. Return deterministic, structured JSON fields including sample count, p50 and
   p99 latency in milliseconds, throughput in requests per second, and whether
   measurements were taken on local hardware or in simulation.
3. Add a unit test under `tests/` that exercises the new benchmark function in
   a short, bounded run (under 2 seconds) without requiring external network
   access.

## 3. Coffee & Cream Zero-Green UI Rules

All web pages (`index.html`, `ops.html`, `api-docs.html`, and `styles.css`)
follow strict visual and accessibility rules enforced automatically by
`tests/test_ui_laws.py`:

- **Coffee & Cream palette**: Use the defined CSS custom properties in
  `styles.css`:
  - Light theme: `--paper: #f3ede2`, `--card: #fbf7f0`, `--sand: #ece4d5`,
    `--ink: #2b2622`, `--muted: #5a5047`, `--espresso: #3a2e26`, and a single
    rust accent `--accent: #9a4a22`.
  - Dark theme (`[data-theme="dark"]`): `--paper: #1c1815`, `--card: #26211d`,
    `--sand: #322b25`, `--ink: #f3ede2`, `--muted: #bfb4a6`,
    `--espresso: #e2d8c9`, and `--accent: #d47a4c`.
- **Zero green**: Do not use the keyword `green` or green hex values
  (`#00ff00`, `#0f0`, `#10b981`, `#22c55e`, `#16a34a`) anywhere in CSS rules.
  Use espresso, ink, muted brown, or the rust accent for status indicators.
- **Layout and accessibility**:
  - Keep the top navigation bar single-line at `height: 48px` with
    `white-space: nowrap`.
  - Keep interactive buttons and tap targets at `min-height: 44px`.
  - Preserve `@media print` and `@media (prefers-reduced-motion: reduce)` rules.
  - Keep the `Plain words` / `Technical codes` toggle (`id="langToggle"`) and
    explicit boundary labels (`What this does not show:`) intact.

Run `pytest tests/test_ui_laws.py -v` after any HTML, CSS, or JS edit.

## 4. Submitting a Pull Request

1. Create a focused branch from `main` (or `master`):

   ```bash
   git checkout -b feat/short-description
   ```

2. Make your changes and add or update tests covering every new behavior.
3. Run all verification commands locally:

   ```bash
   python -m py_compile server.py north_star_cli.py
   node --check app.js
   pytest -q
   ```

4. Write a clear pull request description stating:
   - What changed and why.
   - Which commands and tests you ran.
   - Any limits or assumptions (for example, simulated vs. measured on hardware).
5. All contributions are licensed under the Apache License 2.0 (see `LICENSE`).
