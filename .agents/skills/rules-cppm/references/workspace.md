# Workspace setup

Copy the standalone repository into `buck/rules_cppm` or use a pinned Git
submodule there. Register `rules_cppm = buck/rules_cppm` under `[cells]`.
Include the cell in `[parser] target_platform_detector_spec`. Preserve the
workspace's current platform selection for the root, toolchains and Prelude.

In `toolchains//:` register module support next to `:cxx` and `:python_bootstrap`.

```python
load("@rules_cppm//:toolchain.bzl", "module_toolchain")

module_toolchain(name = "modules", prefix = "/usr", visibility = ["PUBLIC"])
```

Use the compiler prefix that supplies the project driver, scanner and runtime.
Use `distribution` for a toolchain directory artifact. Check the
[smoke toolchains](https://github.com/buckmod/rules_cppm/blob/main/tests/toolchains/BUCK)
for the Clang and GCC settings. Clang needs clang-scan-deps. For `import std;`
choose C++23 or newer and install the matching standard library module sources.

When updating Buck2, test the new launcher against the cell before rolling
it out. From the standalone repository run `python3 -m unittest discover -s tests`,
`./tests/buck2 run //tests:consumer` and `python3 tests/demand.py`.
Repeat the last two commands with `-c smoke.compiler=gcc` on Linux.
