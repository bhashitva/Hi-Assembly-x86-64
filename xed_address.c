/* Batch formatter and assembler for repeated EVEX forms with a varying address.
   The fixed instruction is obtained from a Hindi form by the regular codec.
   Address fields are translated individually, including ignored SIB bits. */
#include "xed-interface.h"
#include "xed-operand-accessors.h"
#include <stdint.h>
#include <string.h>

#ifdef _WIN32
#define PUBLIC __declspec(dllexport)
#else
#define PUBLIC __attribute__((visibility("default")))
#endif

typedef struct {
    const char *selector, *before, *after, *suffix;
    const char *registers[66], *digit[10];
    unsigned char header[5], tail[8], reg_bits, tail_len;
    int form, tuple;
} AddressLayout;

PUBLIC int hindi_address_version(void) {
    return 2;
}

static unsigned field(const xed_decoded_inst_t *ins, xed_operand_enum_t name) {
    unsigned result = 0;
    xed3_get_generic_operand(ins, name, &result);
    return result;
}

static int get_instruction(xed_decoded_inst_t *ins, const unsigned char *data, int size) {
    const xed_state_t state = {XED_MACHINE_MODE_LONG_64, XED_ADDRESS_WIDTH_64b};
    xed_decoded_inst_zero_set_mode(ins, &state);
    xed_decoded_inst_set_input_chip(ins, XED_CHIP_ALL);
    return xed_decode(ins, data, size) == XED_ERROR_NONE;
}

static int emit(char **out, const char *limit, const char *s) {
    const size_t len = strlen(s);
    if ((size_t)(limit - *out) < len) return 0;
    memcpy(*out, s, len);
    *out += len;
    return 1;
}

static int integer(const AddressLayout *layout, char **out, const char *limit, uint64_t value) {
    int digits[20], count = 0;
    do {
        digits[count++] = (int)(value % 10);
        value /= 10;
    } while (value);
    while (count) if (!emit(out, limit, layout->digit[digits[--count]])) return 0;
    return 1;
}

static int register_number(int reg) {
    if (reg == XED_REG_INVALID) return -1;
    if (reg == XED_REG_RIP) return 64;
    if (reg == XED_REG_EIP) return 65;
    if (reg >= XED_REG_RAX && reg <= XED_REG_R31) return reg - XED_REG_RAX;
    if (reg >= XED_REG_EAX && reg <= XED_REG_R31D) return 32 + reg - XED_REG_EAX;
    return -2;
}

