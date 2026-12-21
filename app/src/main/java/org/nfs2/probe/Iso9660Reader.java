package org.nfs2.probe;

import android.os.ParcelFileDescriptor;

import java.io.Closeable;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.FileInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Read-only ISO-9660 directory reader. Copies only the chosen BFF payload, never the whole ISO. */
final class Iso9660Reader implements Closeable {
    private static final int SECTOR = 2048;
    private static final int MAX_FILES = 100000;
    private static final long MAX_DIRECTORY_BYTES = 64L << 20;
    private final ParcelFileDescriptor descriptor;
    private final FileInputStream stream;
    private final FileChannel channel;
    private final long length;
    private final long volumeBytes;
    private final boolean joliet;

    static final class BffFile {
        final String path;
        final long offset;
        final long size;
        BffFile(String path, long offset, long size) {
            this.path = path; this.offset = offset; this.size = size;
        }
        @Override public String toString() {
            return path + " (" + size + " bytes)";
        }
    }

    Iso9660Reader(ParcelFileDescriptor descriptor) throws IOException {
        this.descriptor = descriptor;
        this.stream = new FileInputStream(descriptor.getFileDescriptor());
        this.channel = stream.getChannel();
        this.length = channel.size();
        try {
            if (length < 17L * SECTOR) throw new IOException("ISO is too small to contain an ISO-9660 volume descriptor.");
            Descriptor primary = null;
            Descriptor supplementary = null;
            for (int sector = 16; sector < 80; sector++) {
                byte[] block = read((long) sector * SECTOR, SECTOR);
                if (block[1] != 'C' || block[2] != 'D' || block[3] != '0'
                        || block[4] != '0' || block[5] != '1' || block[6] != 1) break;
                int type = block[0] & 255;
                if (type == 1 && primary == null) primary = descriptor(block, false);
                if (type == 2 && supplementary == null
                        && block[88] == '%' && block[89] == '/' && (block[90] == '@' || block[90] == 'C' || block[90] == 'E')) {
                    supplementary = descriptor(block, true);
                }
                if (type == 255) break;
            }
            Descriptor chosen = supplementary != null ? supplementary : primary;
            if (chosen == null) throw new IOException("ISO-9660 primary volume descriptor not found (UDF-only images are not supported yet).");
            if (chosen.volumeBytes < 17L * SECTOR || chosen.volumeBytes > length)
                throw new IOException("ISO volume size is invalid or exceeds the selected document.");
            this.volumeBytes = chosen.volumeBytes;
            this.joliet = chosen.joliet;
            this.root = chosen.root;
        } catch (IOException | RuntimeException failure) {
            try { stream.close(); } catch (IOException closeFailure) { failure.addSuppressed(closeFailure); }
            try { descriptor.close(); } catch (IOException closeFailure) { failure.addSuppressed(closeFailure); }
            throw failure;
        }
    }

    private final Record root;
    private static final class Descriptor {
        final long volumeBytes; final Record root; final boolean joliet;
        Descriptor(long bytes, Record root, boolean joliet) { this.volumeBytes=bytes; this.root=root; this.joliet=joliet; }
    }
    private static final class Record {
        final long extent, size; final boolean directory; final String name;
        Record(long extent, long size, boolean directory, String name) {
            this.extent=extent; this.size=size; this.directory=directory; this.name=name;
        }
    }
    private Descriptor descriptor(byte[] block, boolean isJoliet) throws IOException {
        long sectors = both32(block, 80);
        long bytes = sectors * SECTOR;
        Record rootRecord = parseRecord(block, 156, 0, isJoliet);
        if (!rootRecord.directory) throw new IOException("ISO root record is not a directory.");
        return new Descriptor(bytes, rootRecord, isJoliet);
    }

