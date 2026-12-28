# Workspace configuration

## Buckmod workspaces

Use `examples/cpp` from the `buckmod-registry` checkout for a new project.
Copy the entire directory, including dotfiles, outside other Buck2
workspaces. Follow the registry README to install the two bootstrap pins
in `.buckconfig.d/registry`. A local registry requires the loopback
server when the pinned archives are missing from the Buck2 cache.

Use the project launcher with HTTP archive cells and scoped cell mappings.
The root imports `rules_cppm`, registers the C++ implementation in
`toolchains` and lists `cpp_devtools` in `dev_deps`. The workspace owns
`PACKAGE`, `buck/config` and `buck/toolchains`. Declare dependencies in
`MODULE.bzl` and let the resolver write their cell mappings.

```sh
./buck2 mod resolve
./buck2 mod check
./buck2 run //app:app -m release
```

Commit the manifest, bootstrap pins and lock. A checkout with valid pins
can build directly. Run `:check` to detect stale declarations. For a host
toolchain, set `[rules_cppm] compiler = gcc` in `.buckconfig.local` for
GCC, or use the Clang default. For a pinned Linux compiler, follow
`examples/clangup.bzl` in the registry. Test adapters and remote platforms
are optional workspace choices.

Keep the root `BUCK` file, even if it contains no targets. The lock
check reads the file through Buck2's source model and uses the registered
execution platform. Run it with the same overrides as the build. See the
Buckmod skill for changes to the registry and dependency graph.

## Select the compiler

The root's `[rules_cppm]` section selects one compiler family. Set
`llvm_prefix` or `gcc_prefix` in `.buckconfig.local` to point to the
compiler installation. Both default to `/usr`. For Clang, keep the
driver, scanner and runtime compatible. On macOS also verify that Clang
can find the Apple SDK. For GCC, check that the installation provides
module scanning and the standard library module sources.

Register `cpp_toolchains()` in `buck/toolchains/BUCK` using
`@toolchains//:workspace.bzl`. Keep `buck/config/BUCK` and the root
`PACKAGE` consistent with that registration. Check configured inputs
with `./buck2 bxl cxx_rules//explain.bxl:explain -- --target root//app:app`.
A library built as a dependency consumes the root's toolchains.

## Remote execution

The registry example selects local execution. To share a trusted REAPI
cache or run on workers, configure the service in the machine's Buck2
settings. Define the desired execution platforms in `buck/platforms/BUCK`.
Set worker properties to those required by the service.

```python
load("@toolchains//:workspace.bzl", "remote_platform")

remote_platform(name = "cache", execute_remotely = False, properties = {})
remote_platform(name = "remote", properties = {})
```

```sh
./buck2 build //app:app -c build.execution_platforms=//buck/platforms:cache
./buck2 build //app:app -c build.execution_platforms=//buck/platforms:remote --prefer-remote
./buck2 log what-ran
```

