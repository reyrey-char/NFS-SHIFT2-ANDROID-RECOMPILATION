package android.os;

import java.io.Closeable;
import java.io.FileDescriptor;
import java.io.IOException;

/** Minimal host-JVM stand-in for Android's ParcelFileDescriptor. */
public final class ParcelFileDescriptor implements Closeable {
    private final FileDescriptor fileDescriptor;
    private boolean closed;
    public ParcelFileDescriptor(FileDescriptor fileDescriptor) {
        this.fileDescriptor = fileDescriptor;
    }
    public FileDescriptor getFileDescriptor() {
        return fileDescriptor;
    }
    @Override public void close() throws IOException {
        closed = true;
        // The FileInputStream owned by Iso9660Reader closes the shared descriptor.
    }
    public boolean isClosed() {
        return closed;
    }
}