    List<BffFile> findBffFiles() throws IOException {
        List<BffFile> found = new ArrayList<>();
        ArrayDeque<RecordPath> queue = new ArrayDeque<>();
        Set<String> visited = new HashSet<>();
        queue.add(new RecordPath(root, ""));
        int visitedCount = 0;
        while (!queue.isEmpty()) {
            RecordPath current = queue.removeFirst();
            String identity = current.record.extent + ":" + current.record.size;
            if (!visited.add(identity)) continue;
            if (++visitedCount > MAX_FILES) throw new IOException("ISO directory count exceeds the safety limit.");
            if (current.record.size > MAX_DIRECTORY_BYTES)
                throw new IOException("ISO directory exceeds the 64 MiB safety limit: " + current.path);
            byte[] data = read(current.record.extent * SECTOR, (int) current.record.size);
            int pos = 0;
            while (pos < data.length) {
                int recordLength = data[pos] & 255;
                if (recordLength == 0) {
                    pos = ((pos / SECTOR) + 1) * SECTOR;
                    continue;
                }
                if (recordLength < 34 || pos + recordLength > data.length)
                    throw new IOException("Malformed ISO directory record in " + current.path);
                Record entry = parseRecord(data, pos, recordLength, joliet);
                pos += recordLength;
                if (entry.name.equals(".") || entry.name.equals("..")) continue;
                String childPath = current.path.isEmpty() ? entry.name : current.path + "/" + entry.name;
                if (entry.directory) {
                    queue.addLast(new RecordPath(entry, childPath));
                } else if (entry.name.toLowerCase(java.util.Locale.ROOT).endsWith(".bff")
                        && entry.size >= 4 && entry.size <= (1L << 30)) {
                    found.add(new BffFile(childPath, entry.extent * SECTOR, entry.size));
                }
                if (found.size() > 10000) throw new IOException("ISO contains too many BFF candidates.");
            }
        }
        found.sort(Comparator.comparingLong((BffFile f) -> f.size).reversed());
        return found;
    }

    private static final class RecordPath {
        final Record record; final String path;
        RecordPath(Record r, String p) { record=r; path=p; }
    }

    File copyBff(BffFile entry, File destination) throws IOException {
        if (entry.offset < 0 || entry.size < 4 || entry.offset > volumeBytes || entry.size > volumeBytes - entry.offset)
            throw new IOException("BFF extent is outside ISO volume bounds.");
        try (FileOutputStream output = new FileOutputStream(destination)) {
            long position = entry.offset, remaining = entry.size;
            ByteBuffer buffer = ByteBuffer.allocate(128 * 1024);
            while (remaining > 0) {
                buffer.clear();
                buffer.limit((int) Math.min(buffer.capacity(), remaining));
                int read = channel.read(buffer, position);
                if (read <= 0) throw new IOException("Unexpected end of ISO while reading " + entry.path);
                output.write(buffer.array(), 0, read);
                position += read;
                remaining -= read;
            }
        }
        return destination;
    }

    private byte[] read(long offset, int size) throws IOException {
        long limit = volumeBytesOrFile();
        if (offset < 0 || size < 0 || offset > limit || size > limit - offset)
            throw new IOException("ISO read is outside volume bounds.");
        ByteBuffer buffer = ByteBuffer.allocate(size);
        long position = offset;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count <= 0) throw new IOException("Unexpected end of ISO document.");
            position += count;
        }
        return buffer.array();
    }
    // During descriptor discovery volumeBytes is not initialized yet; afterward
    // every directory read is constrained to the logical ISO volume, not file padding.
    private long volumeBytesOrFile() { return volumeBytes > 0 ? volumeBytes : length; }

    private static Record parseRecord(byte[] data, int offset, int available, boolean isJoliet) throws IOException {
        int recordLength = data[offset] & 255;
        if (recordLength < 34 || (available != 0 && recordLength > available))
            throw new IOException("Invalid ISO directory record length.");
        long extent = both32(data, offset + 2);
        long size = both32(data, offset + 10);
        int flags = data[offset + 25] & 255;
        int nameLength = data[offset + 32] & 255;
        if (33 + nameLength > recordLength) throw new IOException("Invalid ISO file identifier length.");
        String name;
        if (nameLength == 1 && data[offset + 33] == 0) name = ".";
        else if (nameLength == 1 && data[offset + 33] == 1) name = "..";
        else if (isJoliet) {
            if ((nameLength & 1) != 0) throw new IOException("Invalid Joliet identifier length.");
            name = new String(data, offset + 33, nameLength, java.nio.charset.StandardCharsets.UTF_16BE);
        } else {
            name = new String(data, offset + 33, nameLength, java.nio.charset.StandardCharsets.US_ASCII);
        }
        int version = name.indexOf(';');
        if (version >= 0) name = name.substring(0, version);
        if (name.endsWith(".")) name = name.substring(0, name.length() - 1);
        return new Record(extent, size, (flags & 2) != 0, name);
    }
    private static long both32(byte[] data, int offset) throws IOException {
        long le = (data[offset] & 255L) | ((data[offset+1] & 255L) << 8)
                | ((data[offset+2] & 255L) << 16) | ((data[offset+3] & 255L) << 24);
        long be = ((data[offset+4] & 255L) << 24) | ((data[offset+5] & 255L) << 16)
                | ((data[offset+6] & 255L) << 8) | (data[offset+7] & 255L);
        if (le != be) throw new IOException("ISO both-endian field mismatch.");
        return le;
    }
    @Override public void close() throws IOException {
        try { stream.close(); } finally { descriptor.close(); }
    }
}
