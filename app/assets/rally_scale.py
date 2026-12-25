"""Optional nearest-neighbour scaling for the 800 x 480 P4 display."""

import micropython


def expand(source, output):
    # The native loop uses unchecked pointers, so enforce its dimensions here.
    if len(source) != 320 * 192 * 2 or len(output) != 800 * 480 * 2:
        raise ValueError("Unexpected frame size")
    _expand(source, output)


@micropython.viper
def _expand(source, output):
    src = ptr32(source)
    dst = ptr32(output)
    i = 0
    j = 0
    for y in range(192):
        # Four source pixels become ten, written as five aligned RGB565 pairs.
        repeats = 3 - (y & 1)
        for x in range(80):
            ab = src[i]
            cd = src[i + 1]
            i += 2
            aa = (ab & 65535) | (ab << 16)
            bc = ((ab >> 16) & 65535) | (cd << 16)
            cc = (cd & 65535) | (cd << 16)
            dd = ((cd >> 16) & 65535) | (cd & -65536)
            k = j
            for r in range(repeats):
                dst[k] = aa
                dst[k + 1] = ab
                dst[k + 2] = bc
                dst[k + 3] = cc
                dst[k + 4] = dd
                k += 400
            j += 5
        j += (repeats - 1) * 400
