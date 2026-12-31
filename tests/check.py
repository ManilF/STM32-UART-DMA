"""Build the host replay and check both callbacks against the worked example."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = ["HT(32)   +32 bytes", "IDLE(32) +0 bytes"]


def run_replay():
    with TemporaryDirectory() as directory:
        program = Path(directory) / "replay.exe"
        subprocess.run(
            ["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror",
             ROOT / "simulation" / "replay.c", "-o", program],
            check=True,
        )
        return subprocess.run([program], stdout=subprocess.PIPE, text=True)


def main():
    try:
        result = run_replay()
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Could not build or run the host replay: {error}", file=sys.stderr)
        print("0 passed, 1 failed, 0 skipped")
        return 1

    observed = result.stdout.splitlines()
    if observed != EXPECTED or result.returncode != 0:
        print(f"HT then IDLE: expected {EXPECTED}, exit 0", file=sys.stderr)
        print(f"Observed {observed}, exit {result.returncode}", file=sys.stderr)
        print("0 passed, 1 failed, 0 skipped")
        return 1

    print(result.stdout, end="")
    print("1 passed, 0 failed, 0 skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
