import dev.bhash.backend.ManagedEmitter;
import dev.bhash.backend.llvm.LlvmEmitter;
import dev.bhash.backend.llvm.NativePlatform;
import dev.bhash.backend.llvm.NativeToolchain;
import dev.bhash.frontend.SourceFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

// Use the compiler JAR's own SDK selection and Windows linker handling.
public class BhashBridge {
    private static void link(String[] args) throws Exception {
        Path work = Path.of(args[1]).toAbsolutePath();
        var tools = NativeToolchain.require(work);
        if (!tools.target().equals(args[2])) {
            throw new IllegalArgumentException("The listing must target " + tools.target());
        }
        String clang = tools.clang();
        String target = "--target=" + tools.target();
        NativeToolchain.run(work, List.of(clang, target, "-c", "program.s", "-o", "program.o"));
        NativeToolchain.run(work, List.of(clang, target, "-std=c17", "-O2", "-c",
                "bhash_runtime.c", "-o", "runtime.o"));
        var command = new ArrayList<>(List.of(clang, target, "program.o", "runtime.o", "-lm"));
        if (NativePlatform.windows()) {
            command.add("-lshell32");
            command.add("-Wl,--no-insert-timestamp");
        }
        for (int i = 3; i < args.length; i++) command.add(args[i]);
        command.add("-o");
        command.add("program" + NativePlatform.executableSuffix());
        NativeToolchain.run(work, command);
    }

    public static void main(String[] args) throws Exception {
        if (args[0].equals("--link")) {
            link(args);
            return;
        }
        Path input = Path.of(args[0]);
        var source = new SourceFile(input.getFileName().toString(), Files.readString(input));
        var program = ManagedEmitter.core(List.of(source));
        if (program.foreignRuntime() || program.database() || program.networking()
                || program.python() || program.server() || program.authentication()) {
            throw new IllegalArgumentException("This bridge supports the standalone Bhash runtime only");
        }
        Files.writeString(Path.of(args[1]), LlvmEmitter.emit(program));
    }
}
