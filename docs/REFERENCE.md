# Instruction and encoding reference

[Project overview](../README.md) · [Setup](SETUP.md) · [Usage guide](USAGE.md) · [Instruction workbook](Hindi-x86-64.xlsx)

## Instruction coverage

Open the x86-64 instruction dictionary in [English](INSTRUCTIONS.html) or [हिंदी](INSTRUCTIONS-hi.html) in a browser to search by Hindi or English mnemonic. Each entry includes operand patterns, flag effects, an assembly example and the resulting bytes. Both HTML files work offline.

The [Hindi instruction workbook](Hindi-x86-64.xlsx) lists 2,118 entries, including 49 aliases. The assembler recognizes every listed Hindi name. The disassembler selects a spelling from the encoded instruction and its context. Each primary mnemonic has a tested example. Keep the four TSV tables and Python modules beside `hindi.py`.

## Operand forms and exact encodings

Use `python hindi.py dis input.bin decoded.hasm --forms` to show encoding choices. Ordinary disassembly also emits a form when the shorter spelling would change the bytes. The form number identifies an iced-x86 1.21.0 instruction code. For example, these two lines move RBX into RAX using different opcode directions.

```text
रूप २८२ रखो आर-ए-एक्स, आर-बी-एक्स
रूप २८६ रखो आर-ए-एक्स, आर-बी-एक्स
```

They produce `48 89 D8` and `48 8B C3` respectively. You can edit the registers while keeping the chosen direction. A suffix such as `.८.०` specifies a displacement size and encoder flags. The size follows iced-x86 conventions, so 8 selects a full displacement in a 64-bit address. The flags select a three-byte VEX prefix, ignored W and ignored L bits. The assembler checks the form against the mnemonic.

Some redundant prefixes and ignored bits have no equivalent encoder setting. For those cases the form number includes a colon followed by the original decimal bytes. The assembler decodes these bytes and verifies the mnemonic, form and operands before accepting them. To edit such an instruction, remove the colon and byte list to request a fresh encoding.

```text
रूप ५:१०२.१०३.७८.०.२३६ जोड़ो एस-पी-एल, आर-१३-एल
रूप २८६.८.० रखो आर-ए-एक्स, ६४ [आर-ए-एक्स]
रूप ७०१ कूदो सापेक्ष १२७
वेक्टर-जोड़ो-समूह-३२ ज़ेड-एम-एम-१ {के-१}, ज़ेड-एम-एम-०, ३२ [आर-ए-एक्स] {प्रसारण-१६}
ध्वज-रहित जोड़ो आर-१६, आर-१७, आर-१८
वेक्टर-बिट-उलटो एक्स-एम-एम-१, १२८ [आर-ए-एक्स + १६]
```

Use `सापेक्ष` for a signed displacement measured from the end of the instruction, including targets outside the input. Use labels for local branches that should track edits. Memory operands support base and index registers, a scale of 1, 2, 4 or 8, signed offsets, absolute addresses, and EIP or RIP relative addressing. Use `पता-३२` for implicit string addresses and `खंड-एफ़-एस` for a segment prefix. A broadcast count indicates the number of elements produced. The rounding tags are `{निकटतम}`, `{नीचे}`, `{ऊपर}` and `{शून्य-की-ओर}`.

The LLVM path supports the prefix choices `आर-ई-एक्स-२`, `ई-वी-ई-एक्स`, `वी-ई-एक्स-२` and `वी-ई-एक्स-३`. APX three-operand arithmetic uses the destination first. `ध्वज-रहित` requests the APX no-flags form. The [structured encoder](../forms.py) covers iced-x86 instruction forms and the [AVX10 module](../conversion.py) handles additional conversion and vector forms.

## Newer Intel XED forms

The XED path covers 245 workbook mnemonics outside iced-x86 and APX encodings of existing mnemonics. Use `--forms` to show XED form identifiers. The `एक्स-ई-डी` prefix distinguishes them from iced-x86 identifiers. For example, the following lines select a zero-extending SETB, a masked BF16 broadcast, a tile conversion with a register row index and a conditional comparison with a 32-bit immediate.

