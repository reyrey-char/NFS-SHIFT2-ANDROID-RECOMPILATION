package org.nfs2.probe;
import java.io.IOException;
/** Host-only JNI signature shim; the Android app provides the real Activity class. */
public final class MainActivity {
    static {
        String xmemLibrary = System.getProperty("nfs2.xmem.library");
        String jniLibrary = System.getProperty("nfs2.jni.library");
        if (xmemLibrary != null && jniLibrary != null) {
            System.load(xmemLibrary);
            System.load(jniLibrary);
        }
    }
    private MainActivity() { }
    public static native byte[] nativeDecodeXMem(byte[] input, long expectedOutputSize, long expectedStoredCrc32) throws IOException;
}
