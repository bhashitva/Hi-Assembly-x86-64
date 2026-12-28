#include <stdint.h>
#include <stdio.h>

extern uint64_t hindi_sum_to(uint64_t n);

int main(void) {
    const uint64_t inputs[] = {0, 1, 5, 100};
    for (unsigned i = 0; i < sizeof(inputs) / sizeof(inputs[0]); ++i) {
        const uint64_t n = inputs[i];
        const uint64_t result = hindi_sum_to(n);
        printf("sum_to(%llu) = %llu\n", (unsigned long long)n, (unsigned long long)result);
        if (result != n * (n + 1) / 2) {
            return 1;
        }
    }
    return 0;
}
