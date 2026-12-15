package org.nfs2.probe;

import android.app.Activity;
import android.os.Bundle;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class MainActivity extends Activity {
    static {
        System.loadLibrary("nfs2_android_probe");
    }

    private static native String nativeTarget();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        boolean vulkanFeature =
                getPackageManager().hasSystemFeature(
                        PackageManager.FEATURE_VULKAN_HARDWARE_LEVEL);

        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER_VERTICAL);
        int pad = (int) (24 * getResources().getDisplayMetrics().density);
        layout.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText("NFS SHIFT 2 — Android ARM64");
        title.setTextSize(22);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);

        TextView details = new TextView(this);
        details.setText(
                "Native library: loaded\n" +
                "Target: " + nativeTarget() + "\n" +
                "Vulkan hardware feature: " + (vulkanFeature ? "reported" : "not reported") + "\n\n" +
                "This is a platform probe only. It does not contain game code, " +
                "game assets, an Xbox 360 runtime, or a renderer.");
        details.setTextSize(16);

        layout.addView(title);
        layout.addView(details);
        setContentView(layout);
    }
}
