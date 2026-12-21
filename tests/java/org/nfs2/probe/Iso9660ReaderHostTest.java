package org.nfs2.probe;

import android.os.ParcelFileDescriptor;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.util.List;

public final class Iso9660ReaderHostTest {
    private static final int SECTOR = 2048;
    public static void main(String[] args) throws Exception {
        acceptsValidEmptyRoot();
        rejectsDirectoryOutsideLogicalVolume();
        closesDescriptorWhenConstructionFails();
        System.out.println("ISO-9660 host tests passed.");
    }

    private static void acceptsValidEmptyRoot() throws Exception {
        File image = buildIso(24, 24, 20);
        try (RandomAccessFile file = new RandomAccessFile(image, "r");
             Iso9660Reader reader = new Iso9660Reader(new ParcelFileDescriptor(file.getFD()))) {
            List<Iso9660Reader.BffFile> files = reader.findBffFiles();
            check(files.isEmpty(), "valid empty root should contain no BFF files");
        } finally {
            Files.deleteIfExists(image.toPath());
        }
    }

    private static void rejectsDirectoryOutsideLogicalVolume() throws Exception {
        // The physical file has 24 sectors, but the PVD declares only 21.
        // Root extent 22 is physically readable but logically outside the ISO.
        File image = buildIso(21, 24, 22);
        try (RandomAccessFile file = new RandomAccessFile(image, "r");
             Iso9660Reader reader = new Iso9660Reader(new ParcelFileDescriptor(file.getFD()))) {
            expectIo(reader::findBffFiles, "directory outside logical volume");
        } finally {
            Files.deleteIfExists(image.toPath());
        }
    }

    private static void closesDescriptorWhenConstructionFails() throws Exception {
        File image = File.createTempFile("nfs2-iso-invalid-", ".iso");
        try {
            Files.write(image.toPath(), new byte[SECTOR]);
            try (RandomAccessFile file = new RandomAccessFile(image, "r")) {
                ParcelFileDescriptor descriptor = new ParcelFileDescriptor(file.getFD());
                expectIo(() -> new Iso9660Reader(descriptor), "undersized ISO");
                check(descriptor.isClosed(), "constructor failure must close the parcel descriptor");
            }
        } finally {
            Files.deleteIfExists(image.toPath());
        }
    }

    private static File buildIso(int volumeSectors, int physicalSectors, int rootExtent) throws IOException {
        File image = File.createTempFile("nfs2-iso-test-", ".iso");
        byte[] bytes = new byte[physicalSectors * SECTOR];
        byte[] pvd = new byte[SECTOR];
        pvd[0] = 1;
        pvd[1] = 'C'; pvd[2] = 'D'; pvd[3] = '0'; pvd[4] = '0'; pvd[5] = '1'; pvd[6] = 1;
        both32(pvd, 80, volumeSectors);
        directoryRecord(pvd, 156, rootExtent, SECTOR, true, new byte[]{0});
        System.arraycopy(pvd, 0, bytes, 16 * SECTOR, SECTOR);

        byte[] terminator = new byte[SECTOR];
        terminator[0] = (byte) 255;
        terminator[1] = 'C'; terminator[2] = 'D'; terminator[3] = '0';
        terminator[4] = '0'; terminator[5] = '1'; terminator[6] = 1;
        System.arraycopy(terminator, 0, bytes, 17 * SECTOR, SECTOR);

        if (rootExtent < physicalSectors) {
            byte[] root = new byte[SECTOR];
            int pos = directoryRecord(root, 0, rootExtent, SECTOR, true, new byte[]{0});
            directoryRecord(root, pos, rootExtent, SECTOR, true, new byte[]{1});
            System.arraycopy(root, 0, bytes, rootExtent * SECTOR, SECTOR);
        }
        Files.write(image.toPath(), bytes);
        return image;
    }

    private static int directoryRecord(byte[] out, int offset, int extent, int size,
                                       boolean directory, byte[] identifier) {
        int length = 33 + identifier.length + ((identifier.length & 1) == 0 ? 1 : 0);
        out[offset] = (byte) length;
        both32(out, offset + 2, extent);
        both32(out, offset + 10, size);
        out[offset + 25] = (byte) (directory ? 2 : 0);
        out[offset + 32] = (byte) identifier.length;
        System.arraycopy(identifier, 0, out, offset + 33, identifier.length);
        return offset + length;
    }

    private static void both32(byte[] out, int offset, long value) {
        for (int i = 0; i < 4; i++) out[offset + i] = (byte) (value >>> (8 * i));
        for (int i = 0; i < 4; i++) out[offset + 4 + i] = (byte) (value >>> (8 * (3 - i)));
    }

    private static void expectIo(IoAction action, String label) throws Exception {
        try {
            action.run();
            throw new AssertionError("Expected IOException: " + label);
        } catch (IOException expected) {
            // Expected rejection.
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private interface IoAction { void run() throws Exception; }
}
