package android.os;

import java.io.Closeable;
import java.io.FileDescriptor;
import java.io.IOException;

/** Minimal host-JVM stand-in for Android's ParcelFileDescriptor. */
public final class ParcelFileDescriptor implements Closeable {
    private final FileDescriptor fileDescriptor;
    public ParcelFileDescriptor(FileDescriptor fileDescriptor) {
        this.fileDescriptor = fileDescriptor;
    }
    public FileDescriptor getFileDescriptor() {
        return fileDescriptor;
    }
    @Override public void close() throws IOException {
        // The FileInputStream owned by Iso9660Reader closes the shared descriptor.
    }
}
