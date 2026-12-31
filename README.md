# STM32 UART circular DMA

In this PC replay, delaying one interrupt makes the application read the same
64 bytes twice. In both runs, 31 bytes arrive, the line goes idle, then 33 more
bytes fill the circular buffer. Only the time of half-transfer service changes.

Run with Python 3.10+ and GCC on your path. No board or downloads are required.

```sh
python tests/check.py
```

```text
31+33 prompt   64 in,  64 out    IDLE(31) +31  HT(32) +1  TC(64) +32  IDLE(64) +0
31+33 delayed  64 in, 128 out    IDLE(31) +31  HT(0) +33  TC(64) +64  IDLE(64) +0
  First extra byte at output[64] = 0x00 during TC(64)
```

The [Python check](tests/check.py) sends numbered bytes to the [C replay](simulation/replay.c).
Each callback reports an endpoint in parentheses. The `+` count tells you how
many bytes the application reads. A pass means all five traces match, including
the duplicate. The check compares callback order, the HT and TC flags at handler
entry, counter values, endpoints and every byte delivered.

## Where the extra copy starts

After the first 31 bytes, the UART reports idle (IDLE). The application reads
slots 0–30. The next byte fills slot 31 and raises the half-transfer flag (HT).

With prompt service, HT delivers that single new byte. With delayed service,
DMA keeps writing until it fills slot 63. The transfer-complete flag (TC) is
now pending too. The DMA counter (`CNDTR`) reloads to 64.

| Delayed callback | CNDTR | Endpoint | Bytes delivered | Total |
| --- | ---: | ---: | --- | ---: |
| IDLE after the first burst | 33 | 31 | 0–30 | 31 |
| HT after reload | 64 | 0 | 31–63 | 64 |
| TC at the same position | 64 | 64 | **0–63 again** | **128** |
| IDLE after the second burst | 64 | 64 | None | 128 |

No byte arrives between HT and TC. In [STM32G4 HAL 1.2.7][uart], HT accepts
the reloaded count because 64 ≤ 64. It reports 64 − 64 = 0. TC starts with a
saved count of zero and updates it only when the counter is below 64. It reports
64 − 0 = 64. Both endpoints describe the same physical slot, but the
[example reader][app] treats the change from 0 to 64 as a full buffer of new data.

Two callbacks alone are harmless in the half-buffer control. HT(32) delivers
32 bytes and IDLE(32) adds zero. With service delayed, 31 + 32 and 31 + 34
also deliver exactly their inputs. In the latter case the 65th byte (0xE5)
replaces slot 0. Both DMA flags are pending but HT and TC agree on endpoint 1.

## What this demonstrates

This repository runs a standalone model. A separate PC test outside this
repository compiled ST's [DMA handler][dma], [two UART callbacks][uart] and
[CubeG4 1.6.3 receive callback][app] with the buffer enlarged from [20 bytes][size]
to 64. All five traces matched the model, including the delivered bytes.

Both tests simulate the registers and signal IDLE after each burst. The CPU
services DMA interrupts before IDLE and takes HT before TC. No writes occur
during a handler. For the delayed 31 + 33 run, both DMA callbacks sample the
counter after reload.
Whether a board reaches that state remains untested.

[dma]: https://github.com/STMicroelectronics/stm32g4xx-hal-driver/blob/f5929f431f9effe45fbe18f5337e4753ced9ac92/Src/stm32g4xx_hal_dma.c#L748-L830
[uart]: https://github.com/STMicroelectronics/stm32g4xx-hal-driver/blob/f5929f431f9effe45fbe18f5337e4753ced9ac92/Src/stm32g4xx_hal_uart.c#L3707-L3774
[app]: https://github.com/STMicroelectronics/STM32CubeG4/blob/d11b194a9f05d1b143d154771f3dbc282c8052a5/Projects/NUCLEO-G474RE/Examples/UART/UART_ReceptionToIdle_CircularDMA/Src/main.c#L355-L408
[size]: https://github.com/STMicroelectronics/STM32CubeG4/blob/d11b194a9f05d1b143d154771f3dbc282c8052a5/Projects/NUCLEO-G474RE/Examples/UART/UART_ReceptionToIdle_CircularDMA/Inc/main.h#L63
