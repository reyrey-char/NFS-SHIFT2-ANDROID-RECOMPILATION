package org.nfs2.probe;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Typeface;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity {
    static {
        System.loadLibrary("nfs2_android_probe");
    }

    private static native String nativeTarget();
    private static native String nativeVulkanReport();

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
                "Diagnostic only: no game code, Xbox 360 runtime, assets, " +
                "Android surface, swapchain, or renderer is included.");
        details.setTextSize(15);

        ScrollView scroll = new ScrollView(this);
        scroll.addView(details);
        layout.addView(title);
        layout.addView(scroll,
                new LinearLayout.LayoutParams(
                        LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));

        setContentView(layout);
    }
}