```text
रूप एक्स-ई-डी-२८७० शून्य-विस्तार नीचे-पर-लगाओ ए-एल
रूप एक्स-ई-डी-३३८० वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१ {के-२} {शून्य}, ज़ेड-एम-एम-३, १६ [आर-२० + आर-२१*४ + ३२] {प्रसारण-३२}
रूप एक्स-ई-डी-३२५५ टी-सी-वी-टी-आर-ओ-डब्ल्यू-डी-२-पी-एस ज़ेड-एम-एम-१, टी-एम-एम-२, ई-ए-एक्स
रूप एक्स-ई-डी-४४४ नीचे-पर-सशर्त-तुलना {ध्वज=शून्य} ६४ [आर-ए-एक्स], १२३४
```

The XED form number selects an operand layout. A period followed by `१` or `४` requests a one- or four-byte memory displacement. For encodings with ignored bits or alternate opcode directions, the disassembler can attach a colon and the checked decimal byte list. The assembler validates the bytes against both the XED form and the Hindi operands. Use `{वैकल्पिक}` for the alternate EVEX.b form of VCVTTBF162IBS or VCVTTBF162IUBS. The tags `{वैकल्पिक-०}`, `{वैकल्पिक-१}` and `{वैकल्पिक-३}` preserve the remaining two-bit EVEX.L′L choices. All four encode a 512-bit operand. The first vector source of TOP1PD must have an even register number.

An extended memory selector preserves a particular ModR/M and SIB layout. For example, `रूप एक्स-ई-डी-३३८०.०.४.०` selects a zero-byte displacement, a SIB byte with scale 8 and no address extension bits. The scale bits survive even when the address has no index.

| Field after the XED form | Values |
| --- | --- |
| Displacement bytes | `०`, `१`, `४` |
| SIB | `०` for absent, `१` through `४` for scales 1, 2, 4 and 8 |
| Address extension | `०` through `१५` with B3, X3, B4 and X4 in order from the low bit |
| Optional prefix order | `१` for `67 66`, `०` for the default |
| Optional alternate encoding | `१` for CTEST /1, SHL /6 or EVEX.W=1 on 32-bit addresses for ENQCMD, ENQCMDS and MOVDIR64B |

The assembler checks that the selected layout preserves the decoded operands and form. A selector ending in `.०.१` uses the default prefix order and the alternate encoding.

For a register operand, append `.वैकल्पिक` to the XED form number to select CTEST /1 or SHL /6. A signed immediate uses the signed value of its encoded field. For example, the byte `FF` in an eight-bit signed field appears as `-१`. The form number preserves the choice between an explicit immediate byte of one and an implicit shift count of one. JMPABS accepts absolute targets from zero through `१८४४६७४४०७३७०९५५१६१५` and signed 64-bit spellings of the same bit patterns.

For BSRMOVH and BSRMOVL the single operand writes to BSR0. Put `बी-एस-आर-०` second to read from BSR0. These encodings have opposite directions.

```text
बी-एस-आर-एम-ओ-वी-एच ज़ेड-एम-एम-१
बी-एस-आर-एम-ओ-वी-एच ज़ेड-एम-एम-१, बी-एस-आर-०
```

Use `पता-३२` for a 32-bit absolute address with no base or index. An EIP or 32-bit general-purpose register already selects a 32-bit address. The encoder checks the effective byte offset against the instruction's EVEX tuple scale before choosing a compressed displacement. For VADDBF16 with a 512-bit memory operand, the one-byte displacement covers multiples of 64 from −8192 through 8128.

```text
पता-३२ वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१, ज़ेड-एम-एम-२, ५१२ [४२९४९६७२९५]
रूप एक्स-ई-डी-३३८०.१ वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१, ज़ेड-एम-एम-२, ५१२ [आर-ए-एक्स + ६४]
रूप एक्स-ई-डी-३३८०.४ वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१, ज़ेड-एम-एम-२, ५१२ [आर-ए-एक्स + ६४]
```