static int disassemble_general(const AddressLayout *layout, const unsigned char *data, int size,
                               char *text, int capacity) {
    const unsigned char *end = data + size;
    char *out = text, *limit = text + capacity;
    while (data < end) {
        xed_decoded_inst_t ins;
        if (!get_instruction(&ins, data, (int)(end - data)) ||
            (int)xed_decoded_inst_get_iform_enum(&ins) != layout->form) return -1;
        data += xed_decoded_inst_get_length(&ins);
        int base = register_number(xed_decoded_inst_get_base_reg(&ins, 0));
        int index = register_number(xed_decoded_inst_get_index_reg(&ins, 0));
        if (base < -1 || index < -1 || index >= 64) return -1;
        int addr32 = xed_decoded_inst_get_memop_address_width(&ins, 0) == 32;
        int disp_size = field(&ins, XED_OPERAND_DISP_WIDTH) / 8;
        int sib = field(&ins, XED_OPERAND_HAS_SIB) ? 1 + field(&ins, XED_OPERAND_SIBSCALE) : 0;
        int ext = field(&ins, XED_OPERAND_REXB) | (field(&ins, XED_OPERAND_REXX) << 1)
                | (field(&ins, XED_OPERAND_REXB4) << 2) | (field(&ins, XED_OPERAND_REXX4) << 3);
        int64_t offset = xed_decoded_inst_get_memory_displacement(&ins, 0);
        if (!emit(&out, limit, layout->selector) || !emit(&out, limit, ".") ||
            !integer(layout, &out, limit, disp_size) || !emit(&out, limit, ".") ||
            !integer(layout, &out, limit, sib) || !emit(&out, limit, ".") ||
            !integer(layout, &out, limit, ext) || !emit(&out, limit, layout->suffix)) return -1;
        if (base == -1 && index == -1 && addr32 && !emit(&out, limit, "पता-३२ ")) return -1;
        if (!emit(&out, limit, layout->before)) return -1;
        if (base >= 0 && !emit(&out, limit, layout->registers[base])) return -1;
        if (index >= 0) {
            if (base >= 0 && !emit(&out, limit, " + ")) return -1;
            if (!emit(&out, limit, layout->registers[index])) return -1;
            if (sib != 1 || base < 0) {
                if (!emit(&out, limit, "*") || !integer(layout, &out, limit, 1 << (sib - 1))) return -1;
            }
        }
        if (base < 0 && index < 0 && addr32) offset = (uint32_t)offset;
        if (offset || (base < 0 && index < 0)) {
            if (base >= 0 || index >= 0) {
                if (!emit(&out, limit, offset < 0 ? " - " : " + ")) return -1;
            } else if (offset < 0 && !emit(&out, limit, "-")) return -1;
            if (!integer(layout, &out, limit, offset < 0 ? -offset : offset)) return -1;
        }
        if (!emit(&out, limit, layout->after)) return -1;
    }
    return (int)(out - text);
}

static int consume(const char **p, const char *s) {
    size_t n = strlen(s);
    if (strncmp(*p, s, n)) return 0;
    *p += n;
    return 1;
}

static int64_t read_number(const AddressLayout *layout, const char **p) {
    int64_t result = 0;
    int digits = 0;
    for (;;) {
        int i;
        for (i = 0; i < 10; ++i) if (consume(p, layout->digit[i])) break;
        if (i == 10) break;
        result = result * 10 + i;
        if (++digits > 10) return -1;
    }
    return digits ? result : -1;
}

static int read_register(const AddressLayout *layout, const char **p) {
    int best = -1;
    size_t len = 0;
    for (int i = 0; i < 66; i++) {
        const char *name = layout->registers[i];
        size_t n = strlen(name);
        if (n > len && !strncmp(*p, name, n)) {
            len = n;
            best = i;
        }
    }
    *p += len;
    return best;
}

