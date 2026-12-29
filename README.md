# rules_cppm

Buck2 rules for C++20/23/26 named modules on Linux with **Clang** or **GCC** and on Apple silicon macOS with **Clang**. The compiler reports module imports in P1689 format, Buck2 schedules binary module interface (BMI) and object compilation dynamically in dependency order, and the rules hand the compiled objects to Buck2's bundled Prelude for archiving, shared libraries, and executable linking alongside ordinary C/C++ targets.

## Use Buckmod

Create a project from the [standalone C++ starter](https://github.com/buckmod/buck2-cpp-starter/tree/main).
Install Git, uv, DotSlash, Python 3.11+ and a local C++ toolchain. Review the template
before granting `--trust`. Copier runs Buck2 to resolve dependencies and verify
the lock. The root configuration defines BXL aliases.

```sh
uvx copier copy --trust --defaults gh:buckmod/buck2-cpp-starter demo
cd demo
./buck2 run //app:app
./buck2 test //app:smoke
./buck2 bxl compdb -- --target root//app:app
```

The root pins `rules_cppm` in `deps`, registers `rules_cpp_toolchain` once
and selects `cpp_devtools` in `dev_deps`. The default uses Git commits
and the installed Clang. For GCC 16, pass `-c rules_cppm.compiler=gcc` on
Linux. Exact package versions in the [registry example](https://github.com/buckmod/buckmod/blob/main/examples/registry/MODULE.bzl)
use [imported release records](https://github.com/buckmod/buckmod/blob/main/docs/workspaces.md#select-a-registry) or a matching source supplied by the root.

A locked checkout builds directly. The starter's `./buck2` bundles the
resolver and Prelude. Inspect `./buck2 mod explain rules_cppm` for the
selected rule source and `./buck2 bxl explain -- --target root//app:app`
for the compiler and runtime. After editing Git pins run `./buck2 mod resolve`.
Use `buckmod sync` to import missing registry records. Check the result
and commit `.buckconfig.d/modules.lock` with `MODULE.bzl`.
For a reusable library, declare `platform = ["prelude", "toolchains"]`
alongside its direct dependencies. See [consuming a library](.agents/skills/rules-cppm/references/deps.md#consume-a-module-library-from-another-repository).

```sh
./buck2 mod check
./buck2 build '//app:app[check]'
./buck2 bxl syntax -- --target root//app:app --deps true
./buck2 bxl check -- --target root//app:app --deps true
```

The last three commands use Clang. Syntax checks report failed targets.
The combined formatting and lint query returns report paths. Read each
report's `data.status` and `data.message` before treating the check as clean.
For CI use `./buck2 bxl ci -- --target root//app:app --deps true` to fail
on syntax errors or findings. The project owns test targets, execution
platforms and remote cache policy.

## Add to an existing Buck2 workspace

1. Copy [the repository root](.) into your repository (for example, `buck/rules_cppm/`).
2. Register `rules_cppm = buck/rules_cppm` under `[cells]` in `.buckconfig` and include `rules_cppm//...` in `[parser] target_platform_detector_spec`. See [`.buckconfig`](.buckconfig) for a minimal configuration.
3. Alongside your Prelude `toolchains//:cxx` (Clang or GCC with makefile header depfiles) and `toolchains//:python_bootstrap`, register `toolchains//:modules` pointing at the same compiler installation via `prefix` or a Buck2-managed `distribution` directory artifact. See [`tests/toolchains/BUCK`](tests/toolchains/BUCK):

```python
load("@rules_cppm//:toolchain.bzl", "module_toolchain")

module_toolchain(
    name = "modules",
    prefix = "/opt/llvm",   # or distribution = ":llvm"
    visibility = ["PUBLIC"],
)
```

4. Declare a `cxx_module` for each library (with primary interfaces, partitions and implementation units in `srcs` and private headers in `headers`) and `cxx_module_binary` for executables that import modules. Use `exported_deps` when re-exporting another target's module (`export import`). Write `import std;` or `import std.compat;` directly in C++23 sources. The scanner selects the required [standard library BMIs](docs/reference.md#3-standard-library-modules) for each configuration.

```python
load("@rules_cppm//:defs.bzl", "cxx_module", "cxx_module_binary")

cxx_module(
    name = "math",
    srcs = ["math.cppm", "api.cppm", "square.cc"],
    visibility = ["PUBLIC"],
)

cxx_module_binary(
    name = "app",
    srcs = ["main.cc"],
    deps = [":math"],
)
```

To ship several named modules in one library, list their primary names in
`modules`. A consumer can import either name through a single dependency.
The [network example](tests/network/BUCK) also shows two modules with
partitions named `:api`.

```python
cxx_module(
    name = "network",
    modules = ["net", "net.http"],
    srcs = ["net.cppm", "api.cppm", "net.cc", "http.cppm", "http_api.cppm"],
    archive_contents = "normal",
)
```

All units in a target share compiler settings and a scan plan. Use separate
targets for independent configuration, visibility or scan scheduling.

Keep ordinary C/C++ libraries, header targets, executables, and tests in Prelude's `cxx_library`, `cxx_binary`, `prebuilt_cxx_library`, and `cxx_test`.

## Documentation

- **[Upgrading Buck2 and its bundled Prelude](docs/upgrading-buck2.md)** — Compare upstream changes and verify the rules against the candidate launcher and a Buckmod consumer.
- **[Rule & Provider Reference](docs/reference.md)** — Exact attributes for `cxx_module`, `cxx_module_binary`, and `module_toolchain`; standard library targets; subtargets (`[check]`, `[plan]`, `[object]`, `[bmi]`, `[flags]`, `[gcno]`, `[compilation-database]`); providers for BXL tooling; action categories, depfile validation, and planner diagnostics.
- **[Architecture & Design Principles](docs/architecture.md)** — Boundaries between project configuration, Prelude, `rules_cppm`, and the compiler; producer/consumer isolation; visibility vs. link forwarding; dynamic planning and Prelude object metadata.
- [Buck2 workspace skill](.agents/skills/rules-cppm/SKILL.md) covers project configuration, dependencies, editor queries and troubleshooting.

## Verification & testing

This repository includes unit tests for standard library manifest parsing (`tests/test_stdlib.py`), a minimal Clang/GCC smoke consumer ([`tests/BUCK`](tests/BUCK) using a native library, an interface partition, an implementation partition, and `import std;`), and compiler BMI compatibility probes ([`tests/compat/`](tests/compat/)).

Run the upstream checks in a clean checkout with DotSlash, Python 3.11+
and a matching Clang/libc++ or GCC/libstdc++ installation.
The pinned [launcher](tests/buck2) ships only Prelude. For this checkout,
copy [the upstream settings](tests/upstream.buckconfig) to
`.buckconfig.local` to disable the Buckmod cell. Use a separate checkout
with the normal configuration for `buck2 mod` commands.

```sh
python3 -m unittest discover -s tests
./tests/buck2 build '//tests:math[check]' '//tests:consumer[check]' -c smoke.prefix=/opt/llvm
./tests/buck2 run //tests:consumer -c smoke.prefix=/opt/llvm
./tests/buck2 run //tests:consumer -c smoke.compiler=gcc
python3 tests/demand.py -c smoke.prefix=/opt/llvm
python3 tests/demand.py -c smoke.compiler=gcc
python3 tests/compat/probe.py --clang /usr/bin/clang++
```

For an end-to-end check with the working rule cells, follow the
[Buckmod consumer instructions](docs/upgrading-buck2.md#check-the-consuming-workspace).
The registry integration tests exercise the revisions pinned for distribution.
