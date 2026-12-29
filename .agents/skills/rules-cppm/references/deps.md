# Dependencies and linking

Load the standalone macros in each BUCK file that uses them.

```python
load("@rules_cppm//:defs.bzl", "cxx_module", "cxx_module_binary")

cxx_module(
    name = "math",
    srcs = ["math.cppm", "square.cc"],
    visibility = ["PUBLIC"],
)

cxx_module_binary(name = "app", srcs = ["main.cc"], deps = [":math"])
```

Use `module` for a primary name that differs from the label. If a library
has multiple primary names, list them in `modules`. Keep partitions with
their primary. Declare dependencies in `deps` and use `exported_deps` for
module names available to importers. Verify re-exports with a separate
consumer that imports the public module and calls an out-of-line function.

Use Prelude `cxx_library` for traditional libraries, header exports and
macros. Let the workspace select a consistent compiler, ABI and runtime.
Check static and shared links independently after changing native metadata.
Keep private tests in the project. Inspect
[the network example](https://github.com/buckmod/rules_cppm/tree/main/tests/network)
for a multi-module library and consumers.
