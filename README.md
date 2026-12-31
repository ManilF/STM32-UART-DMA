# STM32 UART circular DMA

32 bytes arrive in a 64-byte circular buffer. DMA raises a half-transfer interrupt (HT), then the UART line goes idle (IDLE). Both callbacks report position 32. How many bytes should the application read?

Run the host replay with Python 3.10 or newer and GCC on your path. No board is needed.

```sh
python tests/check.py
```

```text
HT(32)   +32 bytes
IDLE(32) +0 bytes
1 passed, 0 failed, 0 skipped
```

The first callback covers slots 0 through 31. No bytes arrive between callbacks, so the second adds nothing. Treating each position as a fresh byte count would deliver the same 32 bytes twice.

[ST’s CubeG4 example](https://github.com/STMicroelectronics/STM32CubeG4/blob/v1.6.3/Projects/NUCLEO-G474RE/Examples/UART/UART_ReceptionToIdle_CircularDMA/Src/main.c#L325-L408) uses a 20-byte buffer. [This C replay](simulation/replay.c) uses 64 and supplies both positions directly. [The check](tests/check.py) compiles the replay in a fresh directory and compares its output with the two counts above. This example tests the arithmetic only.
