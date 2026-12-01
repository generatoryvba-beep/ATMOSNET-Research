# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

"""Memory-only Thumb-2 subset for synthetic instruction probes."""

from schedule_crc import CRC32_INIT, stm32_crc_word

BASE = 0x08010000
RAM = 0x20000000
RETURN = 0x09000000
MASK = 0xFFFFFFFF
CRC_DR = 0x40023000


def ror(value, shift):
    return ((value >> shift) | (value << (32 - shift))) & MASK


def imm32(first, second):
    imm = ((first & 0x400) << 1) | ((second & 0x7000) >> 4) | (second & 255)
    if imm < 1024:
        byte = imm & 255
        return (byte, byte * 0x10001, byte * 0x1000100, byte * 0x1010101)[imm >> 8]
    return ror(0x80 | (imm & 127), imm >> 7)


def shifted(value, encoding):
    shift = ((encoding >> 12) & 7) * 4 + ((encoding >> 6) & 3)
    kind = (encoding >> 4) & 3
    if kind == 0:
        return (value << shift) & MASK
    if kind == 1:
        return value >> (shift or 32)
    if kind == 2:
        signed = value if value < 0x80000000 else value - (1 << 32)
        return (signed >> (shift or 32)) & MASK
    if not shift:
        raise ValueError("RRX is outside the tested Thumb subset")
    return ror(value, shift)


