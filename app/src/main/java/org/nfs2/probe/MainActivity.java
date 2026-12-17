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

        SurfaceView surfaceView = new SurfaceView(this);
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

    @Override
    public void surfaceCreated(SurfaceHolder holder) {
        surfaceDetails.setText(nativeSurfaceReport(holder.getSurface()));
    }

    @Override
    public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        // Surface capability probing does not retain swapchain state.
    }

    @Override
    public void surfaceDestroyed(SurfaceHolder holder) {
        surfaceDetails.setText("Android surface: destroyed.");
    }
}
