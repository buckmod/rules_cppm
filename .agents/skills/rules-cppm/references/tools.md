# Inspect a build

Run commands from the consuming project. Substitute actual labels and paths.
Keep the target platform and modifiers the same as the failing build.

```sh
./buck2 build '//math:math[plan]' --show-output
./buck2 build '//math:math[check][square.cc]'
./buck2 run //app:app
./buck2 log what-ran
```

Use Clang for `[check]`. Compare declared dependencies with the plan's
scanned imports and BMI decisions. Confirm header membership and generated
inputs before diagnosing stale objects. Compare a repeated build with
an implementation edit and a public interface edit. Check the link result
as well as the compiler action count.

## BXL and editors

Use `[compilation-database]` for compile commands. Resolve module-specific
providers from the same standalone cell as the target. Materialize generated
headers and referenced BMIs before replaying a command. For `import std;`,
request `rules_cppm//:std` in the application's configuration to diagnose
manifest lookup or compiler mismatches. Use `rules_cppm//:std.compat` for
the compatibility module. See the [provider reference](https://github.com/buckmod/rules_cppm/blob/main/docs/reference.md)
when implementing BXL queries.
