"""Exercise dynamic module selection with the repository's pinned Buck2."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def regressions(work, buck, write):
    (work / "links").mkdir()
    write(
        "links/BUCK",
        """
load("@rules_cppm//:defs.bzl", "cxx_module", "cxx_module_binary")
cxx_library(name="native", preferred_linkage="static", srcs=["native.cc"])
cxx_module(name="base", srcs=["base.cppm","impl.cc"], deps=[":native"])
cxx_module(name="left", srcs=["left.cppm"], exported_deps=[":base"])
cxx_module(name="right", srcs=["right.cppm"], deps=[":base"])
cxx_module(name="unrelated", srcs=["unrelated.cppm"])
[cxx_module_binary(name=style, link_style=style, srcs=["main.cc"],
                   deps=[":left",":right",":unrelated"])
 for style in ["static","static_pic","shared"]]
constraint(name="optimization", default="debug", values=["debug","release"], visibility=["PUBLIC"])
[platform(name=k, constraint_values=[":optimization["+k+"]"]) for k in ["debug","release"]]
[configured_alias(name=k+"_std", actual="rules_cppm//:std", platform=":"+k)
 for k in ["debug","release"]]
""",
    )
    write("links/native.cc", 'extern "C" int number(){return 20;}')
    write("links/base.cppm", "export module base;\nexport int value();")
    body = 'module base:impl;\nextern "C" int number();\nint value(){return number();}'
    write("links/impl.cc", body)
    write(
        "links/left.cppm",
        "export module left;\nexport import base;\nexport int a(){return value();}",
    )
    write(
        "links/right.cppm",
        "export module right;\nimport base;\nexport int b(){return value();}",
    )
    write(
        "links/unrelated.cppm",
        "export module unrelated;\nexport int other(){return 2;}",
    )
    write(
        "links/main.cc",
        "import left;\nimport right;\nimport unrelated;\nint main(){return a()+b()+other()!=42;}",
    )

    def actions():
        text = subprocess.check_output(
            [ROOT / "tests/buck2", "log", "what-ran"], cwd=work, text=True
        )
        return re.findall(r"\((cpp_(?:compile|std) [^)]*)\)\t", text)

    def run():
        buck("run", "//links:static")
        return {a.split(" ", 2)[-1] for a in actions()}

    assert "main.cc" in run()
    assert not run()
    write("links/impl.cc", body.replace("return number()", "return 1 + number() - 1"))
    changed = run()
    assert changed == {"impl.cc"}, changed
    write(
        "links/base.cppm",
        "export module base;\nexport int value();\nexport int extra();",
    )
    changed = run()
    assert {"left.cppm", "right.cppm", "base.cppm"} <= changed, changed
    assert "unrelated.cppm" not in changed, changed
    for style in ["static", "static_pic", "shared"]:
        label = "//links:" + style
        buck("run", label)
        plan = json.loads(
            Path(
                buck("build", label + "[plan]", "--show-full-simple-output")
            ).read_text()
        )
        assert set(plan["main.cc"]["inputs"]) >= {
            "left",
            "right",
            "base",
            "unrelated",
        }, plan

    tools = work / "tests/toolchains/BUCK"
    tools.write_text(
        tools.read_text().replace(
            " + runtime,",
            ' + runtime + select({"root//links:optimization[release]":["-O2"],"DEFAULT":["-O0"]}),',
        )
    )
    outputs = buck(
        "build", "//links:debug_std", "//links:release_std", "--show-full-simple-output"
    ).splitlines()
    assert len(set(outputs)) == 2 and all(Path(p).is_file() for p in outputs), outputs
    assert actions().count("cpp_std std") == 2
    for mode in ("release", "debug"):
        assert (
            buck("build", "//links:" + mode + "_std", "--show-full-simple-output")
            in outputs
        )
        assert not actions()


def verify(work, flags):
    def buck(*args, error=None):
        result = subprocess.run(
            [ROOT / "tests/buck2", args[0], *flags, *args[1:]],
            cwd=work,
            check=False,
            capture_output=True,
            text=True,
        )
        log = result.stdout + result.stderr
        if error is None:
            if result.returncode:
                raise RuntimeError(log)
        elif result.returncode == 0 or error not in log:
            raise AssertionError(f"expected {error!r} in {log}")
        return result.stdout.strip()

    def write(path, source):
        (work / path).write_text(source + "\n")

    config = (ROOT / ".buckconfig").read_text().replace("rules_cppm = root\n", "")
    write(".buckconfig", config.replace("[cells]", "[cells]\nrules_cppm = rules"))
    shutil.copyfile(ROOT / "tests/upstream.buckconfig", work / ".buckconfig.local")
    rules = work / "rules"
    rules.mkdir()
    for pattern in ("BUCK", "*.bzl", "*.py"):
        for source in ROOT.glob(pattern):
            shutil.copy(source, rules)
    shutil.copytree(ROOT / "tests/toolchains", work / "tests/toolchains")
    shutil.copytree(ROOT / "tests/network", work / "network")
    write(
        "BUCK",
        """
