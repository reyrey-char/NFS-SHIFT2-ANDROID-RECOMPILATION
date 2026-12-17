package org.nfs2.probe;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity implements SurfaceHolder.Callback {
    static {
        System.loadLibrary("nfs2_android_probe");
    }

    private static native String nativeTarget();
    private static native String nativeVulkanReport();
    private static native String nativeSurfaceReport(Surface surface);

    private TextView surfaceDetails;
    private SurfaceView surfaceView;
    private int lastProbedWidth = -1;
    private int lastProbedHeight = -1;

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
                nativeVulkanReport() + "\n\n" +
                "Diagnostic only: Vulkan surface/swapchain probe; no game code, assets, or game renderer is included.");
        details.setTextSize(15);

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
        content.addView(surfaceDetails);
        content.addView(surfaceView, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, surfaceHeight));
        scroll.addView(content);
        layout.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
        setContentView(layout);
    }

    private void probeSurface(SurfaceHolder holder, int width, int height) {
        Surface surface = holder.getSurface();
        if (surface == null || !surface.isValid() || width <= 0 || height <= 0) {
            surfaceDetails.setText("Android surface: waiting for a valid non-zero size.");
            return;
        }
        if (width == lastProbedWidth && height == lastProbedHeight) {
            return;
        }

        lastProbedWidth = width;
        lastProbedHeight = height;
        surfaceDetails.setText(
                "Android surface: " + width + " x " + height +
                "\nRecreating Vulkan surface/swapchain and presenting a diagnostic frame...");
        surfaceDetails.setText(nativeSurfaceReport(surface));
    }

    @Override
    public void surfaceCreated(SurfaceHolder holder) {
        lastProbedWidth = -1;
        lastProbedHeight = -1;
        surfaceDetails.setText("Android surface: created; waiting for its initial size.");
    }

    @Override
    public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        probeSurface(holder, width, height);
    }

    @Override
    public void surfaceDestroyed(SurfaceHolder holder) {
        lastProbedWidth = -1;
        lastProbedHeight = -1;
        surfaceDetails.setText("Android surface: destroyed; no Vulkan objects are retained.");
    }

    @Override
    protected void onPause() {
        // The native probe is synchronous and releases its Vulkan objects before returning.
        // Force a fresh probe after resume even if Android keeps the Surface alive.
        lastProbedWidth = -1;
        lastProbedHeight = -1;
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
