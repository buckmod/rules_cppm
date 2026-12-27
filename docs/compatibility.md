
## Regression graphs

Run `python3 tests/demand.py -c smoke.compiler=clang` and repeat with
`smoke.compiler=gcc`. Use the pinned launcher with DotSlash and the
standard module sources installed for each compiler. The compatibility
workflow runs these commands in its independent consumer.

The link fixture shares a base module through a re-export and a private
edge. A private native archive belongs to the base library. The executable
runs with static, static PIC and shared linkage. The test reads Buck2's
action log after a no-op build, an implementation edit and an interface
edit. It checks direct importers and leaves downstream BMI propagation
to each compiler. Two configured aliases build differently optimized
standard modules together and switch back to each previously built output.
