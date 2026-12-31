/* Replay UART bursts on a PC and print every byte the application takes from the DMA ring. */
#include <ctype.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

enum { CAPACITY = 64 };
_Static_assert(CAPACITY % 2 == 0, "This example requires two equal halves");

/* Channel 1 flags in the STM32G4 DMA interrupt status register. */
enum { HT = 0x04, TC = 0x02 };

struct receiver {
    unsigned char ring[CAPACITY];
    unsigned remaining;  /* DMA counter (CNDTR), reloaded at the end of the ring */
    unsigned pending;    /* DMA flags waiting for the CPU */
    unsigned previous;   /* last endpoint the application processed */
};

static void dma_write(struct receiver *rx, unsigned char byte)
{
    rx->ring[CAPACITY - rx->remaining] = byte;
    rx->remaining--;
    if (rx->remaining == CAPACITY / 2)
        rx->pending |= HT;
    if (rx->remaining == 0) {
        rx->pending |= TC;
        rx->remaining = CAPACITY;
    }
}

/* Size is the endpoint reported by the callback, in the range 0..CAPACITY. */
static unsigned advance(unsigned previous, unsigned size)
{
    if (size < previous)
        return CAPACITY - previous + size;
    return size - previous;
}

/* Trace the HT/TC bits at handler entry and the bytes the application reads. */
static void deliver(struct receiver *rx, const char *event, unsigned flags, unsigned size)
{
    unsigned count = advance(rx->previous, size);
    printf("%s %u %u %u", event, flags, rx->remaining, size);
    for (unsigned i = 0; i < count; i++) {
        unsigned slot = (rx->previous + i) % CAPACITY;
        printf(" %02x", (unsigned)rx->ring[slot]);
    }
    putchar('\n');
    rx->previous = size;
}

/* At reload, HAL 1.2.7 reports endpoint 0 for HT and CAPACITY for TC and IDLE. */
static unsigned tc_or_idle_position(const struct receiver *rx)
{
    if (rx->remaining == CAPACITY)
        return CAPACITY;
    return CAPACITY - rx->remaining;
}

static void serve_dma(struct receiver *rx)
{
    /* Each handler entry clears one flag before its callback. HT takes priority. */
    while (rx->pending) {
        unsigned flags = rx->pending;
        if (flags & HT) {
            rx->pending &= ~(unsigned)HT;
            deliver(rx, "HT", flags, CAPACITY - rx->remaining);
        } else {
            rx->pending &= ~(unsigned)TC;
            deliver(rx, "TC", flags, tc_or_idle_position(rx));
        }
    }
}

/* Reject a missing digit, whitespace or a sign before scanning one hex pair. */
static bool read_byte(const char *hex, unsigned char *byte)
{
    if (!isxdigit((unsigned char)hex[0]) || !isxdigit((unsigned char)hex[1]))
        return false;
    return sscanf(hex, "%2hhx", byte) == 1;
}

static bool receive_burst(struct receiver *rx, const char *hex, bool delayed)
{
    if (!*hex)
        return false;
    for (; *hex; hex += 2) {
        unsigned char byte;
        if (!read_byte(hex, &byte))
            return false;

        dma_write(rx, byte);
        if (!delayed)
            serve_dma(rx);
    }
    return true;
}

int main(int argc, char **argv)
{
    bool prompt = argc >= 3 && strcmp(argv[1], "prompt") == 0;
    bool delayed = argc >= 3 && strcmp(argv[1], "delayed") == 0;
    if (!prompt && !delayed) {
        fprintf(stderr, "usage: replay prompt|delayed HEX_BURST...\n");
        return 1;
    }
    struct receiver rx = { .remaining = CAPACITY };

    for (int burst = 2; burst < argc; burst++) {
        if (!receive_burst(&rx, argv[burst], delayed)) {
            fprintf(stderr, "Expected a nonempty burst of hex byte pairs\n");
            return 1;
        }
        /* Both runs have the same idle boundaries, with DMA served first. */
        serve_dma(&rx);
        deliver(&rx, "IDLE", rx.pending, tc_or_idle_position(&rx));
    }
    return 0;
}
