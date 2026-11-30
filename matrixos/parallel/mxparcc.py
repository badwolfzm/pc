#!/usr/bin/env python3
"""Compile independent C translation units concurrently through mxcc."""

from __future__ import annotations

import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed


def usage() -> str:
    return (
        "usage: mxparcc [--jobs N] [--mxcc PATH] -o OUTPUT "
        "[mxcc-options] source.c [source.c ...]\n"
        "Compiles each .c file independently in parallel, then links with mxcc."
    )


def parse(argv: list[str]):
    jobs = os.cpu_count() or 1
    mxcc = None
    output = None
    passthrough: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            print(usage())
            raise SystemExit(0)
        if arg in ("--jobs", "--mxcc", "-o", "--output"):
            if i + 1 >= len(argv):
                raise ValueError(f"{arg} needs a value")
            value = argv[i + 1]
            i += 2
            if arg == "--jobs":
                try:
                    jobs = int(value)
                except ValueError as exc:
                    raise ValueError("--jobs must be a positive integer") from exc
                if jobs < 1:
                    raise ValueError("--jobs must be a positive integer")
            elif arg == "--mxcc":
                mxcc = value
            else:
                output = value
            continue
        if arg.startswith("--jobs="):
            try:
                jobs = int(arg.partition("=")[2])
            except ValueError as exc:
                raise ValueError("--jobs must be a positive integer") from exc
            if jobs < 1:
                raise ValueError("--jobs must be a positive integer")
        elif arg.startswith("--mxcc="):
            mxcc = arg.partition("=")[2]
        elif arg.startswith("--output="):
            output = arg.partition("=")[2]
        elif arg == "--":
            passthrough.extend(argv[i + 1 :])
            break
        else:
            passthrough.append(arg)
        i += 1

    if not output:
        raise ValueError("provide -o OUTPUT")
    sources = [a for a in passthrough if a.lower().endswith(".c")]
    if not sources:
        raise ValueError("provide at least one .c source file")
    if len(sources) > 4000:
        raise ValueError("at most 4000 translation units are supported per invocation")
    if len(set(sources)) != len(sources):
        raise ValueError("the same source file was listed more than once")
    if any(flag in ("-E", "-S", "-c", "--dry-run") for flag in passthrough):
        raise ValueError("mxparcc builds and links an executable; -E, -S, -c and --dry-run are not supported")
    if any(flag == "--emit-build-info" or flag.startswith("--emit-build-info=") for flag in passthrough):
        raise ValueError("--emit-build-info writes one file and cannot be shared across parallel jobs")
    for source in sources:
        if not Path(source).is_file():
            raise ValueError(f"source file not found: {source}")
    flags = [a for a in passthrough if a not in sources]
    if mxcc is None:
        mxcc = str(Path(__file__).resolve().parents[1] / "frontend" / "build" / "mxcc")
    if not Path(mxcc).is_file():
        raise ValueError(f"mxcc executable not found: {mxcc} (build matrixos/frontend first)")
    if not os.access(mxcc, os.X_OK):
        raise ValueError(f"mxcc is not executable: {mxcc}")
    return jobs, mxcc, output, flags, sources


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)


def main(argv: list[str]) -> int:
    try:
        jobs, mxcc, output, flags, sources = parse(argv)
    except (ValueError, OSError) as exc:
        print(f"mxparcc: error: {exc}\n{usage()}", file=sys.stderr)
        return 2

    jobs = min(jobs, len(sources))
    with tempfile.TemporaryDirectory(prefix="mxparcc-") as temp:
        tempdir = Path(temp)
        objects = [tempdir / f"unit-{n:05d}.o" for n in range(len(sources))]

        def compile_one(index: int):
            source = sources[index]
            command = [mxcc, *flags, "-c", source, "-o", str(objects[index])]
            try:
                return index, command, run(command), None
            except OSError as exc:
                return index, command, None, exc

        failed = False
        with ThreadPoolExecutor(max_workers=jobs, thread_name_prefix="mxcc") as pool:
            futures = [pool.submit(compile_one, n) for n in range(len(sources))]
            for future in as_completed(futures):
                index, command, result, error = future.result()
                print(f"[mxparcc {index + 1}/{len(sources)}] {sources[index]}", file=sys.stderr)
                if error:
                    print(f"mxparcc: could not start compiler: {error}", file=sys.stderr)
                    failed = True
                    continue
                if result.stdout:
                    sys.stderr.write(result.stdout)
                    if not result.stdout.endswith("\n"):
                        sys.stderr.write("\n")
                if result.returncode:
                    print(f"mxparcc: compile failed ({result.returncode}): {shlex.join(command)}", file=sys.stderr)
                    failed = True
        if failed:
            return 1

        link = [mxcc, *flags, *(str(obj) for obj in objects), "-o", output]
        try:
            result = run(link)
        except OSError as exc:
            print(f"mxparcc: could not start linker: {exc}", file=sys.stderr)
            return 1
        if result.stdout:
            sys.stderr.write(result.stdout)
        if result.returncode:
            print(f"mxparcc: link failed ({result.returncode}): {shlex.join(link)}", file=sys.stderr)
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