load("@rules_cppm//:defs.bzl", "cxx_module", "cxx_module_binary")
genrule(name="src", srcs=["b.in"], out="b.cppm",
        cmd='grep -q "export module" "$SRCS" || { echo B_GENERATOR_FAILED >&2; exit 1; }; cp "$SRCS" "$OUT"')
cxx_module(name="a", srcs=["a.cppm"])
cxx_module(name="other_a", module="a", srcs=["a.cppm"])
cxx_module(name="b", srcs=[":src"])
cxx_module(name="facade", srcs=["facade.cppm"], exported_deps=[":a", ":b"])
cxx_module(name="private", module="hidden_api", srcs=["private.cppm"], deps=[":b"])
cxx_module_binary(name="app", srcs=["main.cc"], deps=[":facade"])
cxx_module_binary(name="hidden", srcs=["main.cc"], deps=[":private"])
cxx_module_binary(name="duplicate", srcs=["main.cc"], deps=[":facade", ":other_a"])
cxx_module(name="pair", modules=["left","right"], srcs=["left.cppm","right.cppm"],
           deps=[":a"], exported_deps=[":b"])
cxx_module(name="via_left", srcs=["via_left.cppm"], deps=[":pair"])
cxx_module(name="via_right", srcs=["via_right.cppm"], deps=[":pair"])
cxx_module_binary(name="diamond", srcs=["main.cc"], deps=[":via_left",":via_right"])
cxx_module_binary(name="direct", srcs=["main.cc"], deps=[":pair"])
cxx_module(name="missing", modules=["a","absent"], srcs=["a.cppm"])
cxx_module(name="unexpected", modules=["missing","absent"], srcs=["a.cppm"])
cxx_module(name="repeated", modules=["a","a"], srcs=["a.cppm"])
cxx_module(name="empty", modules=[], srcs=["a.cppm"])
cxx_module_binary(name="overlap", srcs=["main.cc"], deps=["//network:network",":collision"])
cxx_module(name="collision", module="net.http", srcs=["a.cppm"])
""",
    )
    write(
        "query.bxl",
        """
load("@rules_cppm//:providers.bzl", "CppModuleInfo", "ModuleCommands", "ModuleCompilationInfo", "ModuleIndex", "ModuleObjectsInfo")

def _check(ctx):
    target = ctx.configured_targets("root//:facade")
    providers = ctx.analysis(target).providers()
    commands = ctx.lazy.resolve_dynamic_value(providers[ModuleCompilationInfo].commands).resolve()
    if "facade.cppm" not in commands.providers[ModuleCommands].arguments:
        fail("missing local command")
    if ctx.cli_args.full:
        resolved = ctx.lazy.resolve_dynamic_value(providers[CppModuleInfo].index).resolve()
        if sorted(resolved.providers[ModuleIndex].primaries) != ["a", "b", "facade"]:
            fail("incomplete export index")
        for label, names in [(":pair", ["b", "left", "right"]), ("network:network", ["net", "net.http"])]:
            target = ctx.configured_targets("root//" + label)
            lib = ctx.analysis(target).providers()
            index = ctx.lazy.resolve_dynamic_value(lib[CppModuleInfo].index).resolve()
            if sorted(index.providers[ModuleIndex].primaries) != names:
                fail("incorrect public names for " + label)
            nodes = {node.label: node for node in lib[ModuleCompilationInfo].graph.traverse()}
            node = nodes["root//" + label]
            if sorted(node.modules) != [name for name in names if name != "b"]:
                fail("incorrect local names for " + label)
            if sorted(node.sources) != sorted(lib[ModuleObjectsInfo].objects):
                fail("objects must contain only the library's own sources")
    ctx.output.print("ok")

