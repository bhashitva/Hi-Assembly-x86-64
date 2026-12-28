/* The Hindi routine takes its argument in RCX and returns the sum in RAX. */
.text
.globl hindi_sum_to
#ifndef _WIN32
.type hindi_sum_to, @function
#endif
hindi_sum_to:
#ifndef _WIN32
    movq %rdi, %rcx
#endif
    .incbin "build/sum_to.bin"
#ifndef _WIN32
.size hindi_sum_to, .-hindi_sum_to
.section .note.GNU-stack,"",@progbits
#endif
