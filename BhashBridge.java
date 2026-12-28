import dev.bhash.backend.ManagedEmitter;
import dev.bhash.backend.llvm.LlvmEmitter;
import dev.bhash.frontend.SourceFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

// Bhash 0.34.0 exposes its native IR emitter through the compiler JAR.
public class BhashBridge {
    public static void main(String[] args) throws Exception {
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
