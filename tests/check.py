"""Build the host replay and check which bytes each callback delivers."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
HT, TC = 0x04, 0x02  # Channel 1 DMA flags at handler entry
DATA = bytes(range(64)) + b"\xe5"  # Byte 65 replaces slot 0 and exercises bits 6 and 7.


class Callback(NamedTuple):
    kind: str
    flags: int
    remaining: int  # DMA counter (CNDTR)
    size: int  # endpoint reported by the HAL
    data: bytes  # bytes delivered by the application

    @property
    def header(self) -> tuple[str, int, int, int]:
        return self.kind, self.flags, self.remaining, self.size


# Each key specifies when the CPU services DMA and how many bytes arrive per burst.
PREFIX = Callback("IDLE", 0, remaining=33, size=31, data=DATA[:31])
END = Callback("IDLE", 0, remaining=64, size=64, data=b"")
CASES = {
    ("prompt", (32,)): [
        Callback("HT", HT, remaining=32, size=32, data=DATA[:32]),
        Callback("IDLE", 0, remaining=32, size=32, data=b""),
    ],
    ("prompt", (31, 33)): [
        PREFIX,
        Callback("HT", HT, remaining=32, size=32, data=DATA[31:32]),
        Callback("TC", TC, remaining=64, size=64, data=DATA[32:64]),
        END,
    ],
    ("delayed", (31, 33)): [
        PREFIX,
        Callback("HT", HT | TC, remaining=64, size=0, data=DATA[31:64]),
        Callback("TC", TC, remaining=64, size=64, data=DATA[:64]),  # the entire input again
        END,
    ],
    ("delayed", (31, 32)): [
        PREFIX,
        Callback("HT", HT, remaining=1, size=63, data=DATA[31:63]),
        Callback("IDLE", 0, remaining=1, size=63, data=b""),
    ],
    ("delayed", (31, 34)): [
        PREFIX,
        Callback("HT", HT | TC, remaining=63, size=1, data=DATA[31:65]),
        Callback("TC", TC, remaining=63, size=1, data=b""),
        Callback("IDLE", 0, remaining=63, size=1, data=b""),
    ],
}


def hex_bursts(lengths: tuple[int, ...]) -> list[str]:
    """One command-line argument per burst. Each new burst resumes the same input."""
    bursts = []
    start = 0
    for length in lengths:
        stop = start + length
        if length <= 0 or stop > len(DATA):
            raise ValueError(f"cannot supply bursts {lengths} from {len(DATA)} bytes")
        bursts.append(DATA[start:stop].hex())
        start = stop
    return bursts


def replay(program: Path, service: str, lengths: tuple[int, ...]) -> list[Callback]:
    command = [program, service, *hex_bursts(lengths)]
    output = subprocess.check_output(command, text=True, timeout=5)
    events = []
    for line in output.splitlines():
        kind, flags, remaining, size, *data = line.split()
        payload = bytes.fromhex(" ".join(data))
        events.append(Callback(kind, int(flags), int(remaining), int(size), payload))
    return events


def mismatch(expected: list[Callback], observed: list[Callback]) -> str | None:
    if len(observed) != len(expected):
        return f"expected {len(expected)} callbacks, got {len(observed)}"
    for i, (want, got) in enumerate(zip(expected, observed, strict=True), start=1):
        if want.header != got.header:
            return (
                f"callback {i} expected (event, flags, CNDTR, Size) {want.header}, "
                f"got {got.header}"
            )
        if want.data != got.data:
            return f"callback {i} expected bytes {want.data.hex()}, got {got.data.hex()}"
    return None


def report(name: str, sent: int, events: list[Callback]) -> None:
    delivered = 0
    trace = []
    first_extra = None
    for event in events:
        label = f"{event.kind}({event.size})"
        count = len(event.data)
        trace.append(f"{label} +{count}")
        if delivered <= sent < delivered + count:
            byte = event.data[sent - delivered]
            first_extra = f"output[{sent}] = 0x{byte:02x} during {label}"
        delivered += count
    print(f"{name:<14} {sent:2} in, {delivered:3} out    {'  '.join(trace)}")
    if first_extra:
        print(f"  First extra byte at {first_extra}")


def main() -> int:
    passed = 0
    if len(CASES) != 5:
        sys.exit("Expected five distinct replay cases")
    with TemporaryDirectory() as directory:
        program = Path(directory) / "replay.exe"
        flags = ["-std=c11", "-Wall", "-Wextra", "-Werror"]
        source = ROOT / "simulation" / "replay.c"
        subprocess.run(["gcc", *flags, source, "-o", program], check=True)

        print("Host replay (a pass means the trace matched, including the duplicate)")
        for (service, lengths), expected in CASES.items():
            name = "+".join(map(str, lengths)) + " " + service
            observed = replay(program, service, lengths)
            error = mismatch(expected, observed)
            if error:
                print(f"{name} {error}", file=sys.stderr)
                continue
            report(name, sum(lengths), observed)
            passed += 1

    failed = len(CASES) - passed
    print(f"{passed} passed, {failed} failed, 0 skipped")
    return int(failed != 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Could not build or run the host replay. {error}")
