---
name: rules-cppm
description: Set up, build and troubleshoot the standalone rules_cppm cell for upstream Buck2. Use for explicit @rules_cppm loads, module_toolchain registration, P1689 scheduling, module providers and upstream Prelude compatibility. Use buck2-cpp for the Buckmod fork with built-in module rules.
---

# C++ modules on upstream Buck2

Check the project launcher and the actual imports in BUCK files. In an
upstream workspace, `rules_cppm` owns the module rules and providers.
Use one rule implementation across the workspace. If the project uses
native `cxx_module` from the Buckmod fork, follow its buck2-cpp skill.

1. Inspect the project's `.buckconfig`, cell paths, platforms and toolchains.
   Follow [workspace setup](references/workspace.md) to register the cell.
2. Identify the primary interface and all its partitions. Follow
   [dependency and link rules](references/deps.md) to choose labels and
   build a real consumer.
3. Inspect [plans and action logs](references/tools.md) when imports fail
   or rebuilds seem excessive. Check with both compilers where supported.

Use the project's launcher from its root. The rule repository supplies
`./tests/buck2` for its own upstream compatibility suite. Check the
[reference](https://github.com/buckmod/rules_cppm/blob/main/docs/reference.md)
for available attributes and the [upgrade guide](https://github.com/buckmod/rules_cppm/blob/main/docs/upgrading-buck2.md)
before changing the launcher.
