package research.zoetic.zoe;

import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.activity.ComponentActivity;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.content.FileProvider;
import androidx.core.view.ViewCompat;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Ablation Reverse Engineering & Security Audit Workbench for Google Pixel / Android.
 *
 * Unites:
 *   - 100% offline on-device AblationMobileEngine (ELF, APK, DEX, PE, Mach-O, entropy,
 *     CellGemma Stage-0 residuals, Kloster A_tau(p) & Phi_4, CNSA 2.0 SHA-384 Merkle receipts)
 *   - Sanctioned USB loopback workstation bridge (`127.0.0.1:8778`) to full 343-analyzer
 *     Ablation HeadlessEngine when connected via `adb reverse tcp:8778 tcp:8778`
 *   - Always-visible Zoe Constitutional Safety Net & SARIF 2.1.0 / JSON export
 */
public final class AblationActivity extends ComponentActivity {
    static final String EXTRA_AUTO_SELF_AUDIT = "ablation_auto_self_audit";

    private static final class InstalledAppItem {
        final String label;
        final String packageName;
        final String apkPath;

        InstalledAppItem(String label, String packageName, String apkPath) {
            this.label = label;
            this.packageName = packageName;
            this.apkPath = apkPath;
        }
    }

    private final ExecutorService executor = Executors.newFixedThreadPool(2, r -> {
        Thread t = new Thread(r, "ablation-pixel-worker");
        t.setDaemon(true);
        return t;
    });
    private final AblationMobileEngine engine = new AblationMobileEngine();
    private final AblationBridgeClient bridge = new AblationBridgeClient();

    private TextView bridgeBadge;
    private View bridgeDot;
    private TextView merkleHeadView;
    private TextView kpiFormatView;
    private TextView kpiEntropyView;
    private TextView kpiRiskView;
    private TextView kpiKlosterView;
    private TextView reportTextView;
    private EditText sampleInput;
    private Button workstationScanBtn;
    private Button shareSarifBtn;
    private Button shareJsonBtn;
    private Button copyReportBtn;

    private volatile boolean bridgeReachable;
    private volatile AblationMobileEngine.AnalysisReport lastReport;
    private volatile byte[] lastSmallSampleBytes;
    private volatile String lastSampleName = "sample.bin";

