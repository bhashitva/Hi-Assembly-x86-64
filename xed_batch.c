/* Optional batch codec for homogeneous, explicit Hindi XED forms.
 * The Python codec supplies the fixed text and the register vocabulary.
 * Decode every input with XED, then independently parse the Hindi text
 * and encode the registers with XED. A nonmatching layout falls back.
 */
#include "xed-interface.h"
#include <string.h>
#include <stdint.h>

#ifdef _WIN32
#define PUBLIC __declspec(dllexport)
#else
#define PUBLIC __attribute__((visibility("default")))
#endif

typedef struct {
    const char *literal[5];
    const char *names[512];
    int slots[4], first[4], count[4];
    int n, mask, zero, form;
} Layout;

static int append(char **cursor, char *end, const char *text) {
    if (!text) return 0;
    size_t n = strlen(text);
    if ((size_t)(end - *cursor) < n) return 0;
    memcpy(*cursor, text, n);
    *cursor += n;
    return 1;
}

static int read_literal(const char **cursor, const char *text) {
    size_t n = strlen(text);
    if (strncmp(*cursor, text, n)) return 0;
    *cursor += n;
    return 1;
}

static int read_reg(const char **cursor, const Layout *layout, int first, int count) {
    int r, match = 0;
    size_t longest = 0;
    for (r = first; r < first + count; r++) {
        const char *name = layout->names[r];
        if (name) {
            size_t size = strlen(name);
            if (size > longest && !strncmp(*cursor, name, size)) {
                match = r;
                longest = size;
            }
        }
    }
    *cursor += longest;
    return match;
}

PUBLIC int hindi_xed_dis(const Layout *layout, const unsigned char *raw, int len,
                         char *text, int capacity) {
    const xed_state_t state = {XED_MACHINE_MODE_LONG_64, XED_ADDRESS_WIDTH_64b};
    const unsigned char *end = raw + len;
    char *out = text, *limit = text + capacity;
    xed_decoded_inst_t ins;
    while (raw < end) {
        xed_decoded_inst_zero_set_mode(&ins, &state);
        xed_decoded_inst_set_input_chip(&ins, XED_CHIP_ALL);
        if (xed_decode(&ins, raw, (unsigned)(end - raw)) != XED_ERROR_NONE ||
            (int)xed_decoded_inst_get_iform_enum(&ins) != layout->form) return -1;
        raw += xed_decoded_inst_get_length(&ins);
        for (int i = 0; i < layout->n; ++i) {
            int reg = xed_decoded_inst_get_reg(&ins, layout->slots[i]);
            if (reg < layout->first[i] || reg >= layout->first[i] + layout->count[i]) return -1;
            if (!append(&out, limit, layout->literal[i]) ||
                !append(&out, limit, layout->names[reg])) return -1;
            if (!i && layout->mask) {
                int mask = xed_decoded_inst_get_reg(&ins, layout->mask);
                if (mask < XED_REG_K0 || mask > XED_REG_K7) return -1;
                if (mask != XED_REG_K0) {
                    if (!append(&out, limit, " {") || !append(&out, limit, layout->names[mask]) ||
                        !append(&out, limit, "}")) return -1;
                }
                if (xed_decoded_inst_zeroing(&ins) && !append(&out, limit, " {शून्य}")) return -1;
            }
        }
        if (!append(&out, limit, layout->literal[layout->n])) return -1;
    }
    return (int)(out - text);
}

PUBLIC int hindi_xed_asm(const Layout *layout, const unsigned char *example, int length,
                         const char *text, unsigned char *out, int capacity) {
    const xed_state_t state = {XED_MACHINE_MODE_LONG_64, XED_ADDRESS_WIDTH_64b};
    xed_decoded_inst_t initial;
    xed_decoded_inst_zero_set_mode(&initial, &state);
    xed_decoded_inst_set_input_chip(&initial, XED_CHIP_ALL);
    if (xed_decode(&initial, example, length) != XED_ERROR_NONE) return -1;
    const int zu = xed_decoded_inst_is_apx_zu(&initial);
    const int alternate = length > 3 && (xed_decoded_inst_get_iclass(&initial) == XED_ICLASS_VCVTTBF162IBS ||
                           xed_decoded_inst_get_iclass(&initial) == XED_ICLASS_VCVTTBF162IUBS) &&
                          (example[3] & 16);
    xed_encoder_request_init_from_decode(&initial);
    unsigned char *start = out;
    while (*text) {
        xed_encoder_request_t req = initial;
        int registers[4];
        for (int i = 0; i < layout->n; ++i) {
            if (!read_literal(&text, layout->literal[i])) return -1;
            int r = read_reg(&text, layout, layout->first[i], layout->count[i]);
            if (!r) return -1;
            registers[i] = r;
            xed_encoder_request_set_reg(&req, layout->slots[i], r);
            if (!i && layout->mask) {
                int mask = XED_REG_K0, z = 0;
                if (!strncmp(text, " {", 2)) {
                    text += 2;
                    mask = read_reg(&text, layout, XED_REG_K1, 7);
                    if (!mask || !read_literal(&text, "}")) return -1;
                    z = read_literal(&text, " {शून्य}");
                    if (z && !layout->zero) return -1;
                }
                xed_encoder_request_set_reg(&req, layout->mask, mask);
                xed3_set_generic_operand(&req, XED_OPERAND_ZEROING, z);
            }
        }
        if (!read_literal(&text, layout->literal[layout->n])) return -1;
        unsigned size = 0;
        if (out - start + 15 > capacity || xed_encode(&req, out, 15, &size) != XED_ERROR_NONE) return -1;
        if (zu && size > 3 && out[0] == 0x62) out[3] |= 16;
        if (alternate && size > 3 && out[0] == 0x62)
            out[3] = (out[3] & 0x8f) | (example[3] & 0x70);
        /* XED's encoder can accept reserved register combinations. Reject
         * them and form changes here, just as the scalar encoder does. */
        xed_decoded_inst_t result;
        xed_decoded_inst_zero_set_mode(&result, &state);
        xed_decoded_inst_set_input_chip(&result, XED_CHIP_ALL);
        if (xed_decode(&result, out, size) != XED_ERROR_NONE ||
            xed_decoded_inst_get_length(&result) != size ||
            (int)xed_decoded_inst_get_iform_enum(&result) != layout->form) return -1;
        for (int i = 0; i < layout->n; ++i) {
            if ((int)xed_decoded_inst_get_reg(&result, layout->slots[i]) != registers[i]) return -1;
        }
        out += size;
    }
    return (int)(out - start);
}
