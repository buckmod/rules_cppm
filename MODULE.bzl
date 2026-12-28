load("@buckmod//:defs.bzl", "module")

manifest = module(
    "rules_cppm",
    version = "0.9.0",
    platform = ["prelude", "toolchains"],
)