    private final ActivityResultLauncher<String[]> pickFileLauncher = registerForActivityResult(
            new ActivityResultContracts.OpenDocument(), uri -> {
                if (uri != null) {
                    inspectPickedDocument(uri);
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        boolean dark = Ui.isDark(this);
        int bgColor = Ui.bgColor(this);
        int cardBg = Ui.panelColor(this);
        int tonalWell = Ui.tonalWellColor(this);
        int inkPrimary = Ui.textColor(this);
        int inkMuted = Ui.mutedColor(this);
        int ruby = Ui.resolveColor(this, Ui.RUBY);
        int teal = Ui.resolveColor(this, Ui.CYAN);
        int gold = Ui.resolveColor(this, Ui.GOLD);
        int emerald = Ui.resolveColor(this, Ui.GREEN);
        int borderCol = Ui.withAlpha(gold, dark ? 86 : 112);

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bgColor);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), Ui.dp(this, 28));
        scroll.addView(root, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 1. Top Header Bar: Back | Ruby-Sprout Emblem + Ablation Title | Theme Toggle
        LinearLayout topBar = new LinearLayout(this);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setPadding(0, Ui.dp(this, 4), 0, Ui.dp(this, 12));

        Button backBtn = buildSquareIconBtn("←", "Back to Zoe", tonalWell, inkPrimary, v -> finish());
        topBar.addView(backBtn, new LinearLayout.LayoutParams(Ui.dp(this, 48), Ui.dp(this, 48)));

        ImageView emblem = new ImageView(this);
        emblem.setImageResource(R.drawable.ic_ablation_emblem);
        emblem.setContentDescription("Ablation ruby-sprout emblem");
        LinearLayout.LayoutParams emLp = new LinearLayout.LayoutParams(Ui.dp(this, 42), Ui.dp(this, 42));
        emLp.setMargins(Ui.dp(this, 10), 0, Ui.dp(this, 10), 0);
        topBar.addView(emblem, emLp);

        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        TextView title = Ui.text(this, "Ablation", 23f, inkPrimary);
        title.setTypeface(Ui.SERIF_DISPLAY);
        title.setPadding(0, 0, 0, 0);
        ViewCompat.setAccessibilityHeading(title, true);
        titleCol.addView(title);

        TextView subtitle = Ui.text(this, "Pixel Binary & APK Lab · Zoe Safety Net", 12f, inkMuted);
        subtitle.setPadding(0, Ui.dp(this, 1), 0, 0);
        titleCol.addView(subtitle);
        topBar.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        Button themeBtn = buildSquareIconBtn(dark ? "☼" : "◐",
                dark ? "Switch to Archival Vellum Light" : "Switch to Nocturnal Velvet Dark",
                tonalWell, inkPrimary, v -> {
                    Ui.toggleDark(this);
                    recreate();
                });
        topBar.addView(themeBtn, new LinearLayout.LayoutParams(Ui.dp(this, 48), Ui.dp(this, 48)));
        root.addView(topBar);

        // 2. Engine Status & USB Workstation Bridge Card
        LinearLayout statusCard = buildCard(cardBg, borderCol);
        LinearLayout statusRow = new LinearLayout(this);
        statusRow.setOrientation(LinearLayout.HORIZONTAL);
        statusRow.setGravity(Gravity.CENTER_VERTICAL);

        bridgeDot = new View(this);
        setDotColor(bridgeDot, teal);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(Ui.dp(this, 10), Ui.dp(this, 10));
        dotLp.setMargins(0, 0, Ui.dp(this, 8), 0);
        statusRow.addView(bridgeDot, dotLp);

        bridgeBadge = Ui.text(this, "Standalone Pixel Engine · Probing USB bridge :8778...", 12.5f, inkPrimary);
        bridgeBadge.setId(R.id.ablation_status_badge);
        bridgeBadge.setTypeface(Ui.SANS_MEDIUM);
        bridgeBadge.setPadding(0, 0, Ui.dp(this, 8), 0);
        statusRow.addView(bridgeBadge, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        Button refreshBridgeBtn = buildPill("Refresh", tonalWell, inkPrimary, v -> probeBridgeAsync());
        refreshBridgeBtn.setMinimumHeight(Ui.dp(this, 44));
        statusRow.addView(refreshBridgeBtn);
        statusCard.addView(statusRow);

        merkleHeadView = Ui.text(this, "SHA-384 Merkle Head: " + engine.getMerkleHeadSha384().substring(0, 24) + "...", 11f, inkMuted);
        merkleHeadView.setTypeface(Typeface.MONOSPACE);
        merkleHeadView.setPadding(0, Ui.dp(this, 6), 0, 0);
        statusCard.addView(merkleHeadView);
        addCardWithMargin(root, statusCard, 12);

        // 3. Primary Inspection Actions Card (File Picker, Installed Pixel Apps, Self-Audit Zoe APK)
        LinearLayout actionsCard = buildCard(cardBg, borderCol);
        TextView actionsLbl = sectionLabel("STATIC INSPECTION TARGETS (FREE · OFFLINE)", gold);
        actionsCard.addView(actionsLbl);

        LinearLayout btnRow1 = new LinearLayout(this);
        btnRow1.setOrientation(LinearLayout.HORIZONTAL);

        Button pickFileBtn = buildPill("Pick Binary / APK", ruby, Color.WHITE,
                v -> pickFileLauncher.launch(new String[]{"*/*"}));
        pickFileBtn.setId(R.id.ablation_pick_file_btn);

        Button inspectAppBtn = buildPill("Inspect Pixel App", teal, Color.WHITE,
                v -> showInstalledAppsPicker());
        inspectAppBtn.setId(R.id.ablation_inspect_app_btn);

        addWeighted(btnRow1, pickFileBtn, 6);
        addWeighted(btnRow1, inspectAppBtn, 0);
        actionsCard.addView(btnRow1);

        LinearLayout btnRow2 = new LinearLayout(this);
        btnRow2.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams r2Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        r2Lp.setMargins(0, Ui.dp(this, 8), 0, 0);

        Button selfAuditBtn = buildPill("Audit Zoe APK", emerald, dark ? Color.parseColor("#0B1014") : Color.WHITE,
                v -> inspectInstalledPackage(getPackageName(), "Zoe (" + getPackageName() + ")"));
        selfAuditBtn.setId(R.id.ablation_self_audit_btn);

        workstationScanBtn = buildPill("Full Engine (:8778)", tonalWell, inkPrimary, v -> runWorkstationBridgeScan());
        workstationScanBtn.setId(R.id.ablation_workstation_btn);

        addWeighted(btnRow2, selfAuditBtn, 6);
        addWeighted(btnRow2, workstationScanBtn, 0);
        actionsCard.addView(btnRow2, r2Lp);
        addCardWithMargin(root, actionsCard, 12);

        // 4. Live Hex / Strings / URL / Shield Input Card
        LinearLayout inputCard = buildCard(cardBg, borderCol);
        inputCard.addView(sectionLabel("QUICK HEX, CODE OR SHIELD AUDIT", gold));

        sampleInput = new EditText(this);
        sampleInput.setId(R.id.ablation_input_box);
        sampleInput.setHint("Paste ELF/PE hex bytes, symbols (strcpy, system, ioctl), URLs, or text...");
        sampleInput.setTextColor(inkPrimary);
        sampleInput.setHintTextColor(inkMuted);
        sampleInput.setTextSize(13.5f);
        sampleInput.setMinLines(2);
        sampleInput.setMaxLines(5);
        sampleInput.setGravity(Gravity.TOP | Gravity.START);
        sampleInput.setPadding(Ui.dp(this, 12), Ui.dp(this, 10), Ui.dp(this, 12), Ui.dp(this, 10));
        GradientDrawable inBg = new GradientDrawable();
        inBg.setColor(tonalWell);
        inBg.setStroke(Ui.strokePx(this, 1f), borderCol);
        inBg.setCornerRadius(Ui.dp(this, 12));
        sampleInput.setBackground(inBg);
        inputCard.addView(sampleInput, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout inputBtnRow = new LinearLayout(this);
        inputBtnRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams irLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        irLp.setMargins(0, Ui.dp(this, 8), 0, 0);

        Button auditTextBtn = buildPill("Run Ablation Audit", ruby, Color.WHITE, v -> {
            String raw = sampleInput.getText() == null ? "" : sampleInput.getText().toString();
            if (raw.trim().isEmpty()) {
                raw = "7f454c460201010000000000000000000300b70001000000";
                sampleInput.setText(raw);
            }
            auditPastedSample(raw);
        });
        auditTextBtn.setId(R.id.ablation_audit_text_btn);

        Button demoElfBtn = buildPill("Load ELF64 Sample", tonalWell, inkPrimary, v -> {
            String sample = "ELF64 ARM64 static test: strcpy(buf, src); ioctl(fd, cmd); __stack_chk_fail; HMAC_Verify; https://nuclide-research.com/";
            sampleInput.setText(sample);
            auditPastedSample(sample);
        });

        addWeighted(inputBtnRow, auditTextBtn, 6);
        addWeighted(inputBtnRow, demoElfBtn, 0);
        inputCard.addView(inputBtnRow, irLp);
        addCardWithMargin(root, inputCard, 12);

        // 5. Telemetry KPI Strip + Detailed Audit Report Card
        LinearLayout reportCard = buildCard(cardBg, borderCol);
        reportCard.addView(sectionLabel("AUDIT TELEMETRY & CELLGEMMA RESIDUALS", gold));

        LinearLayout kpiRow1 = new LinearLayout(this);
        kpiRow1.setOrientation(LinearLayout.HORIZONTAL);
        kpiFormatView = buildKpiBox("FORMAT / ARCH", "Ready", tonalWell, inkMuted, inkPrimary);
        kpiEntropyView = buildKpiBox("SHANNON ENTROPY", "0.00 b/B", tonalWell, inkMuted, teal);
        addWeighted(kpiRow1, kpiFormatView, 6);
        addWeighted(kpiRow1, kpiEntropyView, 0);
        reportCard.addView(kpiRow1);

        LinearLayout kpiRow2 = new LinearLayout(this);
        kpiRow2.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams k2Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        k2Lp.setMargins(0, Ui.dp(this, 6), 0, Ui.dp(this, 10));
        kpiRiskView = buildKpiBox("RISK SCORE", "0 / 100", tonalWell, inkMuted, ruby);
        kpiKlosterView = buildKpiBox("KLOSTER A_tau / Phi_4", "0 | 0.000", tonalWell, inkMuted, emerald);
        addWeighted(kpiRow2, kpiRiskView, 6);
        addWeighted(kpiRow2, kpiKlosterView, 0);
        reportCard.addView(kpiRow2, k2Lp);

        reportTextView = Ui.text(this,
                "Pick any binary/APK, tap Inspect Pixel App, or tap Audit Zoe APK to run deterministic static analysis directly on your Google Pixel.\n\n"
                        + "Zero cloud tokens required. Target bytes are inspected read-only and never executed.",
                12.5f, inkPrimary);
        reportTextView.setId(R.id.ablation_report_text);
        reportTextView.setTypeface(Typeface.MONOSPACE);
        reportTextView.setTextIsSelectable(true);
        reportTextView.setPadding(Ui.dp(this, 10), Ui.dp(this, 10), Ui.dp(this, 10), Ui.dp(this, 10));
        GradientDrawable repBg = new GradientDrawable();
        repBg.setColor(tonalWell);
        repBg.setCornerRadius(Ui.dp(this, 12));
        reportTextView.setBackground(repBg);
        reportCard.addView(reportTextView, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout exportRow = new LinearLayout(this);
        exportRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams exLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        exLp.setMargins(0, Ui.dp(this, 10), 0, 0);

        copyReportBtn = buildPill("Copy", tonalWell, inkPrimary, v -> copyCurrentReport());
        shareSarifBtn = buildPill("Share SARIF", teal, Color.WHITE, v -> shareExport(true));
        shareSarifBtn.setId(R.id.ablation_share_sarif_btn);
        shareJsonBtn = buildPill("Share JSON", tonalWell, inkPrimary, v -> shareExport(false));

        addWeighted(exportRow, copyReportBtn, 5);
        addWeighted(exportRow, shareSarifBtn, 5);
        addWeighted(exportRow, shareJsonBtn, 0);
        reportCard.addView(exportRow, exLp);
        addCardWithMargin(root, reportCard, 12);

        // 6. Zoe Constitution & Safety Net Footer Card
        LinearLayout constCard = buildCard(cardBg, borderCol);
        constCard.addView(sectionLabel("ZOE CONSTITUTION & SAFETY NET", ruby));
        TextView constBody = Ui.text(this,
                "Defensive static inspection only. No target binary is executed.\n"
                        + "Invariants: advisory_only=true · clinical_action_authorized=false · cure_claim=false · wet_lab_validation_required=true · sentience_claimed=false · zoe_clone_claimed=false · l5_agi_qualified=false.\n"
                        + "DLP redaction scrubs credentials before sharing or bridge transit.",
                11.8f, inkMuted);
        constBody.setPadding(0, 0, 0, 0);
        constCard.addView(constBody);
        root.addView(constCard);

        setContentView(scroll);
        Ui.configureEdgeToEdge(this, root);
        probeBridgeAsync();

        // Automatically run a fast read-only self-audit of Zoe's own APK on open so Pixel shows live data right away
        boolean autoAudit = getIntent() == null || getIntent().getBooleanExtra(EXTRA_AUTO_SELF_AUDIT, true);
        if (autoAudit) {
            inspectInstalledPackage(getPackageName(), "Zoe (" + getPackageName() + ")");
        }
    }

    @Override
    protected void onDestroy() {
        executor.shutdownNow();
        super.onDestroy();
    }

    private void probeBridgeAsync() {
        executor.execute(() -> {
            AblationBridgeClient.BridgeStatus st = bridge.probeHealth(AblationBridgeClient.DEFAULT_BRIDGE_ENDPOINT);
            bridgeReachable = st.reachable;
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                if (st.reachable) {
                    setDotColor(bridgeDot, Ui.resolveColor(this, Ui.GREEN));
                    bridgeBadge.setText("USB Bridge Linked · " + st.analyzersCount + " Analyzers · "
                            + st.modulesCount + " Modules · " + st.sweepsCount + " Sweeps");
                    workstationScanBtn.setAlpha(1.0f);
                } else {
                    setDotColor(bridgeDot, Ui.resolveColor(this, Ui.CYAN));
                    bridgeBadge.setText("Standalone Pixel Engine · 100% Offline");
                    workstationScanBtn.setAlpha(0.72f);
                }
            });
        });
    }

    private void inspectPickedDocument(Uri uri) {
        String name = resolveDisplayName(uri);
        reportTextView.setText("Inspecting " + name + " on Pixel CPU...");
        executor.execute(() -> {
            try (InputStream in = getContentResolver().openInputStream(uri)) {
                ByteArrayOutputStream buf = new ByteArrayOutputStream();
                byte[] chunk = new byte[32768];
                int total = 0;
                int n;
                while (in != null && (n = in.read(chunk)) > 0) {
                    if (total < 16 * 1024 * 1024) {
                        buf.write(chunk, 0, n);
                        total += n;
                    } else {
                        break;
                    }
                }
                byte[] bytes = buf.toByteArray();
                lastSampleName = name;
                lastSmallSampleBytes = bytes.length <= 4 * 1024 * 1024 ? bytes : null;
                AblationMobileEngine.AnalysisReport rep = engine.analyzeBytes(name, bytes, "picked_document");
                runOnUiThread(() -> renderReport(rep));
            } catch (Exception err) {
                runOnUiThread(() -> reportTextView.setText("Could not inspect file: " + err.getMessage()));
            }
        });
    }

    private void inspectInstalledPackage(String pkgName, String label) {
        reportTextView.setText("Auditing APK for " + label + " (read-only static scan)...");
        executor.execute(() -> {
            try {
                ApplicationInfo info = getPackageManager().getApplicationInfo(pkgName, 0);
                if (info == null || info.sourceDir == null) {
                    runOnUiThread(() -> reportTextView.setText("No readable APK path reported for " + pkgName));
                    return;
                }
                File apk = new File(info.sourceDir);
                lastSampleName = pkgName + ".apk";
                lastSmallSampleBytes = null;
                AblationMobileEngine.AnalysisReport rep = engine.analyzeFile(apk, label);
                runOnUiThread(() -> renderReport(rep));
            } catch (Exception err) {
                runOnUiThread(() -> reportTextView.setText("APK inspection error: " + err.getMessage()));
            }
        });
    }

    private void auditPastedSample(String raw) {
        reportTextView.setText("Running Ablation static + Zoe Safety Net audit...");
        executor.execute(() -> {
            byte[] utf8 = raw.getBytes(StandardCharsets.UTF_8);
            lastSampleName = "pixel_sample.txt";
            lastSmallSampleBytes = utf8;
            AblationMobileEngine.AnalysisReport rep = engine.analyzeTextOrHex("pixel_sample", raw);
            runOnUiThread(() -> renderReport(rep));
        });
    }

    private void runWorkstationBridgeScan() {
        byte[] sample = lastSmallSampleBytes;
        String rawText = sampleInput.getText() == null ? "" : sampleInput.getText().toString().trim();
        if (sample == null && !rawText.isEmpty()) {
            sample = rawText.getBytes(StandardCharsets.UTF_8);
            lastSampleName = "pixel_input.txt";
        }
        if (sample == null) {
            sample = "ELF64 Pixel bridge verification probe: strcpy, HMAC_Verify, non-clinical defensive triage."
                    .getBytes(StandardCharsets.UTF_8);
            lastSampleName = "pixel_bridge_probe.bin";
        }
        final byte[] payload = sample;
        final String name = lastSampleName;
        reportTextView.setText("Sending " + name + " over USB loopback (127.0.0.1:8778) to Workstation Ablation HeadlessEngine...");
        executor.execute(() -> {
            AblationBridgeClient.WorkstationResult res = bridge.analyzeSample(
                    AblationBridgeClient.DEFAULT_BRIDGE_ENDPOINT,
                    name,
                    payload,
                    "Defensive static reverse-engineering triage from Google Pixel");
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                if (res.ok) {
                    setDotColor(bridgeDot, Ui.resolveColor(this, Ui.GREEN));
                    bridgeBadge.setText("USB Bridge Verified · Workstation HeadlessEngine Active");
                    StringBuilder sb = new StringBuilder();
                    sb.append("WORKSTATION ABLATION HEADLESS ENGINE (:8778)\n");
                    sb.append("Target: ").append(res.filename).append("\n");
                    sb.append("Format: ").append(res.format).append(" | Arch: ").append(res.arch).append("\n");
                    sb.append("SHA-256: ").append(res.sha256).append("\n");
                    sb.append("Workstation Receipt: ").append(res.merkleReceipt.length() > 32
                            ? res.merkleReceipt.substring(0, 32) + "..." : res.merkleReceipt).append("\n\n");
                    sb.append("ZOE FRONTIER TRIAGE\n");
                    sb.append(res.zoeSummary.isEmpty() ? "(Structured JSON received)" : res.zoeSummary).append("\n");
                    reportTextView.setText(sb.toString());
                } else {
                    reportTextView.setText("Workstation bridge unavailable: " + res.error
                            + "\n\nTip: Plug your Pixel 7 into USB and run `~/zoe-ablation-pixel` on your workstation. "
                            + "On-device AblationMobileEngine remains 100% available offline.");
                }
            });
        });
    }

    private void showInstalledAppsPicker() {
        executor.execute(() -> {
            PackageManager pm = getPackageManager();
            List<ApplicationInfo> apps = pm.getInstalledApplications(0);
            List<InstalledAppItem> items = new ArrayList<>();
            for (ApplicationInfo ai : apps) {
                if (ai.sourceDir == null) continue;
                CharSequence lbl = pm.getApplicationLabel(ai);
                String name = lbl == null ? ai.packageName : lbl.toString();
                items.add(new InstalledAppItem(name, ai.packageName, ai.sourceDir));
            }
            Collections.sort(items, Comparator.comparing(a -> a.label.toLowerCase(Locale.US)));
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                openAppPickerDialog(items);
            });
        });
    }

    private void openAppPickerDialog(List<InstalledAppItem> allApps) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), Ui.dp(this, 10));

        EditText filter = new EditText(this);
        filter.setHint("Filter " + allApps.size() + " installed Pixel apps...");
        filter.setSingleLine(true);
        box.addView(filter);

        ScrollView listScroll = new ScrollView(this);
        LinearLayout listCol = new LinearLayout(this);
        listCol.setOrientation(LinearLayout.VERTICAL);
        listScroll.addView(listCol);
        LinearLayout.LayoutParams scLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(this, 360));
        scLp.setMargins(0, Ui.dp(this, 8), 0, 0);
        box.addView(listScroll, scLp);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Inspect Installed Pixel App (Read-Only)")
                .setView(box)
                .setNegativeButton("Close", null)
                .create();

        Runnable render = () -> {
            String q = filter.getText() == null ? "" : filter.getText().toString().trim().toLowerCase(Locale.US);
            listCol.removeAllViews();
            int shown = 0;
            for (InstalledAppItem item : allApps) {
                if (!q.isEmpty()
                        && !item.label.toLowerCase(Locale.US).contains(q)
                        && !item.packageName.toLowerCase(Locale.US).contains(q)) {
                    continue;
                }
                TextView row = Ui.text(this, item.label + "\n" + item.packageName, 13f, Ui.textColor(this));
                row.setPadding(Ui.dp(this, 8), Ui.dp(this, 10), Ui.dp(this, 8), Ui.dp(this, 10));
                row.setMinHeight(Ui.dp(this, 48));
                row.setOnClickListener(v -> {
                    dialog.dismiss();
                    inspectInstalledPackage(item.packageName, item.label);
                });
                listCol.addView(row);
                shown++;
                if (shown >= 60) break;
            }
        };

        filter.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) { render.run(); }
            @Override public void afterTextChanged(Editable s) {}
        });
        render.run();
        dialog.show();
    }

    private void renderReport(AblationMobileEngine.AnalysisReport rep) {
        if (isFinishing() || isDestroyed() || rep == null) return;
        lastReport = rep;
        kpiFormatView.setText("FORMAT / ARCH\n" + rep.format + " · " + rep.arch);
        kpiEntropyView.setText(String.format(Locale.US, "SHANNON ENTROPY\n%.2f b/B (pk %.2f)",
                rep.shannonEntropy, rep.peakWindowEntropy));
        kpiRiskView.setText("RISK SCORE\n" + rep.riskScore + " / 100 (" + rep.findings.size() + " flags)");
        kpiKlosterView.setText(String.format(Locale.US, "KLOSTER A_tau / Phi_4\n%d | %.3f",
                rep.autonomyVolumeATau, rep.phi4Concentration));
        String head = engine.getMerkleHeadSha384();
        merkleHeadView.setText("SHA-384 Merkle Head: " + (head.length() > 28 ? head.substring(0, 28) + "..." : head));
        reportTextView.setText(rep.toReadableSummary());
    }

    private void copyCurrentReport() {
        CharSequence txt = reportTextView.getText();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null && txt != null) {
            String safe = AblationDefensiveShield.redactSecretsForEgress(txt.toString()).redactedText;
            cm.setPrimaryClip(ClipData.newPlainText("Ablation Pixel Audit", safe));
            bridgeBadge.setText("DLP-scrubbed audit copied to clipboard");
        }
    }

    private void shareExport(boolean sarif) {
        AblationMobileEngine.AnalysisReport rep = lastReport;
        if (rep == null) {
            bridgeBadge.setText("Run an audit first before exporting");
            return;
        }
        executor.execute(() -> {
            try {
                File dir = new File(getCacheDir(), "zoe_learn");
                if (!dir.exists()) {
                    dir.mkdirs();
                }
                String fileName = sarif ? "ablation-pixel-report.sarif.json" : "ablation-pixel-receipt.json";
                File outFile = new File(dir, fileName);
                String payload = sarif ? rep.toSarifJson() : rep.toAuditJson();
                String scrubbed = AblationDefensiveShield.redactSecretsForEgress(payload).redactedText;
                try (FileOutputStream fos = new FileOutputStream(outFile)) {
                    fos.write(scrubbed.getBytes(StandardCharsets.UTF_8));
                }
                Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", outFile);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    Intent share = new Intent(Intent.ACTION_SEND)
                            .setType("application/json")
                            .putExtra(Intent.EXTRA_STREAM, uri)
                            .putExtra(Intent.EXTRA_SUBJECT, sarif ? "Ablation SARIF 2.1.0 Report" : "Ablation SHA-384 Audit Receipt")
                            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    startActivity(Intent.createChooser(share, sarif ? "Share SARIF Report" : "Share Audit Receipt"));
                });
            } catch (Exception err) {
                runOnUiThread(() -> bridgeBadge.setText("Export failed: " + err.getMessage()));
            }
        });
    }

    private String resolveDisplayName(Uri uri) {
        try (Cursor c = getContentResolver().query(uri, null, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (idx >= 0) {
                    String n = c.getString(idx);
                    if (n != null && !n.trim().isEmpty()) {
                        return n.trim();
                    }
                }
            }
        } catch (Exception ignored) {
        }
        String last = uri.getLastPathSegment();
        return (last == null || last.trim().isEmpty()) ? "picked_binary.bin" : last.trim();
    }

    private TextView sectionLabel(String text, int color) {
        TextView tv = Ui.text(this, text, 11f, color);
        tv.setTypeface(Ui.SANS_BOLD);
        tv.setLetterSpacing(0.08f);
        tv.setPadding(0, 0, 0, Ui.dp(this, 8));
        return tv;
    }

    private LinearLayout buildCard(int bgColor, int borderColor) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(Ui.dp(this, 14), Ui.dp(this, 14), Ui.dp(this, 14), Ui.dp(this, 14));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setStroke(Ui.strokePx(this, 1f), borderColor);
        bg.setCornerRadius(Ui.dp(this, 18));
        card.setBackground(bg);
        return card;
    }

    private void addCardWithMargin(LinearLayout parent, View card, int bottomDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, Ui.dp(this, bottomDp));
        parent.addView(card, lp);
    }

    private Button buildSquareIconBtn(String glyph, String desc, int bgColor, int textColor, View.OnClickListener onClick) {
        Button b = new Button(this);
        b.setText(glyph);
        b.setTextSize(18f);
        b.setTextColor(textColor);
        b.setAllCaps(false);
        b.setContentDescription(desc);
        b.setMinWidth(Ui.dp(this, 48));
        b.setMinHeight(Ui.dp(this, 48));
        b.setPadding(0, 0, 0, 0);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setCornerRadius(Ui.dp(this, 24));
        b.setBackground(bg);
        b.setStateListAnimator(null);
        b.setOnClickListener(Ui.withHaptic(onClick));
        return b;
    }

    private Button buildPill(String label, int bgColor, int textColor, View.OnClickListener onClick) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(13f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setTextColor(textColor);
        b.setAllCaps(false);
        b.setSingleLine(true);
        b.setMinHeight(Ui.dp(this, 48));
        b.setMinimumHeight(Ui.dp(this, 48));
        b.setPadding(Ui.dp(this, 12), 0, Ui.dp(this, 12), 0);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setCornerRadius(Ui.dp(this, 14));
        b.setBackground(bg);
        b.setStateListAnimator(null);
        Ui.attachPressSpring(b);
        b.setOnClickListener(Ui.withHaptic(onClick));
        return b;
    }

    private TextView buildKpiBox(String title, String value, int bgColor, int titleColor, int valueColor) {
        TextView tv = Ui.text(this, title + "\n" + value, 12f, valueColor);
        tv.setTypeface(Ui.SANS_MEDIUM);
        tv.setPadding(Ui.dp(this, 10), Ui.dp(this, 8), Ui.dp(this, 10), Ui.dp(this, 8));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setCornerRadius(Ui.dp(this, 12));
        tv.setBackground(bg);
        return tv;
    }

    private void addWeighted(LinearLayout row, View child, int marginEndDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(0, 0, Ui.dp(this, marginEndDp), 0);
        row.addView(child, lp);
    }

    private static void setDotColor(View dot, int color) {
        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.OVAL);
        bg.setColor(color);
        dot.setBackground(bg);
    }
}
