"""Compile a standard library module from the active driver's manifest."""

import json
import os
import subprocess
import sys
from pathlib import Path

MANIFEST_QUERY = {
    "clang": "-print-library-module-manifest-path",
    "gcc": "-print-file-name=libstdc++.modules.json",
}


def module_args(manifest, name, backend="clang"):
    data = json.loads(manifest.read_text())
    if data["version"] != 1:
        raise ValueError(f"Unsupported module manifest version in {manifest}")
    matches = [m for m in data["modules"] if m["logical-name"] == name]
    if len(matches) != 1:
        raise ValueError(f"Expected one entry for {name!r} in {manifest}")
    module = matches[0]
    src = manifest.parent / module["source-path"]
    if not src.is_file():
        raise ValueError(f"Missing module source {src} from {manifest}")
    args = []
    for directory in module.get("local-arguments", {}).get(
        "system-include-directories", []
    ):
        args.extend(["-isystem", str(manifest.parent / directory)])
    return [*args, "-x", "c++" if backend == "gcc" else "c++-module", str(src)]


def query_modules(backend, *driver):
    """Return compile arguments for each available standard module."""
    query = subprocess.run(
        [*driver, MANIFEST_QUERY[backend]], text=True, capture_output=True, check=False
    )
    path = Path(query.stdout.strip())
    result = {}
    if query.returncode == 0 and path.is_file():
        for name in ("std", "std.compat"):
            try:
                result[name] = module_args(path, name, backend)
            except (KeyError, OSError, ValueError) as error:
                print(f"Skipping {name} from {path}: {error}", file=sys.stderr)
    return result


def main(backend, name, compiler, *args):
    # Output paths and BMI mappings belong only to the compilation.
    split = args.index("--")
    driver = [compiler, *args[:split]]
    query = subprocess.run(
        [*driver, MANIFEST_QUERY[backend]],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    path = Path(query.stdout.strip())
    if not path.is_file():
        raise ValueError(f"{compiler} could not locate a module manifest for {name!r}")
    os.execv(compiler, [*driver, *module_args(path, name, backend), *args[split + 1 :]])


if __name__ == "__main__":
    try:
        if sys.argv[1] == "--query":
            print(json.dumps(query_modules(*sys.argv[2:])))
        else:
            main(*sys.argv[1:])
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except (OSError, KeyError, TypeError, ValueError) as error:
        sys.exit(f"rules_cppm standard library: {error}")