class Thumb2:
    """Execute a small, tested subset of Thumb-2 in memory."""

    def __init__(self, flash, *, hooks=None):
        self.flash = flash
        self.ram = bytearray(0x20000)
        self.r = [0] * 13 + [RAM + len(self.ram), RETURN | 1, 0]
        self.eq = self.cs = self.lt = False
        self.overflow = False
        self.it = 0
        self.hardware_crc = CRC32_INIT
        self.hooks = hooks or {}

    def read(self, address, width):
        if width == 4 and address in (CRC_DR, CRC_DR + 8):
            return self.hardware_crc if address == CRC_DR else 0
        for base, memory in ((RAM, self.ram), (BASE, self.flash)):
            offset = address - base
            if 0 <= offset <= len(memory) - width:
                return int.from_bytes(memory[offset:offset + width], "little")
        raise ValueError(f"unmapped read at 0x{address:08X}")

    def write(self, address, value, width):
        if width == 4 and address in (CRC_DR, CRC_DR + 8):
            if address == CRC_DR:
                self.hardware_crc = stm32_crc_word(self.hardware_crc, value & MASK)
            elif value & 1:
                self.hardware_crc = CRC32_INIT
            return
        offset = address - RAM
        if not 0 <= offset <= len(self.ram) - width:
            raise ValueError(f"unmapped write at 0x{address:08X}")
        self.ram[offset:offset + width] = (value & ((1 << (8 * width)) - 1)).to_bytes(width, "little")

    def load(self, address, data):
        offset = address - RAM
        if not 0 <= offset <= len(self.ram) - len(data):
            raise ValueError("input does not fit in mapped RAM")
        self.ram[offset:offset + len(data)] = data

    def compare(self, a, b):
        self.eq = a == b
        self.cs = a >= b
        self.lt = (a ^ 0x80000000) < (b ^ 0x80000000)
        self.overflow = bool((a ^ b) & (a ^ (a - b)) & 0x80000000)

    def add_flags(self, a, b, full_result):
        result = full_result & MASK
        self.eq = not result
        self.cs = full_result > MASK
        self.overflow = bool(~(a ^ b) & (a ^ result) & 0x80000000)
        self.lt = bool(result & 0x80000000) != self.overflow

    def condition(self, condition):
        negative = self.lt != self.overflow
        return {
            0: self.eq, 1: not self.eq, 2: self.cs, 3: not self.cs,
            4: negative, 5: not negative, 6: self.overflow, 7: not self.overflow,
            8: self.cs and not self.eq, 9: not self.cs or self.eq,
            10: not self.lt, 11: self.lt, 12: not self.lt and not self.eq, 13: self.lt or self.eq,
        }[condition]

    def stack(self, pop, registers):
        r = self.r
        if not pop:
            r[13] -= 4 * len(registers)
        for i, reg in enumerate(registers):
            address = r[13] + 4 * i
            if pop:
                r[reg] = self.read(address, 4)
            else:
                self.write(address, r[reg], 4)
        if pop:
            r[13] += 4 * len(registers)
        return r[15] & ~1 if pop and 15 in registers else None

    def narrow(self, op, pc, in_it=False):
        r = self.r
        rd, rn, rm = op & 7, (op >> 3) & 7, (op >> 6) & 7
        low = op & 255
        reg = (op >> 8) & 7
        if op & 0xFF00 in (0x4400, 0x4500, 0x4600):
            code = op & 0xFF00
            dest, src = rd | ((op >> 4) & 8), (op >> 3) & 15
            if code == 0x4500:
                self.compare(r[dest], r[src])
            else:
                r[dest] = ((r[dest] if code == 0x4400 else 0) + r[src]) & MASK
        elif op & 0xF800 == 0x0000:  # LSLS immediate
            r[rd] = (r[rn] << ((op >> 6) & 31)) & MASK
        elif op & 0xF800 == 0x0800:  # LSRS immediate
            r[rd] = r[rn] >> (((op >> 6) & 31) or 32)
        elif op & 0xF800 == 0x1800:  # ADD/SUB low-register T1
            operand = rm if op & 0x400 else r[rm]
            left = r[rn]
            if op & 0x200:
                if not in_it:
                    self.compare(left, operand)
                r[rd] = (left - operand) & MASK
            else:
                result = left + operand
                r[rd] = result & MASK
                if not in_it:
                    self.add_flags(left, operand, result)
        elif op & 0xF800 in (0x2000, 0x2800, 0x3000, 0x3800):
            code = op & 0xF800
            if code == 0x2800:
                self.compare(r[reg], low)
            else:
                left = r[reg]
                result = {0x2000: low, 0x3000: left + low, 0x3800: left - low}[code]
                r[reg] = result & MASK
                if not in_it:
                    if code == 0x3800:
                        self.compare(left, low)
                    elif code == 0x3000:
                        self.add_flags(left, low, result)
                    else:
                        self.eq = not low
                        self.lt = self.overflow
        elif op & 0xFFC0 == 0x4000:  # ANDS low registers
            r[rd] &= r[rn]
            if not in_it:
                self.eq = not r[rd]
                self.lt = bool(r[rd] & 0x80000000) != self.overflow
        elif op & 0xFFC0 == 0x4040:
            r[rd] ^= r[rn]
        elif op & 0xFFC0 == 0x4300:
            r[rd] |= r[rn]
        elif op & 0xFFC0 == 0x4080:  # LSLS register
            r[rd] = (r[rd] << (r[rn] & 255)) & MASK
        elif op & 0xFFC0 == 0x4200:  # TST low registers, unshifted
            result = r[rd] & r[rn]
            self.eq = not result
            self.lt = bool(result & 0x80000000) != self.overflow
        elif op & 0xFFC0 == 0x4280:
            self.compare(r[rd], r[rn])
        elif op & 0xFF00 == 0xB200:
            bits = 8 if op & 0x40 else 16
            value = r[rn] & ((1 << bits) - 1)
            r[rd] = (value - (1 << bits) if not op & 0x80 and value >> (bits - 1) else value) & MASK
        elif op & 0xF800 == 0x4800:  # LDR literal
            r[reg] = self.read(((pc + 4) & ~3) + 4 * low, 4)
        elif op & 0xFE00 in (0x5800, 0x5A00, 0x5C00):  # LDR, LDRH, LDRB register
            width = {0x5800: 4, 0x5A00: 2, 0x5C00: 1}[op & 0xFE00]
            r[rd] = self.read((r[rn] + r[rm]) & MASK, width)
        elif op & 0xFE00 in (0x5000, 0x5200, 0x5400):  # STR, STRH, STRB register
            width = {0x5000: 4, 0x5200: 2, 0x5400: 1}[op & 0xFE00]
            self.write((r[rn] + r[rm]) & MASK, r[rd], width)
        elif op & 0xF000 in (0x6000, 0x7000, 0x8000):  # load/store immediate
            width = {0x6000: 4, 0x7000: 1, 0x8000: 2}[op & 0xF000]
            address = r[rn] + width * ((op >> 6) & 31)
            if op & 0x800:
                r[rd] = self.read(address, width)
            else:
                self.write(address, r[rd], width)
        elif op & 0xF000 == 0x9000:  # load/store SP-relative
            address = r[13] + 4 * low
            if op & 0x800:
                r[reg] = self.read(address, 4)
            else:
                self.write(address, r[reg], 4)
        elif op & 0xF000 == 0xA000:
            r[reg] = (r[13] if op & 0x800 else ((pc + 4) & ~3)) + 4 * low
        elif op & 0xFF00 == 0xB000:
            r[13] += 4 * (low & 127) * (-1 if low & 128 else 1)
        elif op & 0xFE00 in (0xB400, 0xBC00):
            pop = (op & 0xFE00) == 0xBC00
            regs = [i for i in range(8) if low & (1 << i)]
            if op & 0x100:
                regs.append(15 if pop else 14)
            target = self.stack(pop, regs)
            if target is not None:
                return target
        elif op & 0xF500 == 0xB100:  # CBZ/CBNZ
            if (r[rd] != 0) == bool(op & 0x800):
                return pc + 4 + (((op >> 3) & 31) | ((op >> 4) & 32)) * 2
        elif op & 0xFF00 == 0xBF00:  # IT, incl. NOP if mask is zero
            self.it = low if low & 15 else 0
        elif op & 0xF000 == 0xD000:
            if self.condition((op >> 8) & 15):
                return pc + 4 + 2 * (low - 256 if low >= 128 else low)
        elif op & 0xF800 == 0xE000:
            delta = op & 2047
            return pc + 4 + 2 * (delta - 2048 if delta >= 1024 else delta)
        elif op == 0x4770:
            return r[14] & ~1
        else:
            raise ValueError(f"unsupported Thumb op {op:04X} at {pc:08X}")
        return pc + 2

    def wide(self, a, b, pc):
        r = self.r
        rn, rd, rt = a & 15, (b >> 8) & 15, (b >> 12) & 15
        if a & 0xF800 == 0xF000 and b & 0x9000 == 0x9000:  # B.W / BL
            sign = (a >> 10) & 1
            i1 = 1 ^ sign ^ ((b >> 13) & 1)
            i2 = 1 ^ sign ^ ((b >> 11) & 1)
            delta = (sign << 24) | (i1 << 23) | (i2 << 22) | ((a & 1023) << 12) | ((b & 2047) << 1)
            if b & 0x4000:
                r[14] = (pc + 4) | 1
            return pc + 4 + delta - (1 << 25 if sign else 0)
        if a & 0xF800 == 0xF000 and b & 0xD000 == 0x8000:  # conditional B.W
            condition = (a >> 6) & 15
            if condition < 14:
                sign = (a >> 10) & 1
                delta = ((b & 0x800) << 8) | ((b & 0x2000) << 5) | ((a & 63) << 12) | ((b & 2047) << 1)
                return pc + 4 + (delta - (1 << 20 if sign else 0) if self.condition(condition) else 0)
        if a & 0xFFF0 == 0xE8D0 and b & 0xFFE0 == 0xF000:  # TBB / TBH
            width = 2 if b & 16 else 1
            base = (pc + 4) if rn == 15 else r[rn]
            return pc + 4 + 2 * self.read(base + width * r[b & 15], width)
        if a in (0xE92D, 0xE8BD):  # STMDB SP! / LDMIA SP!
            target = self.stack(a == 0xE8BD, [i for i in range(16) if b & (1 << i)])
            if target is not None:
                return target
        elif a & 0xFFE0 == 0xE8A0:  # STMIA/LDMIA with write-back
            address = r[rn]
            for reg in range(16):
                if b & (1 << reg):
                    if a & 0x10:
                        r[reg] = self.read(address, 4)
                    else:
                        self.write(address, r[reg], 4)
                    address += 4
            r[rn] = address
        elif a & 0xFBF0 in (0xF100, 0xF1A0):  # ADD.W / SUB.W with modified immediate
            delta = imm32(a, b)
            r[rd] = (r[rn] + (delta if a & 0xFBF0 == 0xF100 else -delta)) & MASK
        elif a & 0xFBF0 == 0xF1B0 and rd == 15:  # CMP.W immediate
            self.compare(r[rn], imm32(a, b))
        elif a & 0xFBF0 == 0xF010:  # ANDS immediate
            result = r[rn] & imm32(a, b)
            if rd != 15:
                r[rd] = result
            self.compare(result, 0)
        elif a & 0xFBFF == 0xF04F:  # MOV.W modified immediate
            r[rd] = imm32(a, b)
        elif a & 0xFBFF == 0xF06F:  # MVN.W modified immediate
            r[rd] = imm32(a, b) ^ MASK
        elif a & 0xFBF0 == 0xF040:  # ORR.W immediate
            r[rd] = r[rn] | imm32(a, b)
        elif a & 0xFBF0 == 0xF080:  # EOR.W immediate
            r[rd] = r[rn] ^ imm32(a, b)
        elif a & 0xFBF0 == 0xF000:  # AND.W immediate
            r[rd] = r[rn] & imm32(a, b)
        elif a & 0xFBF0 == 0xF240:  # MOVW
            r[rd] = (rn << 12) | ((a & 0x400) << 1) | ((b & 0x7000) >> 4) | (b & 255)
        elif a & 0xFBF0 in (0xF200, 0xF2A0):  # ADDW / SUBW
            delta = ((a & 0x400) << 1) | ((b & 0x7000) >> 4) | (b & 255)
            r[rd] = (r[rn] + (delta if a & 0xFBF0 == 0xF200 else -delta)) & MASK
        elif a in (0xFA1F, 0xFA5F) and b & 0xF0F0 == 0xF080:  # UXTH.W / UXTB.W
            r[rd] = r[b & 15] & (0xFFFF if a == 0xFA1F else 255)
        elif a & 0xFFF0 == 0xFAB0 and b & 0xF0F0 == 0xF080 and (b & 15) == rn:  # CLZ
            r[rd] = 32 - r[rn].bit_length()
        elif a & 0xFFF0 == 0xFB00 and b & 0x00F0 == 0:  # MUL / MLA
            r[rd] = (r[rn] * r[b & 15] + (0 if rt == 15 else r[rt])) & MASK
        elif a & 0xFFF0 == 0xFBA0 and b & 0x00F0 == 0:  # UMULL
            result = r[rn] * r[b & 15]
            r[rt], r[rd] = result & MASK, result >> 32
        elif a & 0xFFF0 == 0xFB80 and b & 0x00F0 == 0:  # SMULL
            left, right = (value - (1 << 32) if value & (1 << 31) else value
                           for value in (r[rn], r[b & 15]))
            result = left * right
            r[rt], r[rd] = result & MASK, (result >> 32) & MASK
        elif a & 0xFFF0 == 0xFA00 and b & 0xF0F0 == 0xF000:  # LSL.W by register
            r[rd] = (r[rn] << (r[b & 15] & 255)) & MASK
        elif a == 0xEA4F:  # MOV with shift
            r[rd] = shifted(r[b & 15], b)
        elif a & 0xFFF0 == 0xEA40:  # ORR with shift
            r[rd] = r[rn] | shifted(r[b & 15], b)
        elif a & 0xFFF0 == 0xEA50:  # ORRS, unshifted register
            if b & 0x70F0:
                raise ValueError(f"shifted ORRS outside tested subset at {pc:08X}")
            result = r[rn] | r[b & 15]
            r[rd] = result
            self.eq = not result
            self.lt = bool(result & 0x80000000) != self.overflow
        elif a & 0xFFF0 == 0xEA80:  # EOR.W with shift
            r[rd] = r[rn] ^ shifted(r[b & 15], b)
        elif a & 0xFFF0 == 0xEA90 and b & 0x7FF0 == 0x0F00:  # TEQ, unshifted register
            result = r[rn] ^ r[b & 15]
            self.eq = not result
            self.lt = bool(result & 0x80000000) != self.overflow
        elif a & 0xFFF0 in (0xEB00, 0xEBA0):  # ADD.W / SUB.W with shift
            term = shifted(r[b & 15], b)
            r[rd] = (r[rn] + (term if a & 0xFFF0 == 0xEB00 else -term)) & MASK
        elif a & 0xFFF0 == 0xEBC0:  # RSB.W with shift
            r[rd] = (shifted(r[b & 15], b) - r[rn]) & MASK
        elif a & 0xFFF0 == 0xF360:  # BFI
            lsb = ((b >> 12) & 7) * 4 + ((b >> 6) & 3)
            mask = ((1 << ((b & 31) - lsb + 1)) - 1) << lsb
            r[rd] = (r[rd] & ~mask) | ((r[rn] << lsb) & mask)
        elif a & 0xFFF0 == 0xF3C0:  # UBFX
            lsb = ((b >> 12) & 7) * 4 + ((b >> 6) & 3)
            r[rd] = (r[rn] >> lsb) & ((1 << ((b & 31) + 1)) - 1)
        elif a & 0xFFE0 in (0xF800, 0xF820) and b & 0x800:  # LDR/STR byte or halfword, indexed
            indexed = r[rn] + ((b & 255) if b & 0x200 else -(b & 255))
            address = indexed if b & 0x400 else r[rn]
            width = 2 if a & 0x20 else 1
            if a & 0x10:
                r[rt] = self.read(address, width)
            else:
                self.write(address, r[rt], width)
            if b & 0x100:
                r[rn] = indexed
        elif a & 0xFFE0 in (0xF800, 0xF820) and b & 0x0FC0 == 0:  # LDR/STR byte or halfword, register
            address = (r[rn] + (r[b & 15] << ((b >> 4) & 3))) & MASK
            width = 2 if a & 0x20 else 1
            if a & 0x10:
                r[rt] = self.read(address, width)
            else:
                self.write(address, r[rt], width)
        elif a == 0xF8DF:  # LDR literal
            r[rt] = self.read(((pc + 4) & ~3) + (b & 4095), 4)
        elif a & 0xFFF0 in (0xF890, 0xF8B0, 0xF8D0):  # LDRB/H/W immediate
            width = {0xF890: 1, 0xF8B0: 2, 0xF8D0: 4}[a & 0xFFF0]
            r[rt] = self.read(r[rn] + (b & 4095), width)
        elif a & 0xFFF0 == 0xF9B0:  # LDRSH immediate
            value = self.read(r[rn] + (b & 4095), 2)
            r[rt] = (value - 0x10000 if value & 0x8000 else value) & MASK
        elif a & 0xFFF0 in (0xF880, 0xF8A0, 0xF8C0):  # STRB/H/W immediate
            width = {0xF880: 1, 0xF8A0: 2, 0xF8C0: 4}[a & 0xFFF0]
            self.write(r[rn] + (b & 4095), r[rt], width)
        elif a & 0xFFE0 == 0xF840 and b & 0x800:  # LDR/STR word, indexed
            indexed = r[rn] + ((b & 255) if b & 0x200 else -(b & 255))
            address = indexed if b & 0x400 else r[rn]
            if a & 0x10:
                r[rt] = self.read(address, 4)
            else:
                self.write(address, r[rt], 4)
            if b & 0x100:
                r[rn] = indexed
            if a & 0x10 and rt == 15:
                return r[15] & ~1
        elif a & 0xFFF0 == 0xF850 and b & 0x0FC0 == 0:  # LDR register
            r[rt] = self.read((r[rn] + (r[b & 15] << ((b >> 4) & 3))) & MASK, 4)
            if rt == 15:
                return r[15] & ~1
        else:
            raise ValueError(f"unsupported Thumb-2 op {a:04X} {b:04X} at {pc:08X}")
        return pc + 4

    def run(self, start, end=RETURN, limit=90000):
        pc = start
        for _ in range(limit):
            if pc == end:
                return
            if pc in self.hooks:
                self.hooks[pc](self)
                pc = self.r[14] & ~1
                continue
            op = self.read(pc, 2)
            wide = op >> 11 in (29, 30, 31)
            in_it = bool(self.it)
            if in_it:
                execute = self.condition(self.it >> 4)
                self.it = (self.it & 0xE0) | ((self.it << 1) & 0x1F) if self.it & 7 else 0
                if not execute:
                    pc += 4 if wide else 2
                    continue
            if wide:
                pc = self.wide(op, self.read(pc + 2, 2), pc)
            else:
                pc = self.narrow(op, pc, in_it)
        raise ValueError(f"instruction budget exhausted at 0x{pc:08X}")
