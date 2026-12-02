package research.zoetic.zoe;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/**
 * Clean ChatGPT / Gemini model-picker style sheet for switching between Zoe,
 * all 9 Canonical Zoe Sisters, and Clara, plus toggling Clara's epistemic check.
 */
final class ZoeSisterPickerSheet {

    interface Callbacks {
        void onSelectSister(String sisterKey);
        void onToggleClaraCheck();
    }

    private ZoeSisterPickerSheet() {}

    static void show(
            Context ctx,
            String activeSisterKey,
            boolean claraCheckEnabled,
            String connectionSummary,
            Callbacks callbacks) {
        boolean dark = Ui.isDark(ctx);
        int bgColor = dark ? Color.parseColor("#17151F") : Color.parseColor("#FBF9FD");
        int inkPrimary = dark ? Color.parseColor("#F6F4FA") : Color.parseColor("#181620");
        int inkMuted = dark ? Color.parseColor("#9F98AE") : Color.parseColor("#5E586B");

        LinearLayout root = new LinearLayout(ctx);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bgColor);
        root.setPadding(Ui.dp(ctx, 18), Ui.dp(ctx, 18), Ui.dp(ctx, 18), Ui.dp(ctx, 14));

        // Sheet header
        LinearLayout header = new LinearLayout(ctx);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(0, 0, 0, Ui.dp(ctx, 10));

        ZoeCrestView crest = new ZoeCrestView(ctx);
        header.addView(crest, new LinearLayout.LayoutParams(Ui.dp(ctx, 26), Ui.dp(ctx, 26)));

        LinearLayout hCol = new LinearLayout(ctx);
        hCol.setOrientation(LinearLayout.VERTICAL);
        hCol.setPadding(Ui.dp(ctx, 10), 0, 0, 0);
        TextView hTitle = Ui.text(ctx, "Zoe & The 9 Canonical Sisters", 16f, inkPrimary);
        hTitle.setTypeface(Ui.SANS_MEDIUM);
        hTitle.setPadding(0, 0, 0, 0);
        hCol.addView(hTitle);

