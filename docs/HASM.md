# HASM file format

[Project overview](../README.md) · [Usage](USAGE.md) · [Programs](PROGRAMS.md) · [Instruction reference](REFERENCE.md) · [हिंदी संस्करण](HASM-hi.md)

HASM is a UTF-8, line-oriented assembly format. The `.hasm` extension covers two kinds of file. A **raw listing** describes a sequence of bytes. A **compiler listing** describes a program with named sections, symbols, data and records for the assembler and linker.

This reference covers the syntax implemented by this repository. The [x86-64 instruction dictionary](INSTRUCTIONS.html) gives each mnemonic's Hindi and English names, operand patterns, operation, flags and tested examples. The [platform appendix](#x86-64-notation) covers registers, operand notation and encoding controls. A different CPU would require its own vocabulary, target identifiers and encoding rules.

[File types](#file-types) · [Grammar](#text-and-grammar) · [Numbers](#numbers) · [Raw listings](#raw-listings) · [Compiler listings](#compiler-listings) · [Directives](#directive-dictionary) · [Aliases](#named-aliases) · [x86-64 notation](#x86-64-notation)

## File types

| Property | Raw listing | Compiler listing |
| --- | --- | --- |
| First line | Optional comment or any valid line | Required language and target header |
| Reader | `python hindi.py asm input.hasm output.bin` | `python hindi.py build -c input.hasm output.o` |
| Output | Flat bytes starting at offset zero | Object file with sections, symbols and relocations |
| Labels | Local to the listing | Native symbols, including external references |
| `;@ ` | Comment | Active assembler record |
| Encoding control | `रूप` and `बाइट` | Native assembler selects encodings |
| Examples | [Handwritten](../sum.hasm) and [recovered](../examples/factorial.recovered.hasm) | [Factorial program](../examples/factorial.hasm) |

The command selects the reader. `asm` rejects a recognized compiler header. `build` requires a header. To link an executable, omit `-c` and supply any required libraries.

### Two complete examples

The first file contains one literal byte and one explicitly encoded branch. Its output is `90 EB 00`. The zero displacement targets the byte immediately following the branch.

~~~hasm
; एक बाइट और एक सापेक्ष लक्ष्य
बाइट 0x90
रूप ७०१ कूदो सापेक्ष ०
~~~

The second file defines a public data symbol. The escaped character codes spell the symbol `n` and the string `box`. The object's data section contains `34 12 00 00 62 6F 78 00` on this little-endian target.

~~~hasm
; हिंदी-असेंबली एक्स८६-६४ सी एक्स८६_६४-पीसी-विंडोज़-एमएसवीसी
;@ .इंटेल_वाक्यविन्यास बिना_उपसर्ग
;@ .डेटा
;@ .सार्वजनिक चिह्न{११०}
चिह्न{११०}:
;@ .दीर्घ 0r1234
;@ .शून्यांत_अक्षर "\{९८.१११.१२०}"
~~~

## Text and grammar

Save as UTF-8 with LF or CRLF line endings. The command-line readers accept an initial UTF-8 byte order mark. Each record occupies one physical line. Blank lines and leading or trailing whitespace are allowed. Use ordinary spaces between words. The compiler reader splits instructions at literal spaces. A tab alone between the mnemonic and operands can fail. Generated directives may use tabs after the directive name.

The grammar uses quoted literals, `[ ]` for optional parts, `{ }` for repetition and `|` for alternatives. Angle brackets identify fields. A line ends at a newline or end of file.

~~~text
raw-file       = { raw-line }
raw-line       = [ label | instruction | form-line | byte-line ] [ comment ]
compiler-file  = header [ newline { compiler-line } ]
compiler-line  = record | ( [ label | instruction ] [ comment ] )
label          = <name> ":"
comment        = ";" <rest of line>
instruction    = { <prefix> space } <mnemonic> [ space operand-list ]
operand-list   = <operand> { "," <operand> }
form-line      = "रूप" space <selector> space instruction
byte-line      = "बाइट" space <unsigned byte>
header         = "; हिंदी-असेंबली एक्स८६-६४" space <language> space <target>
record         = ";@ " ( <directive> [ space <arguments> ] | <name> "=" <value> )
~~~

Put a label on its own line. In ordinary lines the first semicolon ends the statement, even inside quotes. A compiler record consumes the entire line after the literal `;@ ` marker. A semicolon there belongs to native assembler syntax, including the terminator on a COFF definition. Put explanatory comments on separate lines. `;@` followed by a tab is an ordinary comment.

| Character | Role |
| --- | --- |
| `;` | Starts a comment on an ordinary line. |
| `;@ ` | Introduces an active compiler record. The space is part of the marker. |
| `:` | Ends a label, separates a segment from an address or introduces exact bytes after a form number. |
| `,` | Separates operands or directive arguments. |
| `.` | Begins a native directive or local name, separates selector fields, bytes or character codes, or denotes the current location in a native expression. |
| `-` | Joins word or register parts, negates a number or subtracts an offset. Use spaces around address subtraction. |
| `_` | Joins parts of a compiler alias or separates indices. |
| `+` and `*` | Add address terms and scale an index. A plus also joins default flag names. |
| `[ ]` | Enclose a memory address. |
| `{ }` | Enclose an operand modifier or character codes. |
| `=` | Assigns a compiler symbol or introduces a default flag set. |
| `"` and `\` | Delimit native strings or quoted names and introduce escapes. |
| `@` | Part of a record marker, native symbol or object-format attribute. |

### Numbers

~~~text
digit      = 0…9 | ०…९
hex-digit  = digit | a…f | A…F
decimal    = digit { digit }
hex        = ( "0" | "०" ) ( "x" | "r" | "X" ) hex-digit { hex-digit }
integer    = [ "-" ] ( decimal | hex )
~~~

`२५५`, `255`, `0xFF`, `0rff`, `0XFF` and `०rF५` illustrate the two digit sets. The first five equal 255. The last equals 245. Digits can mix within a number. `010` is decimal ten. Write `-0x10` for negative sixteen. A signed field interprets the written value, so `0xFF` is positive 255 and `-1` is negative one. Field width and signedness determine the permitted range.

Use an ASCII minus sign without a space inside a signed number. A leading plus, digit separators, fractions, `0R`, `0b` and `0o` fall outside the numeric grammar. A hexadecimal prefix needs at least one digit. Periods in selectors separate integers. Inside quoted data, digits are characters or parts of escapes.

Raw assembly normalizes numeric tokens to Devanagari decimal before encoding, including form fields, byte lists and register indices. Use the published spelling for fixed words. The compiler header uses exact text, including its digits. ASCII digits in raw label suffixes normalize to their Devanagari equivalents.

## Raw listings

### Labels and locations

Start a name with a Devanagari letter from `अ` through `ह`. The exact pattern after Unicode NFC normalization is `[अ-ह][अ-हऀ-ः़-्०-९]*`. A name must be unique and must not be a register name. Reference it without the colon. Forward and backward references work. A label consumes no bytes.

~~~hasm
चक्र१:
घटाओ आर-सी-एक्स
अशून्य-पर-कूदो चक्र१
लौटो
~~~

A symbolic target follows the label when code moves. A numeric `सापेक्ष` target preserves a distance. At offset 20 a two-byte branch with `सापेक्ष -४` targets offset 18. The target can be outside the listing. Recalculate the displacement if the intended destination moves independently.

### Raw keywords

| Word | Syntax and meaning |
| --- | --- |
| `बाइट` | `बाइट N` emits one value in 0–255. Repeat the line for more bytes. Used for padding, data or bytes that cannot be faithfully decoded. |
| `रूप` | `रूप selector instruction` selects an encoding form. The instruction supplies the operation and operands. |
| `सापेक्ष` | `सापेक्ष N` specifies a signed branch displacement in bytes from the end of the instruction. Use in a compatible structured form. |
| `एक्स-ई-डी-` | Prefix identifying the Intel XED form namespace. The trailing hyphen joins the number directly. |
| `वैकल्पिक` | As a selector suffix, `.वैकल्पिक` chooses an equivalent alternate register encoding. As an operand tag it has a separate meaning described below. |

For a byte-exact file, use only `रूप` and `बाइट` as active lines. The reader emits each line in order and advances by its encoded length. A plain instruction or label switches to the general assembly path. That path can combine ordinary instructions and labels with supported forms. It has no general inline `बाइट` directive. Use `;@ .बाइट` in a compiler listing for bytes in a named section.

The first line of a recovered section or function is a comment such as `; फलन० 0x140001440  २३१ बाइट`. It records the name, original virtual address and length in bytes. Editing this comment changes neither the assembly origin nor the output length. The body determines the emitted bytes.

### Form selectors

A selector is one token without spaces. Capital letters below stand for numbers. The instruction follows a space. Form IDs belong to encoder tables and are distinct from opcode bytes.

| Pattern | Meaning |
| --- | --- |
| `F` | iced-x86 1.21.0 instruction code, using ordinary encoding choices. |
| `F.D.M` | iced-x86 form with displacement setting D and encoder mask M. Both fields are required. |
| `F:B.B…` | iced-x86 form with checked original bytes. |
| `एक्स-ई-डी-F` | Intel XED form ID, requiring compatible XED tables and library. |
| `एक्स-ई-डी-F.D` | XED form with a requested displacement size. |
| `एक्स-ई-डी-F.D.S.E` | XED form with a specific memory layout. |
| `एक्स-ई-डी-F.D.S.E.P` | Adds a prefix-order choice. |
| `एक्स-ई-डी-F.D.S.E.P.A` | Adds an alternate-encoding choice. |
| `एक्स-ई-डी-F.वैकल्पिक` | Alternate register encoding where supported. |
| `एक्स-ई-डी-F:B.B…` | XED form with checked original bytes. |

A colon introduces **one to fifteen** byte values separated by periods. It follows the bare form ID, without other suffixes. Each byte is 0–255. The reader decodes the entire sequence as one instruction and checks the form and rendered body. Preserve the canonical spacing and spelling of the body. To edit operands, remove the colon and byte sequence and let the encoder regenerate the bytes.

~~~hasm
रूप २८२ रखो आर-ए-एक्स, आर-बी-एक्स
रूप २८६ रखो आर-ए-एक्स, आर-बी-एक्स
रूप ५:१०२.१०३.७८.०.२३६ जोड़ो एस-पी-एल, आर-१३-एल
~~~

The first two lines have the same effect but produce `48 89 D8` and `48 8B C3` respectively. The last preserves `66 67 4E 00 EC`. See [selector fields](#selector-fields) for the platform-dependent values.

## Compiler listings

### Header and target

The first physical line has four fields after the semicolon. `हिंदी-असेंबली` identifies the format, `एक्स८६-६४` identifies the architecture, and the final two fields give the source language and target. Use one ASCII space between fields. The header has no version number. Include `;@ .इंटेल_वाक्यविन्यास बिना_उपसर्ग` before instructions so the native assembler reads the translated operands in Intel syntax. The header alone does not set this mode.

| Language | Original key | Meaning |
| --- | --- | --- |
| `सी` | `c` | C source |
| `सी-प्लस-प्लस` | `cpp` | C++ source, using the C++ driver |
| `भाष` | `bhash` | Bhash source. Linking needs the Bhash runtime from the compiler JAR. |
| `रस्ट` | `rust` | Rust library. Use `build -c` and link with the appropriate runtime separately. |
| `मध्यवर्ती` | `ir` | LLVM intermediate representation |
| `इंटेल` | `intel` | Intel-syntax assembly input |
| `बाहरी` | `external` | Other compiler front end |

| Target | Native triple | Object and link behavior |
| --- | --- | --- |
| `एक्स८६_६४-पीसी-विंडोज़-एमएसवीसी` | `x86_64-pc-windows-msvc` | Windows COFF. Default Windows link target. |
| `एक्स८६_६४-डब्ल्यू६४-विंडोज़-ग्नू` | `x86_64-w64-windows-gnu` | Windows GNU COFF. Use `build -c` in this bridge. |
| `एक्स८६_६४-अज्ञात-लिनक्स-ग्नू` | `x86_64-unknown-linux-gnu` | Linux ELF. Default Linux link target. |

`build -c` passes the named target to Clang. Linking requires the bridge's host target. Changing the header does not translate the program's calling convention or object records. The older spelling `; Hi-Assembly x86-64 c x86_64-pc-windows-msvc` is read using the original keys and triples above.

### Names, expressions and literal data

A compiler label must decode to a native identifier or a nonempty double-quoted name. The unquoted pattern is `[a-zA-Z_.$@][\w.$@]*`. The bridge accepts original native names for compatibility. For Hindi output use a named alias from the [alias tables](#named-aliases) or `चिह्न{…}`. A declaration and a reference must decode to the same name.

| Syntax | Meaning |
| --- | --- |
| `चिह्न{१०२.१११.१११}` | A symbol encoded as period-separated Unicode character codes. Here the decoded identifier is `foo`. The name must pass the native identifier check. |
| `"\{१०२.१११.१११}"` | Quoted data. The sequence inserts the characters `foo` into the native string. The quotes remain. |
| `"मुख्य"` | A string consisting entirely of Devanagari characters is converted to UTF-8 bytes written as three-digit octal escapes. Here the data is the Hindi word, even though unquoted `मुख्य` is an alias for `main`. |
| `"\३४०\२४४\२०५"` | Native octal escapes for bytes `E0 A4 85`, the UTF-8 representation of `अ`. These are string escapes, not numeric operands. |
| `"\"\\ "` | Native escapes for a quote and a backslash followed by a space. The native assembler interprets the escapes. |
| `".वर्ग-५"` | Quoted local symbol spelling. A quoted token beginning with a period is translated as a name, for example `".Lclass-5"`. |
| `;@ चिह्न{११०} = १६` | Symbol assignment, here `n = 16`. The bridge accepts a simple name and a single value or symbol, optionally negative. |
| `;@ .आकार फलन०, .-फलन०` | Native expression using the current location minus the symbol address. The native assembler evaluates directive expressions. |

Character codes are code points, not UTF-8 byte values. The writer uses Devanagari decimal. The reader accepts integer spellings in the code list. In quoted data the bridge maps Devanagari digits to ASCII except when converting a completely Devanagari string to UTF-8 escapes. Use explicit byte escapes for mixed text when exact bytes matter. A `\{…}` sequence can also preserve native escape spelling, for example `\{९२.११०}` restores `\n` before the assembler interprets it.

A native name may be a section, function, variable or external symbol. `.खंड२_१` is a label when followed by a colon. `;@ .खंड .केवल_पठन` is a section directive. The leading position after `;@ ` selects the directive vocabulary. Ordinary operand and label positions select the name vocabulary.

## Directive dictionary

Every row below requires the `;@ ` marker. The first column gives the Hindi spelling, the second the native directive. The syntax column gives common argument shapes. A dash means no arguments. Brackets in that column indicate optional arguments. The assembler checks target-specific argument rules and expressions. A translated name alone does not guarantee that a directive is legal on both COFF and ELF.

The bridge also accepts native dotted directives and can represent other names with `चिह्न{…}`. The tables enumerate its built-in Hindi spellings. The bridge rejects `.include` and `.incbin` (file inclusion), `.macro` (macro definition), `.irp` and `.irpc` (iteration over values or characters), and `.rept` (repetition). Use trusted compiler listings because active records are passed to the native assembler.

### Sections, symbols and syntax

| HASM | Native | Arguments | Effect |
| --- | --- | --- | --- |
| `.कोड` | `.text` | — | Select the usual executable code section. |
| `.डेटा` | `.data` | — | Select initialized writable data. |
| `.अप्रारंभित` | `.bss` | — | Select storage normally zeroed at load time. |
| `.खंड` | `.section` | `name[, flags[, type]]` | Select or create a named section. Flags and type depend on the object format. |
| `.सार्वजनिक` | `.globl` | `name` | Make a symbol visible to the linker across object files. |
| `.सर्वत्र` | `.global` | `name` | Alternate native spelling of the same global binding. |
| `.स्थानीय` | `.local` | `name` | Give the symbol local binding. |
| `.गुप्त` | `.hidden` | `name` | Set hidden visibility, typically in ELF. |
| `.दुर्बल` | `.weak` | `name` | Request weak binding so a strong definition can take precedence. |
| `.बाहरी` | `.extern` | `name` | Declare a name supplied elsewhere. Some assemblers already treat unresolved names as external. |
| `.प्रकार` | `.type` | `name, kind` or `number;` | Describe an ELF symbol's type or a COFF definition's numeric type. |
| `.आकार` | `.size` | `name, expression` | Set a symbol's size in bytes, typically in ELF. |
| `.निर्धारित` | `.set` | `name, expression` | Assign an absolute or relocatable value to a symbol. |
| `.समतुल्य` | `.equ` | `name, expression` | Define a symbolic value or alias. Reassignment rules depend on the assembler. |
| `.साझा` | `.comm` | `name, size[, alignment]` | Declare common storage, which the linker can combine across files. |
| `.स्थानीय_साझा` | `.lcomm` | `name, size[, alignment]` | Reserve local uninitialized storage. |
| `.इंटेल_वाक्यविन्यास` | `.intel_syntax` | `बिना_उपसर्ग` | Select Intel syntax for the reconstructed assembly. |
| `.परिभाषा` | `.def` | `name;` | Open a COFF symbol definition. |
| `.संग्रहवर्ग` | `.scl` | `number;` | Set the open COFF definition's storage class. |
| `.परिभाषांत` | `.endef` | — | Finish the COFF symbol definition. |

The following records describe a COFF function with static storage class 3 and function type 32. The separate label marks its actual location. Storage class 2 denotes an external symbol. Type 0 means no specific type.

~~~hasm
;@ .परिभाषा फलन०;
;@ .संग्रहवर्ग ३;
;@ .प्रकार ३२;
;@ .परिभाषांत
फलन०:
~~~

### Data, alignment and relocation

| HASM | Native | Arguments | Effect |
| --- | --- | --- | --- |
| `.बाइट` | `.byte` | `value[, …]` | Emit one byte per value. |
| `.लघु` | `.short` | `value[, …]` | Emit 16 bits per value on x86-64. |
| `.शब्द` | `.word` | `value[, …]` | Emit a machine assembler word, 16 bits on this target. |
| `.दीर्घ` | `.long` | `value[, …]` | Emit 32 bits per value. |
| `.चतुर्शब्द` | `.quad` | `value[, …]` | Emit 64 bits per value. A symbol expression can require a relocation. |
| `.शून्य` | `.zero` | `count[, fill]` | Reserve count bytes, normally zero-filled. |
| `.स्थान_आरक्षित` | `.space` | `count[, fill]` | Reserve count bytes with an optional fill byte. |
| `.अक्षर` | `.ascii` | `"text"[, …]` | Emit string bytes without a terminator. |
| `.शून्यांत_अक्षर` | `.asciz` | `"text"[, …]` | Emit each string with a trailing zero byte. |
| `.पाठ` | `.string` | `"text"[, …]` | Emit terminated string data on the supported targets. |
| `.घात_संरेखण` | `.p2align` | `power[, fill[, maximum]]` | Align to a multiple of 2 raised to power bytes. |
| `.बाइट_संरेखण` | `.balign` | `bytes[, fill[, maximum]]` | Align to a multiple of the specified byte count. |
| `.संरेखण` | `.align` | `boundary[, fill[, maximum]]` | Align using the target assembler's convention. Use the preceding two directives for explicit units. |
| `.खंड_सापेक्ष३२` | `.secrel32` | `symbol` | Request a 32-bit section-relative relocation in COFF, measured from the start of the symbol's section. |

An alignment directive can insert padding. The optional maximum limits how many bytes may be skipped. For example, `;@ .घात_संरेखण ४, 0x90` aligns to 16 bytes using fill byte 144. In contrast, `;@ .बाइट_संरेखण ४` requests a four-byte boundary. A native expression such as `;@ .दीर्घ .फलन_अंत२-.फलन_आरंभ२` stores a difference of locations.

### Source positions, unwind information and linker metadata

| HASM | Native | Arguments | Effect |
| --- | --- | --- | --- |
| `.फ़ाइल` | `.file` | `"path"` or `index ["directory"] "file"` | Identify the source or add a numbered file-table entry. |
| `.स्थान` | `.loc` | `file line [column] [options]` | Attach source coordinates and optional line-table state to subsequent code. |
| `.पहचान` | `.ident` | `"text"` | Record producer or identification text. |
| `.अपवाद_प्रक्रिया` | `.seh_proc` | `name` | Start Windows structured exception handling unwind information for a procedure. |
| `.ढेर_आवंटन` | `.seh_stackalloc` | `bytes` | Record the procedure's stack allocation in bytes. |
| `.रजिस्टर_सहेजो` | `.seh_pushreg` | `register` | Record a saved nonvolatile register pushed on the stack. |
| `.ढाँचा_निर्धारित` | `.seh_setframe` | `register, offset` | Record the frame register and its byte offset from the stack pointer. |
| `.प्रस्तावनांत` | `.seh_endprologue` | — | Mark the end of the Windows prologue. |
| `.अपवाद_प्रक्रियांत` | `.seh_endproc` | — | Finish the Windows unwind record. |
| `.वापसी_प्रक्रिया` | `.cfi_startproc` | — | Start call-frame information for unwinding a function. |
| `.ढाँचा_विस्थापन` | `.cfi_def_cfa_offset` | `offset` | Set the canonical frame address (CFA) offset in bytes, retaining the register. |
| `.ढाँचा_रजिस्टर` | `.cfi_def_cfa_register` | `register` | Change the CFA base register, retaining the offset. |
| `.ढाँचा_पता` | `.cfi_def_cfa` | `register, offset` | Define the CFA as register plus offset. |
| `.विस्थापन` | `.cfi_offset` | `register, offset` | Describe where a previous register value was saved relative to the CFA. |
| `.वापसी_प्रक्रियांत` | `.cfi_endproc` | — | Finish call-frame information. |
| `.पता_हस्ताक्षर` | `.addrsig` | — | Request an address-significance table for the linker. |
| `.पता_चिह्न` | `.addrsig_sym` | `name` | Mark a symbol whose distinct address matters to the program. |

Unwind records describe actual stack and register changes. They do not perform those changes. Keep the records consistent with the procedure when editing code. Source coordinates refer to the original source file, not the HASM line number.

### Directive arguments and operand words

| HASM | Native | Meaning |
| --- | --- | --- |
| `बिना_उपसर्ग` | `noprefix` | Register names in Intel syntax have no percent prefix. |
| `कथन` | `is_stmt` | In `.स्थान`, set the statement flag to 1 or 0. A value of 1 marks a recommended statement boundary for debugging. |
| `प्रस्तावना_अंत` | `prologue_end` | Mark a source position at the end of the function prologue. |
| `उपसंहार_आरंभ` | `epilogue_begin` | Mark a source position at the start of the epilogue. |
| `विस्थापन` | `offset` | In an Intel operand, request the symbol's address or offset as a value. |
| `@फलन` | `@function` | ELF symbol type for a function. |
| `@वस्तु` | `@object` | ELF symbol type for a data object. |
| `@डेटा` | `@progbits` | ELF section type for stored program bytes. |
| `@विशेषता.००` | `@feat.00` | COFF feature symbol. Its assigned bit mask describes object features. The sample assigns zero. |

For example, `;@ .स्थान १ २ २४ प्रस्तावना_अंत कथन १` identifies file 1, line 2, column 24. It marks the end of a prologue and a statement boundary. `;@ .खंड .केवल_पठन,"\{१००.११४}"` selects `.rdata` with COFF flags `dr` for readable data.

## Named aliases

These names represent native symbols. Their meaning comes from the section, compiler or runtime that defines them. For example, `पूर्णांक_छापो` names a routine. Merely mentioning the symbol does not invoke it. A numeric suffix such as `०` or `२_१` can follow a recognized name stem. The bridge restores the ASCII digits and underscores. A suffix identifies a particular instance, not a byte offset.

### Sections

| HASM | Native | Usual contents |
| --- | --- | --- |
| `.केवल_पठन` | `.rdata` | Read-only data in COFF. |
| `.पठनीय_डेटा` | `.rodata` | Read-only data in ELF. |
| `.भाष` | `.bhash` | Bhash program and build metadata. |
| `.दोषजाँच_संक्षेप` | `.debug_abbrev` | DWARF abbreviation definitions describing debug entries. |
| `.दोषजाँच_सूचना` | `.debug_info` | DWARF compilation units, types, functions and variables. |
| `.दोषजाँच_पाठ` | `.debug_str` | Shared debug strings. |
| `.दोषजाँच_सार्वजनिक_नाम` | `.debug_pubnames` | Index of public names. |
| `.दोषजाँच_सार्वजनिक_प्रकार` | `.debug_pubtypes` | Index of public types. |
| `.दोषजाँच_पंक्ति` | `.debug_line` | Address-to-source line mappings. |
| `.टिप्पणी.ग्नू_ढेर` | `.note.GNU-stack` | ELF stack execution requirement marker. |

### Program and runtime symbols

| HASM | Native | Role |
| --- | --- | --- |
| `मुख्य` | `main` | Conventional program entry function called by the runtime. |
| `भाष_प्रवेश` | `bhash_entry` | Bhash program entry routine. |
| `प्रकार_जाँच` | `bhash_is_type` | Type membership test. |
| `समानता_जाँच` | `bhash_any_equal` | Equality test for general Bhash values. |
| `दोषजाँच_संरचना` | `bhash_debug_schema` | Debug schema data for Bhash values and types. |
| `मान_समान` | `bh_value_same` | Runtime value comparison. |
| `अनुसरण_प्रवेश` | `bh_trace_enter` | Enter a traced call. |
| `अनुसरण_निकास` | `bh_trace_leave` | Leave a traced call. |
| `अनुसरण_स्थान` | `bh_trace_at` | Update the traced source position. |
| `मूल_सहेजो` | `bh_roots_push` | Register a set of garbage-collection roots. |
| `मूल_निकालो` | `bh_roots_pop` | Remove a registered set of roots. |
| `पूर्णांक_छापो` | `bh_print_int` | Print an integer value. |
| `छपाई_समाप्त` | `bh_print_end` | Finish a print operation. |
| `फलन` | `bfn` | Stem for numbered Bhash functions, such as `फलन०` for `bfn0`. |

### Local name stems

| HASM | Native | Role in generated listings |
| --- | --- | --- |
| `.खंड` | `.LBB` | Basic block. `.खंड२_१` denotes `.LBB2_1`. |
| `.फलन_आरंभ` | `.Lfunc_begin` | Start of a function's address range. |
| `.फलन_अंत` | `.Lfunc_end` | End of that range. |
| `.अस्थायी` | `.Ltmp` | Temporary compiler location. |
| `.पाठ` | `.Ltext` | Text or string data location. |
| `.पेटी_प्रकार` | `.Lbox_types` | Type list for a boxed value. |
| `.पेटी_सूचना` | `.Lbox_info` | Box descriptor. |
| `.पेटी_संदर्भ` | `.Lbox_refs` | Reference layout of a box. |
| `.पेटी_सफाई` | `.Lbox_gc` | Garbage-collection information for a box. |
| `.पेटी_नाम` | `.Lbox_name` | Name of the box type. |
| `.स्थिर_मूल` | `.Lstatic_roots` | Static garbage-collection roots. |
| `.भाष_निर्माण_सूचना` | `.Lbhash_build_info` | Bhash build metadata. |
| `.खंड_संक्षेप` | `.Lsection_abbrev` | Abbreviation section location. |
| `.खंड_सूचना` | `.Lsection_info` | Debug information section location. |
| `.संकलन_आरंभ` | `.Lcu_begin` | Compilation unit beginning. |
| `.दोषजाँच_आरंभ` | `.Ldebug_info_start` | Beginning of a debug information range. |
| `.दोषजाँच_अंत` | `.Ldebug_info_end` | End of that range. |
| `.सूचना_पाठ` | `.Linfo_string` | Debug string or string-table location. |
| `.सार्वजनिक_नाम_आरंभ` | `.LpubNames_start` | Start of the public-name index. |
| `.सार्वजनिक_नाम_अंत` | `.LpubNames_end` | End of the public-name index. |
| `.सार्वजनिक_प्रकार_आरंभ` | `.LpubTypes_start` | Start of the public-type index. |
| `.सार्वजनिक_प्रकार_अंत` | `.LpubTypes_end` | End of the public-type index. |
| `.खंड_पंक्ति` | `.Lsection_line` | Line information section location. |
| `.पंक्ति_सारणी_आरंभ` | `.Lline_table_start` | Start of a source line table. |
| `.आभासी_सारणी` | `.Lvtable` | Virtual method table. |
| `.अंतरफलक_सारणी` | `.Litable` | Interface dispatch table. |
| `.प्रकार` | `.Ltypes` | Type list. |
| `.प्रकार_सूचना` | `.Ltypeinfo` | Type descriptor. |
| `.संदर्भ` | `.Lrefs` | Reference layout or reference list. |
| `.वर्ग_नाम` | `.Lclassname` | Class name data. |
| `.वर्ग` | `.Lclass` | Class descriptor. |

The same spelling can occur in two positions. For example, `;@ .पाठ "मुख्य"` emits a terminated string, whereas `.पाठ०:` defines the label `.Ltext0`. A quoted name such as `".वर्ग-५"` can retain a hyphen in the native symbol. In a raw listing, dotted names and underscores fall outside the local label grammar.

## x86-64 notation

These controls belong to the current target. They modify an instruction or its operands. The [instruction reference](REFERENCE.md) describes where individual operations permit them. A modifier can be valid in one encoding path and unavailable in another.

### Register spelling

Join the Hindi letter names with ASCII hyphens. Treat a consecutive group of digits as one part. For example, `आर-ए-एक्स` is RAX, `आर-१२-डी` is R12D and `ज़ेड-एम-एम-३१` is ZMM31. For the low byte of R8–R15 the canonical suffix is `एल`, with `बी` also accepted in raw assembly. The compiler reader uses the canonical spelling.

| Latin | Hindi | Latin | Hindi | Latin | Hindi |
| --- | --- | --- | --- | --- | --- |
| A | ए | J | जे | S | एस |
| B | बी | K | के | T | टी |
| C | सी | L | एल | U | यू |
| D | डी | M | एम | V | वी |
| E | ई | N | एन | W | डब्ल्यू |
| F | एफ़ | O | ओ | X | एक्स |
| G | जी | P | पी | Y | वाई |
| H | एच | Q | क्यू | Z | ज़ेड |
| I | आई | R | आर | | |

The principal register families are general-purpose, segment, instruction pointer, control, debug, x87 stack, MMX, XMM, YMM, ZMM, mask, tile and bounds registers. A name's existence does not establish that a particular instruction can use it. `बी-एस-आर-०` names the special BSR0 operand in supported XED forms.

### Memory operands

~~~text
memory = [ <width> space ] [ <segment> ":" ] "[" <address> "]" { <tag> }
address = <absolute integer>
        | <base> [ "+" <index> [ "*" <scale> ] ] [ ("+" | "-") <offset> ]
        | <index> "*" <scale> [ ("+" | "-") <offset> ]
~~~

The width is in bits. The ordinary raw reader recognizes 8, 16, 32, 48, 64, 80, 128, 256 and 512. The compiler bridge translates the same widths except 48 to Intel pointer-size names. The selected instruction may infer or require a size. A scale is 1, 2, 4 or 8. The offset is in bytes. The ordinary reader accepts FS or GS segment overrides. The structured paths recognize additional segment registers where permitted.

| Example | Interpretation |
| --- | --- |
| `६४ [आर-एस-पी + १६]` | 64-bit data at stack pointer plus 16 bytes. |
| `32 [आर-ए-एक्स + आर-8*४ - 0r10]` | 32-bit data at base plus four times the index minus 16 bytes. |
| `[आर-सी-एक्स*८ + ३२]` | Scaled index with no base. |
| `[0x1000]` | Absolute address, subject to the encoding's address range. |
| `६४ एफ़-एस:[आर-ए-एक्स]` | 64-bit data with an FS segment override. |
| `[आर-आई-पी + १२]` | Instruction-pointer-relative memory address, 12 bytes beyond the instruction end. |
| `[आर-आई-पी + .पाठ०]` | Compiler listing with a symbolic location resolved by the assembler or linker. |

Use a signed 32-bit displacement for an ordinary 64-bit base or instruction pointer. A 32-bit address can wrap modulo 2³². The form and encoder may impose a smaller range or a scaled displacement. A memory width controls the size of the data, while `पता-३२` controls address calculation in supported forms.

### Prefixes and operand qualifiers

Prefixes precede the mnemonic. In an explicit form they follow the selector. The ordinary raw reader handles one leading prefix. Structured forms and compiler listings can recognize sequences of compatible prefixes. Operand qualifiers follow the mnemonic or precede the affected operand.

| Word | Meaning and placement |
| --- | --- |
| `दोहराकर` | Repeat a supported string operation using the count register. |
| `समान-तक` | Repeat a string comparison or scan while equal and the count permits. |
| `असमान-तक` | Repeat a string comparison or scan while unequal and the count permits. |
| `परमाणु` | Request a locked atomic memory operation on a supported destination. |
| `प्राप्ति` | Structured prefix for an acquire hint, XACQUIRE. |
| `मुक्ति` | Structured prefix for a release hint, XRELEASE. |
| `खंड-` | Attach the segment register name, as in `खंड-एफ़-एस`, to select a segment prefix in a structured form. |
| `पता-३२` | Request 32-bit addressing for supported implicit string addresses or XED absolute addresses. |
| `ध्वज-रहित` | Select an APX form that preserves status flags. |
| `शून्य-विस्तार` | Request a supported XED zero-extending destination form. |
| `आर-ई-एक्स-२` | Request a REX2 encoding. |
| `ई-वी-ई-एक्स` | Request an EVEX encoding. |
| `वी-ई-एक्स-२` | Request a two-byte VEX prefix. |
| `वी-ई-एक्स-३` | Request a three-byte VEX prefix. |
| `दीर्घ` | Before a supported branch label, request a 32-bit displacement. Before a suitable move operand, request the absolute or full-width encoding. Compiler listings use it before the move's operand list. |
| `लघु` | Before a transaction branch target, request a signed 16-bit displacement. Before a supported mask-branch target, request the short 8-bit form. |
| `भंडारण` | Before a bounds move's operands, select its store-direction encoding. |
| `१६-बिट` | Select a supported 16-bit stack or return form. |
| `६४-बिट` | Select a supported 64-bit stack or return form. |

### Operand tags and default flags

Write each tag in braces. A mask and zeroing tag belong on the destination. A broadcast tag belongs on the memory operand. Rounding and exception tags qualify supported arithmetic forms. The encoder checks whether the combination is legal.

| Tag | Meaning |
| --- | --- |
| `{के-१}` through `{के-७}` | Select a write mask. With masking alone, inactive elements retain their previous value. |
| `{शून्य}` | Zero inactive elements. Requires an active mask. |
| `{प्रसारण-N}` | Broadcast one memory element to N elements. The count must match the form. |
| `{निकटतम}` | Round to nearest. |
| `{नीचे}` | Round toward negative infinity. |
| `{ऊपर}` | Round toward positive infinity. |
| `{शून्य-की-ओर}` | Round toward zero. |
| `{अपवाद-रहित}` | Suppress floating-point exceptions where supported. |
| `{हटाओ}` | MVEX memory eviction hint. |
| `{वैकल्पिक}` | Select the alternate EVEX.b variant with a two-bit length/rounding field of 2 on supported BF16 conversions. |
| `{वैकल्पिक-०}`, `{वैकल्पिक-१}`, `{वैकल्पिक-२}`, `{वैकल्पिक-३}` | Explicit values 0–3 for that field. The canonical spelling for 2 is `{वैकल्पिक}`. |
| `{ध्वज=…}` | Default flag values for a conditional comparison or test when its condition is false. Place between the mnemonic and operands. |

`{ध्वज=०}` clears all four default flags. Otherwise join distinct names with `+`, without spaces. `कैरी` sets CF, `शून्य` sets ZF, `चिह्न` sets SF and `अतिप्रवाह` sets OF. Omitted flags are clear. For example, `{ध्वज=कैरी+शून्य}` sets CF and ZF. Here `चिह्न` names a flag. In `चिह्न{…}` it introduces a compiler symbol.

### MVEX tags

The four letters `अ`, `ब`, `च` and `द` denote input elements A, B, C and D within a group. The order in the tag gives the output sequence. These tags apply only to compatible MVEX forms.

| Tag | Meaning |
| --- | --- |
| `{चदअब}` | Reorder as C, D, A, B. |
| `{बअदच}` | Reorder as B, A, D, C. |
| `{दअचब}` | Reorder as D, A, C, B. |
| `{अअअअ}`, `{बबबब}`, `{चचचच}`, `{दददद}` | Replicate A, B, C or D respectively. |
| `{एक}` | Broadcast one memory element. |
| `{चार}` | Broadcast a group of four memory elements. |
| `{दशमलव-१६}` | Use a 16-bit floating-point memory conversion. |
| `{अचिह्नित-८}`, `{सच्चिह्न-८}` | Use unsigned or signed 8-bit integer memory conversion. |
| `{अचिह्नित-१६}`, `{सच्चिह्न-१६}` | Use unsigned or signed 16-bit integer memory conversion. |

### Selector fields

For iced-x86, D is 0, 1, 4 or 8. It selects no displacement, a short displacement, a full 32-bit-address displacement or a full 64-bit-address displacement, respectively. The setting 8 can still encode a four-byte displacement on the wire. M is a mask from 0 through 15. Add 1 to prevent a two-byte VEX prefix, 2 to set an ignored W bit and 4 or 8 to set the low or high ignored length bit. Only applicable bits affect a particular instruction.

For Intel XED, the fields describe the actual layout. The encoder checks the resulting form and operands.

| Field | Values |
| --- | --- |
| D | Displacement bytes. Use 0 for none, 1 for a short displacement or 4 for a full displacement. A compressed displacement still uses the effective byte offset in the operand. |
| S | Scale-index-base (SIB) byte. 0 omits it. Values 1, 2, 3 and 4 select scales 1, 2, 4 and 8. The scale bits may survive even when there is no index. |
| E | Address extension mask from 0 to 15. From the low bit upward the fields are B3, X3, B4 and X4. |
| P | 0 uses default order. 1 requests prefix bytes `67 66` instead of `66 67` where applicable. |
| A | 0 uses the ordinary encoding. 1 selects the alternate CTEST /1, SHL /6 or alternate EVEX.W on eligible 32-bit-address ENQCMD, ENQCMDS and MOVDIR64B forms. |

The following line selects form 3380 with no displacement, a SIB byte at scale 8 and no address extension bits. It encodes as `62 F5 6D 48 58 0C E0`. The suffix `.वैकल्पिक` selects a supported alternate register encoding, independent of the braced operand tag.

~~~hasm
रूप एक्स-ई-डी-३३८०.०.४.० वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१, ज़ेड-एम-एम-२, ५१२ [आर-ए-एक्स]
~~~

## Implementation and verification

The [raw reader](../hindi.py) handles numbers, label resolution and ordinary assembly. The [compiler bridge](../native.py) reads headers and records. The [spelling tables](../scaffold.py) define the Hindi directive and symbol vocabulary. The [structured encoder](../forms.py) and [XED encoder](../xed_codec.py) define form selectors and tags. The [executable reader](../executable.py) emits recovered listings.

To check a raw file, assemble it, disassemble the bytes with `--forms` and assemble the result again. Compare the two binary files byte for byte. For a compiler file, use `build -c` and inspect the object's sections, symbols and relocations. The [program tests](../test_program.py) and [form tests](../test_forms.py) exercise both paths.
