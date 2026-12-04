package org.ggbond.bagchecklist;

import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.List;

/** Team-owned offline checklist. Packed flags are intentionally memory-only. */
public final class BagActivity extends Activity {
    private String[] names;
    private boolean[] packed;
    private TextView[] statusViews;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        names = readItems();
        packed = new boolean[names.length];
        statusViews = new TextView[names.length];

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(24, 24, 24, 24);

        TextView heading = new TextView(this);
        heading.setText("Offline packing list");
        heading.setTextSize(22);
        page.addView(heading);

        for (int index = 0; index < names.length; index++) {
            final int item = index;
            TextView status = new TextView(this);
            status.setTextSize(18);
            statusViews[index] = status;
            page.addView(status);

            Button pack = new Button(this);
            pack.setAllCaps(false);
            pack.setText("Pack " + names[index]);
            pack.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View view) {
                    markPacked(item);
                }
            });
            page.addView(pack);
        }

        Button reset = new Button(this);
        reset.setAllCaps(false);
        reset.setText("Reset all");
        reset.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                resetAll();
            }
        });
        page.addView(reset);
        renderAll();
        setContentView(page);
    }

    private String[] readItems() {
        List<String> items = new ArrayList<String>();
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(getAssets().open("items.txt"), "UTF-8"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (!line.trim().isEmpty()) {
                    items.add(line.trim());
                }
            }
        } catch (IOException error) {
            items.clear();
        }
        return items.toArray(new String[items.size()]);
    }

    private void markPacked(int index) {
        packed[index] = true;
        render(index);
    }

    private void resetAll() {
        for (int index = 0; index < packed.length; index++) {
            packed[index] = false;
        }
        renderAll();
    }

    private void renderAll() {
        for (int index = 0; index < names.length; index++) {
            render(index);
        }
    }

    private void render(int index) {
        statusViews[index].setText(names[index] + ": " + (packed[index] ? "packed" : "unpacked"));
    }
}