static int assemble_general(const AddressLayout *layout, const char *text,
                            unsigned char *output, int capacity) {
    unsigned char *start = output;
    while (*text) {
        if (!consume(&text, layout->selector) || !consume(&text, ".")) return -1;
        int64_t width = read_number(layout, &text);
        if (!consume(&text, ".")) return -1;
        int64_t sib = read_number(layout, &text);
        if (!consume(&text, ".")) return -1;
        int64_t ext = read_number(layout, &text);
        if ((width != 0 && width != 1 && width != 4) || sib < 0 || sib > 4 || ext < 0 || ext > 15 ||
            !consume(&text, layout->suffix)) return -1;
        int addr32 = consume(&text, "पता-३२ ");
        if (!consume(&text, layout->before)) return -1;
        int base = read_register(layout, &text);
        int index = -1, scale = 1;
        if (base >= 0) {
            if (*text == '*') {
                index = base;
                base = -1;
            } else if (!strncmp(text, " + ", 3)) {
                const char *next = text + 3;
                index = read_register(layout, &next);
                if (index >= 0) text = next;
            }
        }
        if (index >= 0 && consume(&text, "*")) scale = (int)read_number(layout, &text);
        if (base >= 0 || index >= 0) addr32 = base == 65 || (base >= 32 && base < 64) || index >= 32;
        int64_t delta = 0;
        if (base < 0 && index < 0) {
            int neg = consume(&text, "-");
            delta = read_number(layout, &text);
            if (delta < 0) return -1;
            if (neg) delta = -delta;
        } else if (!strncmp(text, " - ", 3) || !strncmp(text, " + ", 3)) {
            int neg = text[1] == '-';
            text += 3;
            delta = read_number(layout, &text);
            if (delta < 0) return -1;
            if (neg) delta = -delta;
        }
        if (!consume(&text, layout->after) || output - start + 15 > capacity) return -1;
        if (delta < INT32_MIN || delta > (addr32 ? (int64_t)UINT32_MAX : INT32_MAX)) return -1;
        if (addr32 && delta > INT32_MAX) delta -= (int64_t)1 << 32;
        int ip = base >= 64;
        if (index >= 64 || (index >= 0 && (!sib || scale != (1 << (sib - 1))))) return -1;
        if ((base < 0 && !sib) || (ip && sib) || ((ip || base < 0) && width != 4)) return -1;
        if (width == 0 && (delta || (base & 7) == 5)) return -1;
        int64_t encoded = delta;
        if (width == 1) {
            if (!layout->tuple || delta % layout->tuple) return -1;
            encoded = delta / layout->tuple;
            if (encoded < -128 || encoded > 127) return -1;
        }
        unsigned char *p = output;
        if (addr32) *p++ = 0x67;
        memcpy(p, layout->header, 5);
        p[1] = (unsigned char)((p[1] & 0x97) | ((~ext & 3) << 5) | ((ext & 4) << 1));
        p[2] = (unsigned char)((p[2] & 0xfb) | ((~ext & 8) >> 1));
        p += 5;
        int mod = base < 0 || ip || !width ? 0 : width == 1 ? 0x40 : 0x80;
        int rm = ip || base < 0 ? 5 : base & 7;
        *p++ = (unsigned char)(mod | layout->reg_bits | (sib ? 4 : rm));
        if (sib) *p++ = (unsigned char)(((sib - 1) << 6) | ((index < 0 ? 4 : index & 7) << 3) | rm);
        if (p - output + width + layout->tail_len > 15) return -1;
        for (int i = 0; i < width; ++i) *p++ = (unsigned char)((uint64_t)encoded >> (8 * i));
        memcpy(p, layout->tail, layout->tail_len);
        p += layout->tail_len;
        xed_decoded_inst_t check;
        if (!get_instruction(&check, output, (int)(p - output)) ||
            (int)xed_decoded_inst_get_iform_enum(&check) != layout->form ||
            xed_decoded_inst_get_length(&check) != p - output ||
            register_number(xed_decoded_inst_get_base_reg(&check, 0)) != base ||
            register_number(xed_decoded_inst_get_index_reg(&check, 0)) != index ||
            xed_decoded_inst_get_memop_address_width(&check, 0) != (addr32 ? 32 : 64) ||
            xed_decoded_inst_get_memory_displacement(&check, 0) != delta) return -1;
        output = p;
    }
    return (int)(output - start);
}

/* A block with only disp32 changing has a single XED operand layout. Decode
   the fixed part once, then format and parse the actual Hindi offset on every
   line. Any change in the other bytes or in the text uses the general codec. */
typedef struct {
    unsigned char bytes[15];
    char prefix[512];
    int length, position, prefix_size, suffix_size, absolute, unsigned_offset;
} FixedAddress;