Run `python -m unittest test_forms` for the local regression tests. The structured path reproduced all 36,646 non-INVALID rows from the iced-x86 1.21.0 64-bit decoder corpus. Ambiguous encodings use the default decoder interpretation. [Decoder vectors](https://github.com/icedland/iced/blob/v1.21.0/src/UnitTests/Intel/Decoder/DecoderTest64.txt)

The XED checks used the pinned 64-bit instruction tables. The native register sweep varied explicit registers, masks and zeroing across applicable operand layouts. It checked the decoded instruction class and register identities, including transitions between legacy and APX forms. The Hindi tests checked byte equality after disassembly and reassembly. [Intel XED instruction definitions](https://github.com/intelxed/xed/tree/65b44abb914477fa25fbe78f0dcc6abd4d6586f1/datafiles)

| Check | Cases |
| --- | ---: |
| Native XED register and mask combinations | 97,464,902 |
| Hindi byte-for-byte round trips for the same combinations | 97,464,902 |
| Hindi register and mask substitutions across the tested layouts | 213,699 |
| Hindi CLI listing across the newer mnemonics and APX forms | 4,307 |
| Hindi operand variations with masks, broadcasts and rounding | 7,423 |
| VADDBF16 base, index, scale, address size and displacement cases | 24,566 |
| One- and four-byte displacements across memory forms | 31,094 |
| Valid alternate byte sequences including SIB and EVEX variants | 17,794 |

The extended XED address sweep started with 2,221 memory rows, including 969 APX rows for existing mnemonics. It added 424 distinct broadcast and alternate opcode templates and 31 legacy REX and REX2 templates. Each test used the Hindi disassembler with `--forms` and checked the bytes produced by the Hindi assembler.

| Extended sweep | Matched cases |
| --- | ---: |
| ModR/M and SIB layouts without displacement | 19,435,440 |
| ModR/M and SIB layouts with a one-byte displacement | 22,223,992 |
| ModR/M and SIB layouts with a four-byte displacement | 24,219,968 |
| All 256 encoded displacement bytes at both address sizes | 1,354,240 |
| Selected signed 32-bit displacements | 201,734 |
| Segment and address prefix combinations | 193,098 |
| Alternate prefix, opcode and vector encodings | 104,969 |
| Total round trips, including overlaps | 67,733,441 |

The layout sweep tested 32- and 64-bit addresses, each memory ModR/M value, all 256 SIB bytes where applicable and the address extension bits supported by the template. XED rejected 1,680 invalid layouts and 792,576 candidates exceeded the 15-byte limit. The displacement sweep used 13 signed 32-bit values with indexed, instruction-relative and absolute addresses. The alternate sweep used representative operands and selected prefix permutations. Some ignored prefix bits require a checked byte list.

### Full 32-bit displacement sweep

All **4,294,967,296** displacement values from `0x00000000` through `0xFFFFFFFF` round-tripped byte-for-byte. The block log confirmed 524,288 consecutive blocks with no gaps and 49,670,225,920 instruction bytes compared. The separate boundary tests passed 278,640 EVEX cases and 4,032 legacy and VEX cases.

The native address codec handles a block of identical EVEX instructions with varying four-byte displacements by decoding the fixed layout once with XED. It checks the fixed bytes of each instruction, writes the Hindi address including its Devanagari digits, parses the complete line and reconstructs the bytes. A change in the layout sends the block through the general codec.

The sweep assigns consecutive groups of 8,192 values to 15,480 address templates from 2,638 EVEX instruction rows in rotation. It covers each displacement bit pattern once across the collection. It includes 32- and 64-bit indexed, instruction-relative and absolute addresses. The comparison uses the entire instruction stream, including the prefixes and any trailing immediate. The public Python functions also check selected full blocks and a separate set of 18 boundary and decimal-transition values on each template, including 224 legacy and VEX templates.

### Immediate sweep

The Hindi disassembler and assembler matched every byte in the following runs. The templates included all 16 default flag combinations for conditional comparisons and tests with immediates. The native codec checks the instruction header, writes each literal in Devanagari and parses the resulting line. The Python codec validates the form and the spelling of the fixed operands.

| Encoded field | Coverage | Matched cases |
| --- | --- | ---: |
| 8 bits | All 256 values on each of 3,625 templates | 928,000 |
| 16 bits | All 65,536 values on each of 1,588 templates | 104,071,168 |
| 32 bits | All values distributed over 3,170 templates | 4,294,967,296 |
| JMPABS target | Every 32-bit value in each half, paired as described below | 4,294,967,296 |

The 32-bit run assigned blocks of 8,192 values to templates in rotation. The JMPABS run used each 32-bit value as the low half and the bitwise complement of its 16-bit rotation as the high half. This covers each half completely and samples the 64-bit space. Both logs contained 524,288 consecutive blocks.

Separate checks covered 19 boundary and decimal-transition values per 32-bit template, 4,492 JMPABS targets, 210 implicit shift counts and 6,144 flag-only cases. The boundary checks overlap the main counts.

The sweeps use representative operands and prefixes. The x86 instruction length limit is 15 bytes.

The full Hindi sweep passed all 3,808 register and mask batches. The generator held each layout's other operands fixed and varied its register slots, masks and permitted zeroing combinations. Each input went through `hindi.disassemble` with `show_forms=True`, which calls `hindi.assemble` on the Hindi listing and requires exact byte equality. The final run compared 610,356,476 bytes with zero mismatches and zero byte-list annotations. A separate comparison of 22,656 instructions found identical Hindi text from the batch and regular codecs.

| Hindi | Intel | Operands |
| --- | --- | --- |
| रखो, जोड़ो, तुलना, जाँचो | mov, add, cmp, test | Register or sized memory destination and a compatible source |
| बढ़ाओ, घटाओ, ऋण-करो | inc, dec, neg | One register or sized memory operand |
| घटाना, कैरी-सहित-जोड़ो, उधार-सहित-घटाओ | sub, adc, sbb | Destination and source |
| कैरी-श्रृंखला-जोड़ो, अतिप्रवाह-श्रृंखला-जोड़ो | adcx, adox | 32- or 64-bit register and register or memory source |
| गुणा, भाग, सच्चिह्न-भाग | mul, div, idiv | One explicit register or sized memory operand |
| सच्चिह्न-गुणा | imul | One, two or three operands |
| ध्वज-बिना-गुणा | mulx | Two register destinations and a register or memory source |
| अदला-जोड़, परमाणु-जोड़ो | xadd, aadd | Destination and register source. AADD requires memory. |
| कूदो, बुलाओ | jmp, call | Local label, register or memory target |
| बराबर-पर-कूदो, असमान-पर-कूदो | je, jne | Local label |
| शून्य-पर-कूदो, अशून्य-पर-कूदो | jz, jnz | Local label |
| बड़ा-पर-कूदो, बड़ा-या-बराबर-पर-कूदो | jg, jge | Signed greater, greater or equal |
| छोटा-पर-कूदो, छोटा-या-बराबर-पर-कूदो | jl, jle | Signed less, less or equal |
| ऊपर-पर-कूदो, ऊपर-या-बराबर-पर-कूदो | ja, jae | Unsigned above, above or equal |
| नीचे-पर-कूदो, नीचे-या-बराबर-पर-कूदो | jb, jbe | Unsigned below, below or equal |
| अतिप्रवाह-पर-कूदो, बिना-अतिप्रवाह-पर-कूदो | jo, jno | Overflow set or clear |
| ऋण-पर-कूदो, अऋण-पर-कूदो | js, jns | Sign flag set or clear |
| सम-पैरिटी-पर-कूदो, विषम-पैरिटी-पर-कूदो | jp, jnp | Even or odd parity |
| ई-सी-एक्स-शून्य-पर-कूदो, आर-सी-एक्स-शून्य-पर-कूदो | jecxz, jrcxz | ECX or RCX equals zero |
| दोहराओ, बराबर-पर-दोहराओ, असमान-पर-दोहराओ | loop, loope, loopne | Local label within signed 8-bit displacement |
| मास्क-शून्य-पर-कूदो, मास्क-अशून्य-पर-कूदो | jkzd, jknzd | Knights Corner mask register and local label |
| लौटो | ret | Optional unsigned 16-bit stack adjustment |

JE and JZ share an encoding and jump when the zero flag is set. JNE and JNZ share an encoding and jump when it is clear. The assembler accepts either spelling in each pair. The disassembler uses JE or JNE immediately after CMP unless another jump can enter at that branch. It uses JZ or JNZ after DEC, TEST and in other contexts. This rule uses local instruction order to infer intent. In the example, `घटाओ` updates the flag and `अशून्य-पर-कूदो` jumps when it is clear.

The ordering jump determines how to interpret the operands of CMP. For example, comparing −1 with 1 makes JL true for signed values and JA true for unsigned values. Immediately after CMP, the disassembler annotates these jumps with `; सच्चिह्न तुलना` or `; अचिह्नित तुलना` when the branch has no other local entry. Equality works for both interpretations. [Intel conditional jumps, Table 7-4](https://cdrdv2-public.intel.com/858440/325462-088-sdm-vol-1-2abcd-3abcd-4.pdf#page=196)

Direct branches use local labels. LLVM selects the displacement size for flag jumps. Use `दीर्घ` before the label to force a 32-bit displacement, as in `बड़ा-पर-कूदो दीर्घ अंत`. The counter jumps and LOOP forms require an 8-bit displacement. JCXZ is a 16-bit counter form unavailable in 64-bit mode.

The Knights Corner extension uses `के-०` through `के-७` and defaults to a 32-bit displacement. For an 8-bit displacement use `मास्क-शून्य-पर-कूदो के-१, लघु अंत`. These two instructions use dedicated encoding and decoding because LLVM lacks their mnemonics. [iced-x86 decoder vectors](https://github.com/icedland/iced/blob/v1.21.0/src/UnitTests/Intel/Decoder/DecoderTest64.txt)

Register names use hyphens between letter names and keep each numeric index together in Devanagari. For example, RAX is `आर-ए-एक्स`, RSP is `आर-एस-पी` and R10 is `आर-१०`. The parser normalizes UTF-8 input to NFC before matching names. [Unicode normalization](https://www.unicode.org/reports/tr15/)

## Arithmetic

The [arithmetic table](../arithmetic.tsv) lists the additional mnemonics, Hindi spellings and accepted operand counts. For example, `123` means one, two or three operands. The final columns on extension rows describe the register encoding. Keep this file and [extended.py](../extended.py) beside [hindi.py](../hindi.py).

```text
घटाना आर-ए-एक्स, १
घटाओ आर-ए-एक्स
सच्चिह्न-गुणा आर-ए-एक्स, आर-बी-एक्स, ३
चिह्न-फैलाओ-६४
सच्चिह्न-भाग आर-सी-एक्स
घटाना ६४ [आर-बी-एक्स + ८], १
दशमलव-जोड़ो एस-टी-०, एस-टी-१
वेक्टर-जोड़ो-समूह-३२ एक्स-एम-एम-०, एक्स-एम-एम-१, एक्स-एम-एम-२
```

SUB takes a source and updates the carry flag to indicate an unsigned borrow. DEC subtracts one and preserves the carry flag. The disassembler keeps the distinction even when the SUB source is one. [Intel instruction reference](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html)

Use 8-, 16-, 32- or 64-bit integer registers. The low byte of R8 is `आर-८-एल` in the workbook. Memory operands can include a bit width, base register, scaled index and signed decimal or hexadecimal offset. The assembler also accepts x87 stack registers, MMX, XMM, YMM, ZMM, mask and tile registers. For a masked vector destination, write `ज़ेड-एम-एम-० {के-१} {शून्य}` for zeroing or omit `{शून्य}` for merging.

The table covers core integer arithmetic, sign extension, x87, packed and scalar SIMD, fused multiply-add, mask and tile arithmetic. LLVM validates standard instruction forms. The structured encoder handles Knights Corner forms and the AVX10 module handles register and memory operands for butterfly operations. The dedicated ACE encoders support register forms with an immediate where required. Legacy decimal-adjust instructions such as AAA and DAA are unavailable in 64-bit mode.

## Logical and bit operations

The [logical instruction table](../logical.tsv) lists the Hindi names and operand counts. Keep it beside `hindi.py`. The table includes scalar, packed, vector and mask operations, bit scans, population counts, bit-field extraction and deposit, shuffles, shifts and rotates. `TEST` remains `जाँचो`.

| Intel | Hindi | Example |
| --- | --- | --- |
| AND, OR, XOR, NOT | और, या, विशेष-या, उलटो | `विशेष-या आर-ए-एक्स, आर-ए-एक्स` |
| ANDN | उलटा-और | `उलटा-और आर-ए-एक्स, आर-बी-एक्स, आर-सी-एक्स` |
| BT, BTS, BTR, BTC | बिट-जाँचो, बिट-जाँचो-लगाओ, बिट-जाँचो-मिटाओ, बिट-जाँचो-उलटो | `बिट-जाँचो-लगाओ ६४ [आर-बी-एक्स + ८], ३` |
| BSF, BSR, POPCNT | पहला-एक, अंतिम-एक, एक-गिनो | `एक-गिनो आर-ए-एक्स, आर-बी-एक्स` |
| BEXTR, PDEP, PEXT | बिट-निकालो, बिट-बिखेरो, बिट-चुनो | `बिट-चुनो आर-ए-एक्स, आर-बी-एक्स, आर-सी-एक्स` |
| SHL, SAL | बाएँ-सरकाओ, अंकगणित-बाएँ-सरकाओ | `बाएँ-सरकाओ आर-ए-एक्स, १` |
| SHR, SAR | दाएँ-सरकाओ, अंकगणित-दाएँ-सरकाओ | `अंकगणित-दाएँ-सरकाओ आर-ए-एक्स, सी-एल` |
| SHLD, SHRD | दोहरा-बाएँ-सरकाओ, दोहरा-दाएँ-सरकाओ | `दोहरा-दाएँ-सरकाओ आर-ए-एक्स, आर-बी-एक्स, ४` |
| ROL, ROR | बाएँ-घुमाओ, दाएँ-घुमाओ | `दाएँ-घुमाओ आर-ए-एक्स, ३` |
| RCL, RCR | कैरी-बाएँ-घुमाओ, कैरी-दाएँ-घुमाओ | `कैरी-बाएँ-घुमाओ आर-ए-एक्स, सी-एल` |
| SHLX, SHRX, SARX | ध्वज-बिना-बाएँ-सरकाओ, ध्वज-बिना-दाएँ-सरकाओ, ध्वज-बिना-अंकगणित-दाएँ-सरकाओ | `ध्वज-बिना-दाएँ-सरकाओ आर-ए-एक्स, आर-बी-एक्स, आर-सी-एक्स` |
| RORX | ध्वज-बिना-दाएँ-घुमाओ | `ध्वज-बिना-दाएँ-घुमाओ आर-ए-एक्स, आर-बी-एक्स, ८` |

For ordinary scalar shifts and rotates, omit the count to use one, provide a byte from ० to २५५, or use `सी-एल` for CL. The processor masks the count according to operand width. SHLD and SHRD require both a source and a count. The disassembler writes a count of one explicitly. SAL and SHL share an encoding, so it prints `बाएँ-सरकाओ` for both. SHR fills from the left with zeroes and SAR copies the sign bit. [Intel shift and rotate reference](https://cdrdv2-public.intel.com/782151/253667-sdm-vol-2b.pdf#page=596)

The APX conditional tests accept an optional default flag set for the false condition. For example, `शून्य-पर-सशर्त-जाँचो {ध्वज=कैरी+शून्य} आर-ए-एक्स, आर-बी-एक्स`. The available flags are `कैरी`, `शून्य`, `चिह्न` and `अतिप्रवाह`. Omitting the set clears all four on the false path.

The dedicated Knights Corner and newer AVX10 bit-operation encoders cover register forms. When a Knights Corner spelling shares its encoding with a 16-bit mask instruction, the disassembler uses the 16-bit spelling for KNOTW, KORTESTW and KMOVW. As with arithmetic, the exact-byte check can reject alternative encodings.

## Data transfer and stack operations

The [transfer table](../transfer.tsv) lists the Hindi names and operand counts. Keep it and [transfer_encoding.py](../transfer_encoding.py) beside `hindi.py`. The table covers conditional moves, condition-byte stores, exchanges, string and port transfers, stack and shadow-stack operations, x87 loads and stores, state saves and restores, vector moves, broadcasts, gathers, scatters and tile transfers. The base mnemonic `रखो` covers MOV and MOVABS. The workbook's aliases share the same Hindi spelling as their primary mnemonic.

| Intel | Hindi | Example |
| --- | --- | --- |
| MOV, MOVSX, MOVSXD, MOVZX | रखो, चिह्न-बढ़ाओ, चिह्न-बढ़ाओ-३२, शून्य-बढ़ाओ | `शून्य-बढ़ाओ आर-ए-एक्स, बी-एल` |
| LEA | पता-लो | `पता-लो आर-ए-एक्स, [आर-बी-एक्स + आर-सी-एक्स*४ - ८]` |
| XCHG, CMPXCHG | अदलो-बदलो, तुलना-बदलो | `परमाणु तुलना-बदलो ६४ [आर-बी-एक्स], आर-सी-एक्स` |
| CMOVE, CMOVNE | बराबर-पर-रखो, असमान-पर-रखो | `बराबर-पर-रखो आर-ए-एक्स, आर-बी-एक्स` |
| CMOVL, CMOVG | छोटा-पर-रखो, बड़ा-पर-रखो | `छोटा-पर-रखो आर-ए-एक्स, आर-बी-एक्स` |
| CMOVB, CMOVA | नीचे-पर-रखो, ऊपर-पर-रखो | `नीचे-पर-रखो आर-ए-एक्स, आर-बी-एक्स` |
| PUSH, POP | चढ़ाओ, उतारो | `चढ़ाओ आर-बी-पी` |
| PUSHF, POPF | ध्वज-चढ़ाओ, ध्वज-उतारो | `ध्वज-चढ़ाओ` |
| PUSHFQ, POPFQ | ध्वज-चढ़ाओ-६४, ध्वज-उतारो-६४ | `ध्वज-उतारो-६४` |
| ENTER, LEAVE | ढाँचा-बनाओ, ढाँचा-हटाओ | `ढाँचा-बनाओ ३२, ०` |
| CALL, RET | बुलाओ, लौटो | `बुलाओ गणना` |

All 16 integer conditions are available. The signed ordering names use `छोटा` and `बड़ा`. The unsigned ordering names use `नीचे` and `ऊपर`. The assembler also accepts three-operand APX conditional moves and the APX CFCMOV and paired stack instructions. APX registers R16 through R31 use the workbook's letter-by-letter names. [Intel APX specification](https://cdrdv2-public.intel.com/861610/355828-007-intel-apx-spec.pdf)

The two forms of MOVSD use the same workbook name. `रखो-३२-समूह` takes no operands for the implicit string transfer. `रखो-३२-समूह एक्स-एम-एम-१, एक्स-एम-एम-२` moves a scalar double. Use `दोहराकर` for REP on a string transfer, as in `दोहराकर श्रृंखला-रखो-८`. `परमाणु` selects LOCK on a compatible memory operation. [Intel data transfer instructions](https://cdrdv2-public.intel.com/843827/253665-sdm-vol-1-dec-24.pdf#page=179)

Memory syntax uses a bit width when needed, then an address in brackets. The index scale can be १, २, ४ or ८. Examples include `६४ [आर-बी-एक्स + आर-सी-एक्स*४ - ८]`, `६४ [आर-आई-पी + ३२]` and `६४ एफ़-एस:[आर-बी-एक्स]`. LEA takes an address without a width. A vector index can be used for gather and scatter operations. For example, `वेक्टर-इकट्ठा-करो-डी-पी-एस ज़ेड-एम-एम-१ {के-१}, ३२ [आर-ए-एक्स + ज़ेड-एम-एम-२*४]`.

MOV selects a full-width immediate when its value requires it. Use `रखो आर-ए-एक्स, दीर्घ १` to force a 64-bit immediate for a small value, or `रखो आर-ए-एक्स, दीर्घ ६४ [१२३]` for a full-width absolute memory address. A literal PUSH defaults to the 64-bit stack form. Use `चढ़ाओ १६-बिट १` for the 16-bit form. The workbook's PUSHF and POPF names use 16 bits, and the names ending in `६४` use 64 bits.

The custom extensions cover the ordinary MPX bound-register forms, Knights Corner transfers with identity conversion and simple addresses, and selected register forms of newer tile and vector moves. The disassembler checks exact reassembly. For the alternate register-to-register BNDMOV store encoding it adds `भंडारण` before the first operand. Other unusual prefixes, address forms or alternative encodings may still fail the byte check.

## System instructions and control flow

The [remaining instruction table](../remaining.tsv) covers system calls, interrupts, processor state, virtualization, cache and memory controls, transactions, comparisons, conversions, floating-point operations and vector extensions. The [system encoding module](../system_encoding.py) handles additional encodings alongside [extended.py](../extended.py). The tool reads and writes bytes without executing them. Execution depends on processor features, privilege level and operating system support.

| Hindi | Intel | Meaning |
| --- | --- | --- |
| तंत्र-बुलाओ | SYSCALL | Enter the operating system |
| तंत्र-लौटो-६४ | SYSRETQ | Return to 64-bit user code |
| व्यवधान १२८ | INT 128 | Invoke interrupt vector 128 |
| व्यवधान-लौटो-६४ | IRETQ | Return from an interrupt |
| प्रोसेसर-पहचान | CPUID | Query processor information |
| पृष्ठ-अमान्य [आर-ए-एक्स] | INVLPG [rax] | Invalidate a page translation |
| स्मृति-बाधा | MFENCE | Order memory accesses |
| अप्रत्यक्ष-लक्ष्य-६४ | ENDBR64 | Mark an indirect branch target |
| कूदो आर-ए-एक्स | JMP rax | Jump to the address in RAX |
| बुलाओ ६४ [आर-बी-एक्स] | CALL qword ptr [rbx] | Call the address stored at RBX |
| निरपेक्ष-कूदो १२३ | JMPABS 123 | Jump to an absolute address using Intel APX |

Direct calls and jumps use labels within the input. `कूदो दीर्घ अंत` forces a 32-bit displacement. Indirect memory targets default to 64 bits. Use `८० [आर-ए-एक्स]` for a far pointer with a 64-bit offset and a 16-bit selector. [Intel instruction reference](https://cdrdv2-public.intel.com/782156/325383-sdm-vol-2abcd.pdf) · [Intel APX specification](https://cdrdv2-public.intel.com/784266/355828-intel-apx-spec.pdf#page=34)

The transaction fallback label uses a 32-bit displacement by default. Write `लेनदेन-आरंभ लघु विफल` for the 16-bit form.

```text
लेनदेन-आरंभ विफल
लेनदेन-अंत
लौटो
विफल:
लौटो
```

Use `समान-तक श्रृंखला-तुलना-८` for REPE CMPSB and `असमान-तक श्रृंखला-खोजो-३२` for REPNE SCASD. The repeat count comes from RCX. The disassembler restores the explicit predicate byte when LLVM prints a comparison such as VPCMPLTD for an immediate-controlled VPCMPD.

The bytes `0F 0E` represent both FEMMS and RDUDBG. The default interpretation is FEMMS. The disassembler also prefers valid 3DNow! instructions beginning with `0F 0F` over WRUDBG. Select the debug interpretation with `python hindi.py dis input.bin decoded.hasm --udbg`.

The additional encoders cover selected register and memory forms from [iced-x86](https://github.com/icedland/iced/blob/v1.21.0/src/rust/iced-x86/src/code.rs) and [Intel XED](https://github.com/intelxed/xed). The exact-byte check can reject unusual prefixes, unsupported addressing modes and equivalent encodings that the assembler shortens.

## Design notes and future work

1. Agree on a Hindi vocabulary with Hindi-speaking programmers. Use familiar verbs for common operations and consistent Devanagari transliterations for technical names. Keep a reversible dictionary keyed by instruction identity and test for collisions after normalization.
2. Define the grammar for register widths, memory addressing, expressions, prefixes, vector masks and directives. Add a source-position-aware parser with Hindi diagnostics. Start with integer instructions and memory operands, then cover floating point, SIMD and extensions. Track each operand form against the architecture reference. [Intel instruction reference, Volume 2](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html)
3. Replace the prototype's text parsing with structured instruction and operand data. A library such as iced-x86 can encode and decode instructions and resolve branch distances. For exact reconstruction, preserve encoding choices such as immediate width and redundant prefixes, with a raw byte directive for unsupported sequences. [iced-x86](https://github.com/icedland/iced)
4. Add Windows COFF and Linux ELF object support with symbols, sections and relocations. For executable files, distinguish code from embedded data using available metadata and control flow. Test against independent assembler output, including branch boundaries, malformed input and Unicode spelling variants.

The prototype uses Clang's integrated assembler to create a temporary ELF object and extracts its code section. It wraps raw input in a temporary object for LLVM's disassembler. This is suitable for short examples. Changes in printed operand syntax can affect the parser. [LLVM objcopy](https://llvm.org/docs/CommandGuide/llvm-objcopy.html) · [LLVM objdump](https://llvm.org/docs/CommandGuide/llvm-objdump.html)
