# Checks, BXL, and troubleshooting

## Buckmod developer tools

Use `./buck2 bxl compdb -- --help` to inspect the compdb arguments. The
starter exposes `bxl explain` through the C++ toolchain and the remaining
queries through `cpp_devtools`. Use explicit `root//` target labels.
For direct BXL calls, place modifiers before `--` and query arguments after it.

```sh
./buck2 bxl explain -m release -- --target root//app:app
./buck2 bxl impact -- --target root//app:app
./buck2 bxl check -- --target root//app:app --deps true
./buck2 bxl syntax -- --target root//app:app --deps true
```

For `compdb`, `prepare` and `impact`, read the JSON `path` relative to
the workspace. The combined Clang check returns a report path per
target. Inspect each report's `data.status` and `data.message` even when
the command succeeds. The `fmt` and `lint` queries only generate reports.
The checks track ancestor configuration files in the workspace.
Pass a new `--refresh` value after changing external settings or system tools. Syntax checking returns a list of failed targets.

In CI, use `./buck2 bxl ci -- --target root//app:app --deps true`
for a nonzero exit on compilation failures, tool errors or findings.
Use `./buck2 bxl fmt -- --target root//app:app` or `./buck2 bxl lint -- --target root//app:app` for individual reports.
If a workspace has no `bxl ci` registration, invoke
`./buck2 bxl cpp_devtools//check.bxl:ci -- --target root//app:app --deps true`. Review the reported paths and use the project's Clang tools
to apply fixes to the intended sources. Keep generated files out of edits.

## BXL and editors

```sh
./buck2 bxl compdb -m release -- --target root//app:app
./buck2 bxl compdb -m debug -- --target root//app:app --source-only true
./buck2 bxl prepare -- --target root//app:app --file main.cc
./buck2 bxl cpp_devtools//ide.bxl:sources -- --target root//app:app
```

Use the full compilation database for clangd with a compatible Clang.
For an editor that builds its own PCMs, `--source-only true` removes
scan-generated arguments. Standard library module sources can still
appear in the database. Use `prepare` with a package-relative filename
for one translation unit. `sources` returns module graph manifest paths.
Check the selected configuration before installing a database in the editor.

## Diagnose failures and rebuilds

1. **Missing target or attribute.** Check the current cell, package boundaries, BUCK
   `load` paths, and rule version. Find labels with `targets` and file owners with
   `uquery`. Use `cquery` with matching `-m` options for configured results.
2. **Different behavior from the same library.** Compare its configuration IDs in
   `./buck2 cquery //math:math` and `./buck2 cquery 'deps(//app:app, 1)'`. Check the
   compilation database for each root target, since package defaults may differ from
   consumer settings.
3. **Scan, compilation, or BMI failure.** Inspect `imports`, `providers`, `inputs`, and
   `reason` in `[plan]` for dependency edges, visibility, and BMI decisions. An unimported
   implementation partition produces only an object with Clang (`unused-partition`). GCC
   also emits a `.gcm` (`gcc-partition`). Clang diagnoses configuration conflicts when
   loading a BMI. Compare the producer and importer commands in Prelude's recursive
   compilation database, including local flags, inherited macros, and project settings.
   Check the executed compiler and standard module commands with
   `./buck2 log what-ran`.
4. **Link or runtime failure.** Check that the required objects and archives reach the
   final link, look for duplicate implementations, and verify the shared libraries loaded
   from the deployment directory. If an application calls another module through
   `export import`, check the intermediate target's
   [`exported_deps`](deps.md#who-can-use-a-dependency).
5. **Unexpected incremental builds.** Inspect the action graph with
   `./buck2 aquery 'deps(//app:app)'` and possible propagation paths with
   `cpp_devtools//ide.bxl:impact`.
   Compare execution and outputs using two build IDs for the same target and
   configuration.

```sh
./buck2 log what-ran --trace-id "$after" --skip-cache-hits
./buck2 log diff action-divergence --trace-id1 "$before" --trace-id2 "$after"
```

An action can run without changing its output. A comment edit may trigger scanning and
recompilation, yet an identical object allows link reuse. Find the first changed input and
command. When switching LLVM, use a separate versioned directory and update
`[rules_cppm] llvm_prefix`. If a toolchain, symlink target, or system header changed in
place, save diagnostic logs before running `./buck2 clean`.

## Debugging and coverage

With `rules_cpp_toolchain` use `-m debug -m coverage` on a test or
executable. Clang produces profiles for `llvm-profdata` and `llvm-cov`.
For GCC keep the matching notes and counters together for `gcov`.
Collect results for one configuration at a time.

On Linux with Clang, build `//app:app` and `'//app:app[dwp]'` with
`-m debug -m split_dwarf`. Keep the executable and its matching debug
package. Inspect the link action if the package is missing.

## Develop rules_cppm

Start with `defs.bzl` and `toolchain.bzl` in the rules repository. Inspect
`graph.bzl` and `modules.bzl` for planning, `compile.bzl` for compilation, and
`native.bzl` for linking. First test module and Prelude interoperability with the
repository's minimal consumer. In a fresh upstream test checkout, copy
`tests/upstream.buckconfig` to `.buckconfig.local` for the stock binary.
Keep the native Buckmod tests in a checkout with the default configuration.

```sh
python3 -m unittest discover -s tests
./tests/buck2 run //tests:consumer -c smoke.prefix=/opt/llvm
./tests/buck2 run //tests:consumer -c smoke.compiler=gcc
```

With sibling checkouts of `buck2-cpp-starter`, `rules_cpp_toolchain`,
`cpp_devtools` and `buckmod`, also run
`(cd ../buckmod && BUCKMOD_SOURCES=.. python3 tests/test_cpp.py CppWorkspace.test_consumer)`
to exercise the working trees. In Buckmod, build the Rust CLI with
`cargo build --locked --manifest-path cli/Cargo.toml` and run
`python3 -m unittest discover -s registry/tests` for the pinned fixtures.