static int fixed_address(const AddressLayout *layout, const unsigned char *data, int size,
                         FixedAddress *fixed) {
    xed_decoded_inst_t ins;
    if (!get_instruction(&ins, data, size) || field(&ins, XED_OPERAND_DISP_WIDTH) != 32)
        return 0;
    fixed->length = xed_decoded_inst_get_length(&ins);
    fixed->position = field(&ins, XED_OPERAND_POS_DISP);
    if (fixed->position + 4 > fixed->length || fixed->length > size) return 0;
    memcpy(fixed->bytes, data, fixed->length);
    memset(fixed->bytes + fixed->position, 0, 4);
    fixed->absolute = xed_decoded_inst_get_base_reg(&ins, 0) == XED_REG_INVALID &&
                      xed_decoded_inst_get_index_reg(&ins, 0) == XED_REG_INVALID;
    fixed->unsigned_offset = fixed->absolute && xed_decoded_inst_get_memop_address_width(&ins, 0) == 32;
    int n = disassemble_general(layout, fixed->bytes, fixed->length, fixed->prefix, sizeof(fixed->prefix));
    fixed->suffix_size = (int)strlen(layout->after);
    fixed->prefix_size = n - fixed->suffix_size - (fixed->absolute ? 3 : 0);
    return fixed->prefix_size > 0;
}

static char *write_number(char *p, uint64_t value) {
    char digits[20];
    int count = 0;
    do {
        digits[count++] = (char)(value % 10);
        value /= 10;
    } while (value);
    while (count) {
        *p++ = (char)0xe0;
        *p++ = (char)0xa5;
        *p++ = (char)(0xa6 + digits[--count]);
    }
    return p;
}

PUBLIC int hindi_address_dis(const AddressLayout *layout, const unsigned char *data, int size,
                             char *text, int capacity) {
    FixedAddress fixed;
    if (size < 512 || !fixed_address(layout, data, size, &fixed) || size % fixed.length)
        return disassemble_general(layout, data, size, text, capacity);
    int tail = fixed.length - fixed.position - 4;
    char *out = text;
    for (int i = 0; i < size; i += fixed.length) {
        const unsigned char *row = data + i;
        if (memcmp(row, fixed.bytes, fixed.position) ||
            (tail && memcmp(row + fixed.position + 4, fixed.bytes + fixed.position + 4, tail)))
            return disassemble_general(layout, data, size, text, capacity);
        if (capacity - (out - text) < fixed.prefix_size + fixed.suffix_size + 33)
            return disassemble_general(layout, data, size, text, capacity);
        memcpy(out, fixed.prefix, fixed.prefix_size);
        out += fixed.prefix_size;
        uint32_t value;
        memcpy(&value, row + fixed.position, 4);
        int negative = !fixed.unsigned_offset && value > INT32_MAX;
        if (value || fixed.absolute) {
            if (!fixed.absolute) *out++ = ' ';
            if (negative) *out++ = '-';
            else if (!fixed.absolute) *out++ = '+';
            if (!fixed.absolute) *out++ = ' ';
            out = write_number(out, negative ? 0u - value : value);
        }
        memcpy(out, layout->after, fixed.suffix_size);
        out += fixed.suffix_size;
    }
    return (int)(out - text);
}

static int read_offset(const char **text, int absolute, int unsigned_offset, uint32_t *result) {
    const unsigned char *p = (const unsigned char *)*text;
    if (!absolute && *p == ']') {
        *result = 0;
        return 1;
    }
    if (!absolute && *p++ != ' ') return 0;
    int negative = *p == '-';
    if (negative) ++p;
    else if (!absolute && *p++ != '+') return 0;
    if (!absolute && *p++ != ' ') return 0;
    uint64_t value = 0;
    int count = 0;
    while (p[0] == 0xe0 && p[1] == 0xa5 && p[2] >= 0xa6 && p[2] <= 0xaf) {
        value = value * 10 + (p[2] - 0xa6);
        p += 3;
        if (++count > 10) return 0;
    }
    if (!count || value > (negative ? 2147483648u : unsigned_offset ? UINT32_MAX : INT32_MAX))
        return 0;
    *result = negative ? 0u - (uint32_t)value : (uint32_t)value;
    *text = (const char *)p;
    return 1;
}

