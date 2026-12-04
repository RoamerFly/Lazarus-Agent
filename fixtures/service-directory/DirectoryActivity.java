package org.ggbond.servicedirectory;

import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.List;

/** A team-owned, fully offline directory with deliberately limited exact lookup. */
public final class DirectoryActivity extends Activity {
    private final List<Service> catalog = new ArrayList<Service>();
    private EditText query;
    private TextView result;

    private static final class Service {
        final String name;
        final String location;

        Service(String name, String location) {
            this.name = name;
            this.location = location;
        }
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        readCatalog();

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(24, 24, 24, 24);

        TextView heading = new TextView(this);
        heading.setText("Offline service directory");
        heading.setTextSize(22);
        page.addView(heading);

        query = new EditText(this);
        query.setSingleLine(true);
        query.setHint("Service name");
        page.addView(query);

        Button find = new Button(this);
        find.setAllCaps(false);
        find.setText("Find service");
        find.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                findExact(query.getText().toString());
            }
        });
        page.addView(find);

        Button clear = new Button(this);
        clear.setAllCaps(false);
        clear.setText("New query");
        clear.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                query.setText("");
                query.requestFocus();
                result.setText("Ready to search");
            }
        });
        page.addView(clear);

        result = new TextView(this);
        result.setTextSize(18);
        result.setText("Ready to search");
        page.addView(result);
        setContentView(page);
        query.requestFocus();
    }

    private void readCatalog() {
        catalog.clear();
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(getAssets().open("services.txt"), "UTF-8"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                int divider = line.indexOf('|');
                if (divider > 0 && divider < line.length() - 1) {
                    catalog.add(new Service(line.substring(0, divider), line.substring(divider + 1)));
                }
            }
        } catch (IOException error) {
            catalog.clear();
        }
    }

    private void findExact(String term) {
        if (catalog.isEmpty()) {
            result.setText("Offline catalog unavailable");
            return;
        }
        for (Service service : catalog) {
            if (service.name.equals(term)) {
                result.setText(service.name + ": " + service.location);
                return;
            }
        }
        result.setText("No exact match");
    }
}