Use those exact platform labels. The Clang registration recognizes them
and embeds source files in PCMs to support reuse in other workspaces.
Match compiler inputs and worker environments. Check where each action
ran, including the test process when testing. See
[cache upload settings](#local-execution-and-caching).

## Project tests

Test the public API through a separate importer. A `cxx_module_binary`
that returns a failure status on a wrong result can serve as the `test`
of a Prelude `sh_test`. Run `./buck2 test //app:integration` if the project
declares that target. Use `cxx_test` for a native test runner.

For inline tests, see `tests/fixtures/inline/library.bzl` in Buckmod.
The library macro checks `get_cell_name() == get_root_cell_name()`
before constructing test labels. Top-level `load` statements run before
that check, so keep development-only cells out of them. In Debug the
library uses `ENABLE_TEST` and a module-specific mtest section. Only the
unit runner forces extraction of the archive members. In Release the
public API test still runs. When imported, the library needs neither
the runner nor the workspace's development dependencies.

## Declare targets and sources

To share compile flags, declare Prelude's `cxx_flags` and use `flags = [":common"]` on
each relevant target. Both module target types accept `resources`, `post_linker_flags`,
and `link_ordering`. Put `soname`, `preferred_linkage`, `link_whole`, and exported linker
flags on libraries. Use `binary_linker_flags` for executable-specific arguments.

These two `BUCK` files belong to separate packages. The producer defaults to the target
name for its primary module. Pass `module` explicitly if the names differ.

```python
# math/BUCK
load("@rules_cppm//:defs.bzl", "cxx_module")

cxx_module(
    name = "math",
    srcs = glob(["**/*.cppm", "**/*.cc"], exclude = ["test.cc"]),
    headers = glob(["**/*.h", "**/*.hpp"]),
    visibility = ["//app:app"],
)
```

```python
# app/BUCK
load("@rules_cppm//:defs.bzl", "cxx_module_binary")

cxx_module_binary(
    name = "app",
    srcs = ["main.cc"],
    deps = ["//math:math"],
)
```

- Keep the primary interface, partitions, and implementations together in one
  `cxx_module`. For a combined library, check that the installed rule supports
  `modules` and pass the primary names together, for example
  `modules = ["net", "net.http"]`. Omit `module` and list all the units in `srcs`.
  Use separate targets for distinct flags, visibility or independent scans.
  Use `cxx_module_binary` for an executable that imports modules.
- Module rules require `srcs`. The default `headers` list is empty. The example uses
  `glob()` for sources and private headers. Adjust patterns for other extensions and
  separate the file lists when multiple targets share a package. For a generator with
  multiple outputs, use `srcs = [":generate[api]", "impl.cc"]`.
- If an interface imports an implementation partition, the build graph still supplies its
  BMI. Inspect `./buck2 build '//math:math[plan]' --show-output` for these edges.
  Move shared declarations into an interface partition when consumers need them.
- When an interface re-exports another target's module, declare
  [`exported_deps`](deps.md#who-can-use-a-dependency) so that shared links can resolve its
  implementation.
- Let scanning select `std` and `std.compat`. To verify configuration isolation, build
  two variants together and compare the `cpp_std` commands in `./buck2 log what-ran`.
  Each configuration shares one BMI per required standard module.
- Set `labels` on the test target. Select tests with `--include fast` or `--exclude fast`
  for the `fast` label. Check the executed test count and inspect the test program's
  configuration and dependencies with `cquery` when needed.

## Configurations and variants

With `rules_cpp_toolchain`, customize the root `PACKAGE` as follows.

```python
load("@toolchains//:config.bzl", "cpp_config")

cpp_config(
    defaults = ["debug"],
    aliases = {
        "production": ["release", "no_rtti"],
        "ci": ["debug", "asan"],
    },
)
```

`./buck2 build //app:app -m production` selects release settings and disables RTTI.
`./buck2 build //app:app -m ci` builds a debug application with ASan. Custom aliases can combine
built-in aliases and fully qualified constraint labels.

- For a directly requested target, apply root and subpackage defaults, then target
  modifiers, then command-line modifiers. Ordinary dependencies inherit the consumer
  configuration. A package with Release defaults may build as Release directly and as
  Debug through a Debug application. Consider a transition when a dependency must use a
  fixed configuration.
- Prelude selects ordinary library objects according to link requirements. Clang module
  producers use PIC consistently within a configuration. The `debug` preset selects debug
  hardening and disables LTO. The `release` preset selects `opt` and fast hardening.
  Clang uses ThinLTO for Release. GCC selects `full_lto` (`-flto`), libstdc++, BFD
  and libgcc. Apply overrides such as `-m no_lto` after the preset.
- The toolchain defaults to C++23. Choose `standard = "20"` or `standard = "26"` in
  `cpp_toolchains`. On Linux, Clang's `llvm_runtime`
  combines libc++, LLD, compiler-rt, and libgcc_s. `system_runtime` switches several
  settings together. `libstdcxx` changes only the standard library. Check system linker
  support for LTO and use `-m lld` or `-m no_lto` if needed.
- `CxxToolchainInfo` from `toolchains//:cxx` supplies the compiler, archiver,
  compile and link arguments, and runtime deployment policy (`runtime_dependency_handling`).
  Standard modules read it directly.
  `toolchains//:modules` provides the compiler installation root (`prefix` or `distribution`),
  the depfile processor (`dep_processor`), and `experimental_non_cascading`.
- Both compiler registrations apply configuration defaults, then `compile_flags`, then `c_flags` or
  `cxx_flags`. For example, `-m release` with `compile_flags = ["-O1"]` selects `-O1` on
  both backends. Put link arguments in `link_flags` and target-local warnings in
  `compiler_flags`. Coordinate ABI choices across libraries, especially shared type
  layouts and standard library ABI macros.
- `experimental_non_cascading` enables experimental incremental builds with Clang. Compare
  against a normal build using identical configurations and edits. Check actions and
  program behavior. GCC shares the module planner and produces its own CMIs. Verify
  compiler-specific tool subtargets and ABI conventions separately.

## Local execution and caching

For local execution with remote caching, set `local_enabled = True`,
`remote_enabled = False`, `remote_cache_enabled = True`, and `allow_cache_uploads = True`
on the execution platform. After configuring a trusted cache, set
`default_allow_cache_upload = true` under `[buck2]` in `.buckconfig.local`. This permits
uploads for actions that inherit the default, including module scans, compilations, and
standard library BMIs.

Module scans and compilations consult target `allow_cache_upload` first, then the C++
compiler setting, then the workspace default. On executables, `allow_cache_upload` also
controls final linking. Module archives use `archive_allow_cache_upload`. Standard BMIs follow
the compiler cache policy. For generated headers, inspect the producing
rule. Restore an earlier source revision, rebuild, and check `reproducer.executor` with
`./buck2 log what-ran --format json`.

For shared Clang BMIs set `[cxx] portable_bmi = true` in the workspace
or local configuration. Set `[cxx] allow_cache_upload` to choose a compiler
policy explicitly. Execution platform labels have no effect on these options.
