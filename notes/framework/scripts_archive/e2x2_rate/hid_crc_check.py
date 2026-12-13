"""The CRC of the E2x2's HID frames as two published descriptions give it (framework_plan.md, Section 66.2), compared on
random frames: toppingctl's PROTOCOL.md [U1] (CRC-16, reflected polynomial 0xA001, initial value 0, over bytes 0 to
10, XOR 0x785A) and the hid-topping series [U2] (CRC-16/MODBUS: the same polynomial, initial value 0xFFFF, over bytes 2
to 10). Each frame starts with the header 22 33 20 01 01 and has six random bytes (group, parameter, value). Prints
the count of frames on which the two agree.

    python hid_crc_check.py"""
import random

HEADER = bytes([0x22, 0x33, 0x20, 0x01, 0x01])  # [U1], "Frame"; [U2], the frame comment of the v4 patch


def crc16(data, init):
    """CRC-16 with the reflected polynomial 0xA001 (that of CRC-16/MODBUS) from the initial value `init`."""
    c = init
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c


def main():
    random.seed(1)
    trials, same = 10000, 0
    for _ in range(trials):
        f = HEADER + bytes(random.randrange(256) for _ in range(6))
        a = crc16(f[0:11], 0) ^ 0x785A  # [U1]
        b = crc16(f[2:11], 0xFFFF)  # [U2]
        same += a == b
    print(f"frames where the two descriptions agree: {same} of {trials}")


if __name__ == "__main__":
    main()
