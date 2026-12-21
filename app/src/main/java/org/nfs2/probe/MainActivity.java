package org.nfs2.probe;

import android.app.Activity;
import android.content.Intent;
import android.content.ContentResolver;
import android.database.Cursor;
import android.provider.DocumentsContract;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.os.Bundle;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.CRC32;

public final class MainActivity extends Activity implements SurfaceHolder.Callback {
    private static final int REQUEST_OPEN_BFF = 4102;
    private static final int REQUEST_OPEN_EXE = 4103;
    private static final int REQUEST_SCAN_FOLDER = 4104;
    private static final int MAX_SCAN_FILES = 50000;
    private static final int MAX_SCAN_DIRECTORIES = 10000;
    private static final long MAX_BFF_ARCHIVE_BYTES = 1024L * 1024L * 1024L;
    private final ExecutorService assetExecutor = Executors.newSingleThreadExecutor();
    private volatile boolean activityDestroyed;
    private Button openBffButton;
    private Button openExeButton;
    private Button scanFolderButton;
    private TextView bffDetails;
    static {
        System.loadLibrary("xmemlzx");
        System.loadLibrary("nfs2_android_probe");
    }

    private static native String nativeTarget();
    private static native String nativeVulkanReport();
    private static native String nativeCpuTranslationReport();
    private static native String nativeGoXMemReport();
    private static native byte[] nativeDecodeXMem(byte[] input, long expectedOutputSize,
                                                   long expectedStoredCrc32) throws IOException;
    private static native String nativeSurfaceReport(Surface surface);