check = bxl_main(impl = _check, cli_args = {"full": cli_args.bool(default = False)})
""",
    )
    write(
        "left.cppm", "export module left;\nimport a;\nexport int lhs(){return value;}"
    )
    write(
        "right.cppm",
        "export module right;\nimport left;\nexport int rhs(){return lhs();}",
    )
    write(
        "via_left.cppm",
        "export module via_left;\nimport left;\nexport int first(){return lhs();}",
    )
    write(
        "via_right.cppm",
        "export module via_right;\nimport right;\nexport int second(){return rhs();}",
    )
    write("a.cppm", "export module a;\nexport constexpr int value = 42;")
    write("facade.cppm", "export module facade;\nexport import a;")
    write("private.cppm", "export module hidden_api;")
    write("b.in", "disabled")
    write("main.cc", "import facade;\nint main(){return value != 42;}")
    obj = "//:app[object][main.cc]"
    plan = "//:app[plan]"
    path = buck("build", plan, "--show-full-simple-output")
    assert set(json.loads(Path(path).read_text())["main.cc"]["inputs"]) == {
        "a",
        "facade",
    }
    buck("build", obj, "//:app[flags][main.cc]")
    if "smoke.compiler=gcc" not in flags:
        buck("build", "//:app[check][main.cc]")
    buck("bxl", "//query.bxl:check")
    buck("build", "//:duplicate[plan]", error="duplicate provider of a")
    buck("build", "//:app", error="B_GENERATOR_FAILED")

    # Forwarded names can be requested independently of the facade itself.
    write("facade.cppm", "export module wrong;")
    write("main.cc", "import a;\nint main(){return value != 42;}")
    buck("build", obj)
    write("main.cc", "import b;\nint main(){return value != 42;}")
    buck("build", "//:hidden[plan]", error="not visible")
    buck("build", obj, error="B_GENERATOR_FAILED")
    write("b.in", "export module b;\nexport constexpr int value = 42;")
    buck("build", obj)
    write("facade.cppm", "export module facade;\nexport import a;")
    buck("bxl", "//query.bxl:check", "--", "--full", "true")
    buck("run", "//:app")
    write("main.cc", "import a;\nint main(){return value != 42;}")
    buck("build", obj)
    write("b.in", "disabled")
    buck("build", obj)

    # The selected name retains hidden BMI inputs and skips unrelated exports.
    write("main.cc", "import right;\nint main(){return rhs()!=42;}")
    direct = "//:direct[object][main.cc]"
    buck("build", direct)
    plan = buck("build", "//:direct[plan]", "--show-full-simple-output")
    assert set(json.loads(Path(plan).read_text())["main.cc"]["inputs"]) == {
        "a",
        "left",
        "right",
    }
    # A broken sibling is scanned but its BMI must stay out of the requested object.
    write("right.cppm", "export module right;\nstatic_assert(false);")
    write("main.cc", "import left;\nint main(){return lhs()!=42;}")
    buck("build", direct)
    write(
        "right.cppm",
        "export module right;\nimport left;\nexport int rhs(){return lhs();}",
    )
    write("main.cc", "import a;\nint main(){}")
    buck("build", direct, error="not visible")
    write("b.in", "export module b;")
    write(
        "main.cc",
        "import via_left;\nimport via_right;\nint main(){return first()+second()!=84;}",
    )
    buck("run", "//:diamond")

    for name, message in [
        ("empty", "non-empty list of primary module names"),
        ("repeated", "duplicate primary module name"),
        ("unexpected", "unexpected provider a"),
        ("missing", "missing primary interface for absent"),
        ("overlap", "duplicate provider of net.http"),
    ]:
        buck("build", f"//:{name}[plan]", error=message)

    (work / "invalid").mkdir()
    write(
        "invalid/BUCK",
        """
load("@rules_cppm//:defs.bzl", "cxx_module")
cxx_module(name="both", module="a", modules=["a"], srcs=[])
""",
    )
    buck("build", "//invalid:both", error="specify either module or modules")

    regressions(work, buck, write)

    for client in ("client", "client_pic", "client_shared"):
        buck("run", "//network:" + client)
    library = "//network:network"
    if "smoke.compiler=gcc" not in flags:
        buck("build", library + "[check]")
    path = buck(
        "build", library + "[compilation-database]", "--show-full-simple-output"
    )
    files = sorted(p.name for p in (work / "network").glob("*.cppm")) + ["net.cc"]
    assert sorted(
        Path(row["file"]).name for row in json.loads(Path(path).read_text())
    ) == sorted(files)
    for style in ("static", "static-pic"):
        path = buck("build", f"{library}[{style}]", "--show-full-simple-output")
        members = subprocess.check_output(["ar", "t", path], text=True).splitlines()
        assert sorted(members) == sorted(f + ".o" for f in files), members


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="cppm-demand-") as tmp:
        try:
            verify(Path(tmp), sys.argv[1:])
        finally:
            subprocess.run(
                [ROOT / "tests/buck2", "kill"],
                cwd=tmp,
                capture_output=True,
                check=False,
            )