        TextView hSub = Ui.text(ctx, connectionSummary == null ? "On-device & workstation ready" : connectionSummary, 11.5f, Color.parseColor("#18B8BF"));
        hSub.setPadding(0, 0, 0, 0);
        hCol.addView(hSub);
        header.addView(hCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        root.addView(header);

        ScrollView scroll = new ScrollView(ctx);
        LinearLayout list = new LinearLayout(ctx);
        list.setOrientation(LinearLayout.VERTICAL);

        AlertDialog dialog = new AlertDialog.Builder(ctx)
                .setView(root)
                .create();

        for (SisterRegistry.SisterSpec spec : SisterRegistry.allPersonas()) {
            boolean selected = spec.key.equalsIgnoreCase(activeSisterKey);
            int accent = SisterRegistry.parseHexColor(spec.accentHex);

            LinearLayout row = new LinearLayout(ctx);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(Ui.dp(ctx, 12), Ui.dp(ctx, 10), Ui.dp(ctx, 12), Ui.dp(ctx, 10));
            GradientDrawable rowBg = new GradientDrawable();
            rowBg.setColor(selected
                    ? Ui.withAlpha(accent, dark ? 44 : 26)
                    : (dark ? Color.parseColor("#1F1C2A") : Color.parseColor("#F1EFF6")));
            rowBg.setStroke(Ui.strokePx(ctx, selected ? 1.4f : 0.8f),
                    selected ? accent : (dark ? Color.parseColor("#2E2A3C") : Color.parseColor("#DFDCE8")));
            rowBg.setCornerRadius(Ui.dp(ctx, 14));
            row.setBackground(rowBg);

            View dot = new View(ctx);
            GradientDrawable dotBg = new GradientDrawable();
            dotBg.setShape(GradientDrawable.OVAL);
            dotBg.setColor(accent);
            dot.setBackground(dotBg);
            LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(Ui.dp(ctx, 11), Ui.dp(ctx, 11));
            dotLp.setMargins(0, 0, Ui.dp(ctx, 12), 0);
            row.addView(dot, dotLp);

            LinearLayout col = new LinearLayout(ctx);
            col.setOrientation(LinearLayout.VERTICAL);

            String titleLine = spec.name + "  ·  " + spec.signet + " " + spec.coord;
            TextView nameTv = Ui.text(ctx, titleLine, 14f, inkPrimary);
            nameTv.setTypeface(Ui.SANS_MEDIUM);
            nameTv.setPadding(0, 0, 0, 0);
            col.addView(nameTv);

            TextView roleTv = Ui.text(ctx, spec.role, 11.5f, inkMuted);
            roleTv.setPadding(0, Ui.dp(ctx, 1), 0, 0);
            col.addView(roleTv);

            row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

            if (selected) {
                TextView check = Ui.text(ctx, "✓", 15f, accent);
                check.setTypeface(Ui.SANS_MEDIUM);
                check.setPadding(Ui.dp(ctx, 8), 0, 0, 0);
                row.addView(check);
            }

            row.setOnClickListener(v -> {
                callbacks.onSelectSister(spec.key);
                dialog.dismiss();
            });
            LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            rowLp.setMargins(0, Ui.dp(ctx, 3), 0, Ui.dp(ctx, 3));
            list.addView(row, rowLp);
        }

        // Clara epistemic check toggle row
        LinearLayout claraRow = new LinearLayout(ctx);
        claraRow.setOrientation(LinearLayout.HORIZONTAL);
        claraRow.setGravity(Gravity.CENTER_VERTICAL);
        claraRow.setPadding(Ui.dp(ctx, 12), Ui.dp(ctx, 11), Ui.dp(ctx, 12), Ui.dp(ctx, 11));
        GradientDrawable claraBg = new GradientDrawable();
        claraBg.setColor(claraCheckEnabled
                ? Ui.withAlpha(Color.parseColor("#18B8BF"), 38)
                : (dark ? Color.parseColor("#1B1924") : Color.parseColor("#EFEDF5")));
        claraBg.setStroke(Ui.strokePx(ctx, 1f),
                claraCheckEnabled ? Color.parseColor("#18B8BF") : (dark ? Color.parseColor("#2E2A3C") : Color.parseColor("#D8D4E4")));
        claraBg.setCornerRadius(Ui.dp(ctx, 14));
        claraRow.setBackground(claraBg);

        LinearLayout claraCol = new LinearLayout(ctx);
        claraCol.setOrientation(LinearLayout.VERTICAL);
        TextView cTitle = Ui.text(ctx, "Clara Epistemic Double-Check", 13.5f, inkPrimary);
        cTitle.setTypeface(Ui.SANS_MEDIUM);
        cTitle.setPadding(0, 0, 0, 0);
        claraCol.addView(cTitle);
        TextView cSub = Ui.text(ctx, "Attach Kloster A_tau(p) calibration note to replies", 11f, inkMuted);
        cSub.setPadding(0, 0, 0, 0);
        claraCol.addView(cSub);
        claraRow.addView(claraCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView claraPill = Ui.text(ctx, claraCheckEnabled ? "ON" : "OFF", 11.5f,
                claraCheckEnabled ? Color.parseColor("#18B8BF") : inkMuted);
        claraPill.setTypeface(Ui.SANS_MEDIUM);
        claraPill.setPadding(Ui.dp(ctx, 8), 0, 0, 0);
        claraRow.addView(claraPill);
        claraRow.setOnClickListener(v -> {
            callbacks.onToggleClaraCheck();
            dialog.dismiss();
        });
        LinearLayout.LayoutParams claraLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        claraLp.setMargins(0, Ui.dp(ctx, 8), 0, Ui.dp(ctx, 4));
        list.addView(claraRow, claraLp);

        scroll.addView(list);
        LinearLayout.LayoutParams scrollLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(ctx, 430));
        root.addView(scroll, scrollLp);

        if (dialog.getWindow() != null) {
            GradientDrawable winBg = new GradientDrawable();
            winBg.setColor(bgColor);
            winBg.setCornerRadius(Ui.dp(ctx, 22));
            dialog.getWindow().setBackgroundDrawable(winBg);
        }
        dialog.show();
    }
}