    private TextView surfaceDetails;
    private SurfaceView surfaceView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER_VERTICAL);
        int pad = (int) (20 * getResources().getDisplayMetrics().density);
        layout.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText("NFS SHIFT 2 — Android ARM64");
        title.setTextSize(22);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);

        TextView details = new TextView(this);
        details.setText(
                "Native library: loaded\n" +
                "Target: " + nativeTarget() + "\n\n" +
                "CPU translation proof:\n" + nativeCpuTranslationReport() + "\n\n" +
                "Go XMem decoder integration:\n" + nativeGoXMemReport() + "\n\n" +
                nativeVulkanReport() + "\n\n" +
                "Diagnostic only: Vulkan surface/swapchain probe; no game code, assets, or game renderer is included.");
        details.setTextSize(15);

        openBffButton = new Button(this);
        openBffButton.setText("Open game ISO or BFF archive");
        openBffButton.setOnClickListener(view -> openBffPicker());

        openExeButton = new Button(this);
        openExeButton.setText("Validate extracted SHIFT2U.exe");
        openExeButton.setOnClickListener(view -> openExePicker());
        scanFolderButton = new Button(this);
        scanFolderButton.setText("Scan extracted game folder");
        scanFolderButton.setOnClickListener(view -> openFolderPicker());

        bffDetails = new TextView(this);
        bffDetails.setText("Choose the game ISO directly or an extracted BFF. ISO mode reads one embedded BFF without extracting the whole disc.");
        bffDetails.setTextSize(14);

        surfaceDetails = new TextView(this);
        surfaceDetails.setText("Android surface: waiting for SurfaceView.");
        surfaceDetails.setTextSize(15);

        surfaceView = new SurfaceView(this);
        surfaceView.getHolder().addCallback(this);
        int surfaceHeight = (int) (96 * getResources().getDisplayMetrics().density);

        ScrollView scroll = new ScrollView(this);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.addView(title);
        content.addView(details);
        content.addView(openBffButton);
        content.addView(openExeButton);
        content.addView(scanFolderButton);
        content.addView(bffDetails);
        content.addView(surfaceDetails);
        content.addView(surfaceView, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, surfaceHeight));
        scroll.addView(content);
        layout.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
        setContentView(layout);
    }


    private void openBffPicker() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        startActivityForResult(intent, REQUEST_OPEN_BFF);
    }

    private void openExePicker() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        startActivityForResult(intent, REQUEST_OPEN_EXE);
    }

    private void openFolderPicker() {
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), REQUEST_SCAN_FOLDER);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK || data == null) return;
        Uri uri = data.getData();
        if (uri == null) {
            bffDetails.setText("Selected document returned no file URI.");
            return;
        }
        if (requestCode == REQUEST_SCAN_FOLDER) {
            scanFolderButton.setEnabled(false);
            bffDetails.setText("Scanning selected game folder and subfolders...");
            assetExecutor.execute(() -> scanGameFolder(uri));
            return;
        }
        if (requestCode == REQUEST_OPEN_EXE) {
            openExeButton.setEnabled(false);
            bffDetails.setText("Checking extracted SHIFT2U.exe PE headers...");
            assetExecutor.execute(() -> inspectSelectedExe(uri));
            return;
        }
        if (requestCode != REQUEST_OPEN_BFF) return;
        if (uri == null) {
            bffDetails.setText("BFF selection returned no file URI.");
            return;
        }
        openBffButton.setEnabled(false);
        bffDetails.setText("Detecting ISO/BFF and locating an archive...");
        assetExecutor.execute(() -> inspectSelectedBff(uri));
    }

    /** Recursively inventories an extracted game folder using Android's Storage Access Framework. */
    private void scanGameFolder(Uri treeUri) {
        int directories = 0;
        int files = 0;
        long totalBytes = 0;
        java.util.ArrayDeque<Uri> pending = new java.util.ArrayDeque<>();
        java.util.List<String> executables = new java.util.ArrayList<>();
        java.util.List<String> archives = new java.util.ArrayList<>();
        java.util.List<String> libraries = new java.util.ArrayList<>();
        try {
            String rootId = DocumentsContract.getTreeDocumentId(treeUri);
            pending.add(DocumentsContract.buildDocumentUriUsingTree(treeUri, rootId));
            ContentResolver resolver = getContentResolver();
            while (!pending.isEmpty()) {
                Uri directory = pending.removeFirst();
                if (++directories > MAX_SCAN_DIRECTORIES) throw new IOException("Folder scan directory safety limit reached.");
                String id = DocumentsContract.getDocumentId(directory);
                Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, id);
                try (Cursor cursor = resolver.query(children, new String[]{DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_SIZE}, null, null, null)) {
                    if (cursor == null) throw new IOException("Storage provider could not list a folder.");
                    while (cursor.moveToNext()) {
                        if (++files > MAX_SCAN_FILES) throw new IOException("Folder scan file safety limit reached.");
                        String childId = cursor.getString(0);
                        String name = cursor.getString(1);
                        String mime = cursor.getString(2);
                        long size = cursor.isNull(3) ? -1 : cursor.getLong(3);
                        if (DocumentsContract.Document.MIME_TYPE_DIR.equals(mime)) {
                            pending.addLast(DocumentsContract.buildDocumentUriUsingTree(treeUri, childId));
                            continue;
                        }
                        String lower = name == null ? "" : name.toLowerCase(Locale.ROOT);
                        String item = (name == null ? childId : name) + " (" + size + " bytes)";
                        if (size > 0) totalBytes += size;
                        if (lower.endsWith(".exe")) executables.add(item);
                        else if (lower.endsWith(".bff")) archives.add(item);
                        else if (lower.endsWith(".dll")) libraries.add(item);
                    }
                }
            }
            final String report = "Game folder scan: PASS\nDirectories scanned: " + directories + "\nFiles found: " + files + "\nKnown file sizes: " + totalBytes + " bytes\n\nExecutables (" + executables.size() + "):\n" + formatScanList(executables) + "\nBFF archives (" + archives.size() + "):\n" + formatScanList(archives) + "\nDLL libraries (" + libraries.size() + "):\n" + formatScanList(libraries) + "\n\nInventory only; files are not executed. Select SHIFT2U.exe to validate it and a BFF/ISO to test decoding.";
            runOnUiThread(() -> { if (!activityDestroyed) { bffDetails.setText(report); scanFolderButton.setEnabled(true); } });
        } catch (Exception error) {
            final String message = "Game folder scan failed: " + error.getMessage();
            runOnUiThread(() -> { if (!activityDestroyed) { bffDetails.setText(message); scanFolderButton.setEnabled(true); } });
        }
    }

    private static String formatScanList(java.util.List<String> values) {
        if (values.isEmpty()) return "(none)";
        StringBuilder out = new StringBuilder();
        for (String value : values) out.append(" • ").append(value).append('\n');
        return out.toString();
    }

    /** Validate an extracted Windows executable without attempting to execute it on Android. */
    private void inspectSelectedExe(Uri uri) {
        try (InputStream input = getContentResolver().openInputStream(uri)) {
            if (input == null) throw new IOException("Unable to open the selected executable.");
            byte[] dos = new byte[64];
            readFully(input, dos, 0, dos.length);
            if (dos[0] != 'M' || dos[1] != 'Z') throw new IOException("Selected file has no DOS MZ signature; choose SHIFT2U.exe.");
            long peOffset = (dos[0x3c] & 255L) | ((dos[0x3d] & 255L) << 8) | ((dos[0x3e] & 255L) << 16) | ((dos[0x3f] & 255L) << 24);
            if (peOffset < dos.length || peOffset > 16L * 1024 * 1024) throw new IOException("PE header offset is outside the supported safety bound.");
            long remaining = peOffset - dos.length;
            while (remaining > 0) {
                long skipped = input.skip(remaining);
                if (skipped <= 0) { if (input.read() < 0) throw new IOException("Unexpected end of executable before PE header."); skipped = 1; }
                remaining -= skipped;
            }
            byte[] header = new byte[26];
            readFully(input, header, 0, header.length);
            if (header[0] != 'P' || header[1] != 'E' || header[2] != 0 || header[3] != 0) throw new IOException("Invalid PE signature.");
            int machine = (header[4] & 255) | ((header[5] & 255) << 8);
            int magic = (header[24] & 255) | ((header[25] & 255) << 8);
            String architecture = machine == 0x014c ? "x86-32 (I386)" : machine == 0x8664 ? "x86-64 (AMD64)" : String.format(Locale.US, "unknown 0x%04x", machine);
            String format = magic == 0x010b ? "PE32" : magic == 0x020b ? "PE32+" : String.format(Locale.US, "unknown 0x%04x", magic);
            if (machine != 0x014c || magic != 0x010b) throw new IOException("Found " + architecture + ", " + format + "; expected original x86-32 PE32 game executable.");
            final String report = "Executable validation: PASS\nSelected: " + uri.getLastPathSegment() + "\nFormat: " + format + "\nArchitecture: " + architecture + "\nPE header offset: " + peOffset + "\n\nThis confirms the extracted executable is x86-32 PE32. It does not launch the game yet.\nValidate game assets separately with the ISO/BFF button.";
            runOnUiThread(() -> { if (!activityDestroyed) { bffDetails.setText(report); openExeButton.setEnabled(true); } });
        } catch (Exception error) {
            final String message = "EXE validation failed: " + error.getMessage();
            runOnUiThread(() -> { if (!activityDestroyed) { bffDetails.setText(message); openExeButton.setEnabled(true); } });
        }
    }

    private static void readFully(InputStream input, byte[] buffer, int offset, int length) throws IOException {
        int done = 0;
        while (done < length) { int count = input.read(buffer, offset + done, length - done); if (count < 0) throw new IOException("Unexpected end of executable."); if (count > 0) done += count; }
    }
    private void inspectSelectedBff(Uri uri) {
        File cachedFile = null;
        try {
            cachedFile = resolveBffToCache(uri);
            String result;
            try (BffArchive archive = BffArchive.open(cachedFile)) {
                BffArchive.Entry selected = null;
                for (BffArchive.Entry entry : archive.getEntries()) {
                    if (entry.getCompressionType() == 2 && entry.getUncompressedSize() > 0
                            && (selected == null || entry.getUncompressedSize() < selected.getUncompressedSize())) {
                        selected = entry;
                    }
                }
                if (selected == null) {
                    throw new IOException("Archive contains no non-empty type-2 XMem entry.");
                }
                byte[] decoded = archive.readEntry(selected, MainActivity::decodeXMemEntry);
                CRC32 outputCrc = new CRC32();
                outputCrc.update(decoded);
                result = "BFF v3 metadata: PASS\n"
                        + "Entries: " + archive.getEntryCount() + "\n"
                        + "Compression counts: " + archive.getCompressionCounts() + "\n\n"
                        + "Smallest XMem entry: " + selected.getName() + "\n"
                        + "Stored bytes: " + selected.getCompressedSize() + "\n"
                        + "Decoded bytes: " + decoded.length + "\n"
                        + String.format(Locale.US, "Stored CRC32: %08x (verified)\n", selected.getStoredCrc32())
                        + String.format(Locale.US, "Decoded CRC32: %08x\n", outputCrc.getValue())
                        + "Go XMem C-shared decode: PASS";
            }
            final String report = result;
            runOnUiThread(() -> {
                if (!activityDestroyed) {
                    bffDetails.setText(report);
                    openBffButton.setEnabled(true);
                }
            });
        } catch (Exception error) {
            final String message = "BFF read/decode failed: " + error.getMessage();
            runOnUiThread(() -> {
                if (!activityDestroyed) {
                    bffDetails.setText(message);
                    openBffButton.setEnabled(true);
                }
            });
        } finally {
            if (cachedFile != null) {
                // The archive and its bounded decoded-entry cache are closed before this file is removed.
                //noinspection ResultOfMethodCallIgnored
                cachedFile.delete();
            }
        }
    }

    /** Accepts a standalone BFF or scans an ISO-9660 image and copies only its largest BFF. */
    private File resolveBffToCache(Uri uri) throws IOException {
        byte[] signature = new byte[4];
        try (InputStream input = getContentResolver().openInputStream(uri)) {
            if (input == null) throw new IOException("Unable to open the selected document.");
            int offset = 0;
            while (offset < signature.length) {
                int count = input.read(signature, offset, signature.length - offset);
                if (count < 0) break;
                if (count > 0) offset += count;
            }
            if (offset == 4 && signature[0] == 0x20 && signature[1] == 'K'
                    && signature[2] == 'A' && signature[3] == 'P') return copyBffToCache(uri);
        }
        ParcelFileDescriptor descriptor = getContentResolver().openFileDescriptor(uri, "r");
        if (descriptor == null) throw new IOException("Unable to open a seekable ISO document.");
        File cached = new File(getCacheDir(), "iso-bff-" + System.nanoTime() + ".bff");
        boolean copied = false;
        try (Iso9660Reader iso = new Iso9660Reader(descriptor)) {
            java.util.List<Iso9660Reader.BffFile> candidates = iso.findBffFiles();
            if (candidates.isEmpty()) throw new IOException("No .bff files found in this ISO-9660 image. UDF-only images are not supported yet.");
            Iso9660Reader.BffFile selected = candidates.get(0);
            if (selected.size > MAX_BFF_ARCHIVE_BYTES) throw new IOException("Largest BFF in ISO exceeds the 1 GiB safety limit: " + selected.path);
            iso.copyBff(selected, cached);
            copied = true;
            runOnUiThread(() -> {
                if (!activityDestroyed) bffDetails.setText("ISO-9660: found " + candidates.size() + " BFF file(s).\n"
                        + "Reading largest archive directly: " + selected.path + "\n"
                        + "Validating BFF v3 and decoding its smallest XMem entry...");
            });
        } catch (IOException | RuntimeException error) {
            if (copied) cached.delete();
            throw error;
        }
        return cached;
    }

    private File copyBffToCache(Uri uri) throws IOException {
        File target = new File(getCacheDir(), "selected-" + System.nanoTime() + ".bff");
        InputStream source = getContentResolver().openInputStream(uri);
        if (source == null) {
            throw new IOException("Unable to open the selected document.");
        }
        long total = 0;
        try (InputStream input = source; FileOutputStream output = new FileOutputStream(target)) {
            // Reject non-BFF containers before copying potentially multi-gigabyte ISO images.
            byte[] signature = new byte[4];
            int signatureBytes = 0;
            while (signatureBytes < signature.length) {
                int count = input.read(signature, signatureBytes, signature.length - signatureBytes);
                if (count < 0) {
                    throw new IOException("Selected file is too short to contain a BFF v3 header. Choose an extracted .bff archive, not the game ISO.");
                }
                if (count == 0) {
                    continue;
                }
                signatureBytes += count;
            }
            if (signature[0] != 0x20 || signature[1] != 'K'
                    || signature[2] != 'A' || signature[3] != 'P') {
                throw new IOException("This is not a BFF archive (missing the BFF signature). The game .iso cannot be imported directly; extract the .bff files from it first, then select one .bff file.");
            }
            output.write(signature);
            total = signature.length;

            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > MAX_BFF_ARCHIVE_BYTES) {
                    throw new IOException("BFF archive exceeds the 1 GiB import limit. Select a smaller extracted .bff archive.");
                }
                output.write(buffer, 0, count);
            }
        } catch (IOException error) {
            //noinspection ResultOfMethodCallIgnored
            target.delete();
            throw error;
        }
        return target;
    }

    private static byte[] decodeXMemEntry(byte[] input, long expectedSize, long expectedCrc32)
            throws IOException {
        return nativeDecodeXMem(input, expectedSize, expectedCrc32);
    }

    private void probeSurface(SurfaceHolder holder, int width, int height) {
        Surface surface = holder.getSurface();
        if (surface == null || !surface.isValid() || width <= 0 || height <= 0) {
            surfaceDetails.setText("Android surface: waiting for a valid non-zero size.");
            return;
        }
        surfaceDetails.setText(
                "Android surface: " + width + " x " + height +
                "\nRecreating Vulkan surface/swapchain and presenting a diagnostic frame...");
        surfaceDetails.setText(nativeSurfaceReport(surface));
    }

    @Override
    public void surfaceCreated(SurfaceHolder holder) {
        surfaceDetails.setText("Android surface: created; waiting for its initial size.");
    }

    @Override
    public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        probeSurface(holder, width, height);
    }

    @Override
    public void surfaceDestroyed(SurfaceHolder holder) {
        surfaceDetails.setText("Android surface: destroyed; no Vulkan objects are retained.");
    }

    @Override
    protected void onDestroy() {
        activityDestroyed = true;
        assetExecutor.shutdownNow();
        super.onDestroy();
    }

    @Override
    protected void onPause() {
        // The native probe is synchronous and releases every Vulkan object before returning.
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (surfaceView != null) {
            SurfaceHolder holder = surfaceView.getHolder();
            if (holder.getSurface() != null && holder.getSurface().isValid()) {
                probeSurface(holder, surfaceView.getWidth(), surfaceView.getHeight());
            }
        }
    }
}
