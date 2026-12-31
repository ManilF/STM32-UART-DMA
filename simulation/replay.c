#include <stdio.h>

enum { CAPACITY = 64 };
_Static_assert(CAPACITY % 2 == 0, "This example requires two equal halves");

/* Size is the endpoint reported by the callback, in the range 0..CAPACITY. */
static unsigned advance(unsigned previous, unsigned size)
{
    if (size < previous)
        return CAPACITY - previous + size;
    return size - previous;
}

int main(void)
{
    const unsigned half_transfer = CAPACITY / 2;
    const unsigned idle = half_transfer;  /* no bytes arrived between callbacks */

    unsigned first = advance(0, half_transfer);
    unsigned second = advance(half_transfer, idle);

    printf("HT(%u)   +%u bytes\n", half_transfer, first);
    printf("IDLE(%u) +%u bytes\n", idle, second);
    return first == 32 && second == 0 ? 0 : 1;
}