PUBLIC int hindi_address_asm(const AddressLayout *layout, const char *text,
                             unsigned char *output, int capacity) {
    char first[512];
    int n = 0;
    while (n < (int)sizeof(first) - 1 && text[n] && text[n] != '\n') ++n;
    if (text[n] != '\n' || capacity < 512) return assemble_general(layout, text, output, capacity);
    memcpy(first, text, ++n);
    first[n] = 0;
    unsigned char encoded[15];
    int length = assemble_general(layout, first, encoded, sizeof(encoded));
    FixedAddress fixed;
    if (length < 0 || !fixed_address(layout, encoded, length, &fixed))
        return assemble_general(layout, text, output, capacity);
    const char *p = text;
    int written = 0;
    while (*p) {
        uint32_t value;
        if (capacity - written < length || strncmp(p, fixed.prefix, fixed.prefix_size)) break;
        p += fixed.prefix_size;
        if (!read_offset(&p, fixed.absolute, fixed.unsigned_offset, &value) ||
            strncmp(p, layout->after, fixed.suffix_size)) break;
        p += fixed.suffix_size;
        memcpy(output + written, fixed.bytes, length);
        memcpy(output + written + fixed.position, &value, 4);
        written += length;
    }
    if (*p || !written) return assemble_general(layout, text, output, capacity);
    return written;
}

/* The Python codec validates the form and its zero-immediate spelling. A
   uniform block can then share that layout while every immediate travels
   through the decimal Hindi text, including a JMPABS target. */
typedef struct {
    const char *before, *after;
    unsigned char header[15];
    int position, width, is_signed;
} ImmediateLayout;

PUBLIC int hindi_immediate_dis(const ImmediateLayout *layout, const unsigned char *data, int size,
                               char *text, int capacity) {
    int pos = layout->position, width = layout->width, length = pos + width;
    if (pos < 1 || width < 1 || width > 8 || length > 15 || size % length) return -1;
    int before = (int)strlen(layout->before), after = (int)strlen(layout->after);
    uint64_t sign = UINT64_C(1) << (8 * width - 1);
    uint64_t mask = sign | (sign - 1);
    char *out = text;
    for (int i = 0; i < size; i += length) {
        if (memcmp(data + i, layout->header, pos) || capacity - (out - text) < before + after + 61)
            return -1;
        uint64_t value = 0;
        memcpy(&value, data + i + pos, width);
        memcpy(out, layout->before, before);
        out += before;
        if (layout->is_signed && (value & sign)) {
            *out++ = '-';
            value = (0 - value) & mask;
        }
        out = write_number(out, value);
        memcpy(out, layout->after, after);
        out += after;
    }
    return (int)(out - text);
}

PUBLIC int hindi_immediate_asm(const ImmediateLayout *layout, const char *text,
                               unsigned char *output, int capacity) {
    int pos = layout->position, width = layout->width, length = pos + width;
    if (pos < 1 || width < 1 || width > 8 || length > 15) return -1;
    int before = (int)strlen(layout->before), after = (int)strlen(layout->after);
    uint64_t sign = UINT64_C(1) << (8 * width - 1);
    uint64_t mask = sign | (sign - 1);
    int written = 0;
    while (*text) {
        if (capacity - written < length || strncmp(text, layout->before, before)) return -1;
        text += before;
        int negative = *text == '-';
        if (negative) ++text;
        const unsigned char *p = (const unsigned char *)text;
        uint64_t value = 0;
        while (p[0] == 0xe0 && p[1] == 0xa5 && p[2] >= 0xa6 && p[2] <= 0xaf) {
            unsigned digit = p[2] - 0xa6;
            if (value > (UINT64_MAX - digit) / 10) return -1;
            value = value * 10 + digit;
            p += 3;
        }
        if (p == (const unsigned char *)text || value > (negative ? sign : mask) ||
            strncmp((const char *)p, layout->after, after)) return -1;
        text = (const char *)p + after;
        if (negative) value = 0 - value;
        memcpy(output + written, layout->header, pos);
        memcpy(output + written + pos, &value, width);
        written += length;
    }
    return written;
}
