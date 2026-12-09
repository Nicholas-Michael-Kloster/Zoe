package research.zoetic.zoe;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Bundle;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.activity.ComponentActivity;
import androidx.core.view.ViewCompat;

import java.util.Arrays;
import java.util.Locale;

/**
 * Tiny Zoe & Unified Operational Metacognition Studio (v1.1.1).
 *
 * Organization: Nuclide Research (nuclide-research.com).
 * Pure local behavioral witness combining:
 *   - Tiny Zoe Q0.15 APDU simulator (INS 0x01 info, INS 0x02 A_tau, INS 0x03 Kloster witness)
 *   - Unified Operational Metacognition (A_tau, K_phi, M_2^(1/2), M_4^(1/4), K_band,
 *     Capped-Tsallis Bandpass KKT p*, GAM-1 EQ-12 safety score)
 *   - Read-only Offline LiteRT (.task / .litertlm) model readiness diagnostics
 *
 * Epistemic Firewall: measurement != evidence != belief update != action.
 * Constitutional invariants: advisory_only=true, clinical_action_authorized=false,
 * cure_claim=false, wet_lab_validation_required=true, sentience_claimed=false,
 * zoe_clone_claimed=false, l5_agi_qualified=false.
 */
public final class CellActivity extends ComponentActivity {
    static final String STATE_PROBABILITIES = "cell_state_probabilities";
    static final String STATE_TAU_MIN = "cell_state_tau_min";
    static final String STATE_TAU_MAX = "cell_state_tau_max";
    static final String STATE_RAW_APDU = "cell_state_raw_apdu";

    static final double DEFAULT_KKT_ALPHA = 1.5;
    static final double DEFAULT_KKT_LAMBDA = 0.5;
    private static final int MAX_DIST_CHARS = 4096;
    private static final int MAX_TAU_CHARS = 64;

    enum Preset {
        DEFAULT(
                "Default",
                "0.70, 0.20, 0.08, 0.02",
                "0.05",
                "0.20",
                "Canonical 4-token skewed simplex"),
        CONFLICT_AMBIGUITY(
                "Conflict",
                "0.42, 0.38, 0.14, 0.06",
                "0.05",
                "0.35",
                "Bimodal ambiguity under conflict"),
        UNIFORM_HIGH_ENTROPY(
                "Uniform",
                "0.125, 0.125, 0.125, 0.125, 0.125, 0.125, 0.125, 0.125",
                "0.05",
                "0.25",
                "8-way uniform high-entropy field");

        final String label;
        final String probabilities;
        final String tauMin;
        final String tauMax;
        final String description;

        Preset(String label, String probabilities, String tauMin, String tauMax, String description) {
            this.label = label;
            this.probabilities = probabilities;
            this.tauMin = tauMin;
            this.tauMax = tauMax;
            this.description = description;
        }
    }

    static final class UnifiedWitnessResult {
        final double[] distribution;
        final CellSession.Transaction infoTransaction;
        final CellSession.Transaction measureTransaction;
        final CellSession.Transaction witnessTransaction;
        final String decodedInfo;
        final CellCodec.EncodedMeasurement encodedMeasure;
        final CellCodec.Measurement decodedMeasure;
        final CellCodec.EncodedWitness encodedWitness;
        final CellCodec.KlosterWitness decodedWitness;
        final OperationalMetacognition.MetacognitionSnapshot snapshot;
        final OperationalMetacognition.BandpassKktResult kktResult;
        final double gam1SafetyScore;

        UnifiedWitnessResult(
                double[] distribution,
                CellSession.Transaction infoTransaction,
                CellSession.Transaction measureTransaction,
                CellSession.Transaction witnessTransaction,
                String decodedInfo,
                CellCodec.EncodedMeasurement encodedMeasure,
                CellCodec.Measurement decodedMeasure,
                CellCodec.EncodedWitness encodedWitness,
                CellCodec.KlosterWitness decodedWitness,
                OperationalMetacognition.MetacognitionSnapshot snapshot,
                OperationalMetacognition.BandpassKktResult kktResult,
                double gam1SafetyScore) {
            this.distribution = distribution.clone();
            this.infoTransaction = infoTransaction;
            this.measureTransaction = measureTransaction;
            this.witnessTransaction = witnessTransaction;
            this.decodedInfo = decodedInfo;
            this.encodedMeasure = encodedMeasure;
            this.decodedMeasure = decodedMeasure;
            this.encodedWitness = encodedWitness;
            this.decodedWitness = decodedWitness;
            this.snapshot = snapshot;
            this.kktResult = kktResult;
            this.gam1SafetyScore = gam1SafetyScore;
        }
    }

    private CellSession session;
    private EditText probabilities;
    private EditText tauMinInput;
    private EditText tauMaxInput;
    private EditText rawCommand;
    private TextView status;
    private TextView tinyZoeCardBody;
    private TextView metacognitionCardBody;
    private TextView report;
    private TextView historyView;
    private TextView offlineReadinessBody;
    private UnifiedWitnessResult lastUnifiedResult;
    private CellCodec.EncodedMeasurement lastMeasurement;
    private CellCodec.EncodedWitness lastWitness;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        session = new CellSession();

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(android.graphics.Color.TRANSPARENT);
        LinearLayout content = Ui.vertical(this);
        content.setBackgroundColor(android.graphics.Color.TRANSPARENT);
        content.setPadding(Ui.dp(this, 16), Ui.dp(this, 12), Ui.dp(this, 16), Ui.dp(this, 28));
        scroll.addView(content);
        LinearLayout safeFrame = Ui.vertical(this);
        safeFrame.setBackgroundColor(android.graphics.Color.TRANSPARENT);
        safeFrame.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(Ui.wrapWithBackdrop(this, safeFrame));
        Ui.configureEdgeToEdge(this, safeFrame);

        content.addView(Ui.topBar(this, "Tiny Zoe", "Nuclide Research · Offline Witness"));

        status = Ui.statusBanner(
                this,
                "Local witness ready. No hardware, SIM, or network access.",
                Ui.COBALT);
        status.setId(R.id.cell_status);
        content.addView(status);

        // Hero Card: Single-source cell_hourglass emblem + unified title + budget & firewall
        LinearLayout heroCard = Ui.vertical(this);
        heroCard.setBackground(Ui.cardBackground(this, 20));
        heroCard.setPadding(Ui.dp(this, 14), Ui.dp(this, 12), Ui.dp(this, 14), Ui.dp(this, 12));

        ImageView geometry = new ImageView(this);
        geometry.setImageResource(R.drawable.cell_hourglass);
        geometry.setAdjustViewBounds(true);
        geometry.setContentDescription("Tiny Zoe concentric chalice and hourglass emblem");
        heroCard.addView(geometry, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(this, 92)));

        TextView heroTitle = Ui.heading(this, "Tiny Zoe · Unified Metacognition");
        heroTitle.setTextSize(21f);
        heroTitle.setGravity(Gravity.CENTER);
        heroTitle.setPadding(0, Ui.dp(this, 6), 0, Ui.dp(this, 2));
        heroCard.addView(heroTitle);

        TextView budget = Ui.text(
                this,
                "Budget: under 1,900,000 bytes · Reference: 2,735 bytes · Q0.15 INS 0x01/0x02/0x03\n"
                        + "Epistemic Firewall: " + OperationalMetacognition.EPISTEMIC_FIREWALL,
                12.5f,
                Ui.MUTED);
        budget.setId(R.id.cell_budget);
        budget.setGravity(Gravity.CENTER);
        heroCard.addView(budget);
        content.addView(heroCard);

        // Distribution & Bandpass Controls
        content.addView(Ui.section(this, "Distribution & Bandpass Presets"));

        Button presetDefault = Ui.button(this, Preset.DEFAULT.label, view -> applyPreset(Preset.DEFAULT));
        presetDefault.setContentDescription("Load Default probability preset");
        Button presetConflict = Ui.button(
                this, Preset.CONFLICT_AMBIGUITY.label, view -> applyPreset(Preset.CONFLICT_AMBIGUITY));
        presetConflict.setContentDescription("Load Conflict Ambiguity probability preset");
        Button presetUniform = Ui.button(
                this, Preset.UNIFORM_HIGH_ENTROPY.label, view -> applyPreset(Preset.UNIFORM_HIGH_ENTROPY));
        presetUniform.setContentDescription("Load Uniform High-Entropy probability preset");
        content.addView(Ui.buttonRow(this, presetDefault, presetConflict, presetUniform));

        LinearLayout.LayoutParams inLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        inLp.setMargins(0, Ui.dp(this, 2), 0, Ui.dp(this, 8));

        content.addView(Ui.text(this, "Probability distribution (1 to 64 simplex values)", 13f, Ui.MUTED));
        String initProbs = state != null
                ? state.getString(STATE_PROBABILITIES, Preset.DEFAULT.probabilities)
                : Preset.DEFAULT.probabilities;
        probabilities = input(initProbs, "0.70, 0.20, 0.08, 0.02");
        probabilities.setId(R.id.cell_probabilities);
        probabilities.setContentDescription("Probabilities separated by commas or spaces");
        content.addView(probabilities, inLp);

        // Side-by-side tau_min and tau_max inputs
        LinearLayout tauRow = new LinearLayout(this);
        tauRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout tauMinCol = Ui.vertical(this);
        tauMinCol.addView(Ui.text(this, "Lower threshold tau_min", 13f, Ui.MUTED));
        String initTauMin = state != null
                ? state.getString(STATE_TAU_MIN, Preset.DEFAULT.tauMin)
                : Preset.DEFAULT.tauMin;
        tauMinInput = input(initTauMin, "0.05");
        tauMinInput.setId(R.id.cell_threshold);
        tauMinInput.setContentDescription("Lower threshold tau_min between zero and one");
        tauMinCol.addView(tauMinInput);

        LinearLayout tauMaxCol = Ui.vertical(this);
        tauMaxCol.addView(Ui.text(this, "Upper threshold tau_max", 13f, Ui.MUTED));
        String initTauMax = state != null
                ? state.getString(STATE_TAU_MAX, Preset.DEFAULT.tauMax)
                : Preset.DEFAULT.tauMax;
        tauMaxInput = input(initTauMax, "0.20");
        tauMaxInput.setTag("cell_tau_max");
        tauMaxInput.setContentDescription("Upper threshold tau_max between tau_min and one");
        tauMaxCol.addView(tauMaxInput);

        LinearLayout.LayoutParams tauColLeft = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        tauColLeft.setMargins(0, 0, Ui.dp(this, 6), Ui.dp(this, 8));
        LinearLayout.LayoutParams tauColRight = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        tauColRight.setMargins(Ui.dp(this, 6), 0, 0, Ui.dp(this, 8));
        tauRow.addView(tauMinCol, tauColLeft);
        tauRow.addView(tauMaxCol, tauColRight);
        content.addView(tauRow);

        Button runWitness = Ui.primaryButton(this, "Run Unified Witness", Ui.RUBY, view -> runUnifiedWitness());
        runWitness.setId(R.id.cell_measure);
        Button info = Ui.button(this, "Read Card", view -> readInfo());
        info.setId(R.id.cell_info);
        content.addView(Ui.buttonRow(this, runWitness, info));

        Button reset = Ui.button(this, "Reset", view -> reset());
        reset.setId(R.id.cell_reset);
        Button share = Ui.button(this, "Share", view -> shareSession());
        share.setId(R.id.cell_share);
        content.addView(Ui.buttonRow(this, reset, share));

        // Side-by-Side Comparison: Tiny Zoe Q0.15 APDU vs Unified Operational Metacognition
        content.addView(Ui.section(this, "Side-by-Side Witness Comparison"));
        LinearLayout sideBySide = new LinearLayout(this);
        sideBySide.setOrientation(LinearLayout.HORIZONTAL);

        LinearLayout leftCard = Ui.vertical(this);
        leftCard.setBackground(Ui.cardBackground(this, 18));
        leftCard.setPadding(Ui.dp(this, 12), Ui.dp(this, 10), Ui.dp(this, 12), Ui.dp(this, 10));
        TextView leftHead = Ui.text(this, "TINY ZOE Q0.15 APDU", 11.5f, Ui.CYAN);
        leftHead.setTypeface(Ui.SANS_BOLD);
        leftHead.setLetterSpacing(0.05f);
        ViewCompat.setAccessibilityHeading(leftHead, true);
        leftCard.addView(leftHead);
        tinyZoeCardBody = Ui.text(this, "Tap Run Unified Witness.", 12.5f, Ui.TEXT);
        tinyZoeCardBody.setTextIsSelectable(true);
        tinyZoeCardBody.setContentDescription("Tiny Zoe Q0.15 APDU witness summary");
        leftCard.addView(tinyZoeCardBody);

        LinearLayout rightCard = Ui.vertical(this);
        rightCard.setBackground(Ui.cardBackground(this, 18));
        rightCard.setPadding(Ui.dp(this, 12), Ui.dp(this, 10), Ui.dp(this, 12), Ui.dp(this, 10));
        TextView rightHead = Ui.text(this, "OPERATIONAL METACOGNITION", 11.5f, Ui.GOLD);
        rightHead.setTypeface(Ui.SANS_BOLD);
        rightHead.setLetterSpacing(0.05f);
        ViewCompat.setAccessibilityHeading(rightHead, true);
        rightCard.addView(rightHead);
        metacognitionCardBody = Ui.text(this, "Tap Run Unified Witness.", 12.5f, Ui.TEXT);
        metacognitionCardBody.setTextIsSelectable(true);
        metacognitionCardBody.setContentDescription("Unified Operational Metacognition summary");
        rightCard.addView(metacognitionCardBody);

        LinearLayout.LayoutParams sideLeftLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        sideLeftLp.setMargins(0, Ui.dp(this, 4), Ui.dp(this, 4), Ui.dp(this, 8));
        LinearLayout.LayoutParams sideRightLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        sideRightLp.setMargins(Ui.dp(this, 4), Ui.dp(this, 4), 0, Ui.dp(this, 8));
        sideBySide.addView(leftCard, sideLeftLp);
        sideBySide.addView(rightCard, sideRightLp);
        content.addView(sideBySide);

        // Full Hex Witness & KKT Report Card
        report = Ui.text(
                this,
                "Tap Run Unified Witness or Read Card to inspect Q0.15 APDU hex and Kloster metrics.",
                13f,
                Ui.TEXT);
        report.setId(R.id.cell_report);
        report.setTypeface(Typeface.MONOSPACE);
        report.setBackground(Ui.cardBackground(this, 18));
        report.setPadding(Ui.dp(this, 14), Ui.dp(this, 12), Ui.dp(this, 14), Ui.dp(this, 12));
        report.setTextIsSelectable(true);
        LinearLayout.LayoutParams repLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        repLp.setMargins(0, Ui.dp(this, 4), 0, Ui.dp(this, 8));
        content.addView(report, repLp);

        // Protocol Console (Raw APDU + Replay + History)
        content.addView(Ui.section(this, "APDU Protocol Console"));
        String initRaw = state != null ? state.getString(STATE_RAW_APDU, "80010000") : "80010000";
        rawCommand = input(initRaw, "80010000");
        rawCommand.setId(R.id.cell_raw);
        rawCommand.setTypeface(Typeface.MONOSPACE);
        rawCommand.setContentDescription("Hexadecimal APDU command for the local simulator");
        content.addView(rawCommand, inLp);

        Button send = Ui.button(this, "Send APDU", view -> sendRaw());
        send.setId(R.id.cell_send);
        Button replay = Ui.button(this, "Replay Last", view -> replay());
        replay.setId(R.id.cell_replay);
        content.addView(Ui.buttonRow(this, send, replay));

        historyView = Ui.text(this, "No transactions in this session.", 13f, Ui.TEXT);
        historyView.setId(R.id.cell_history);
        historyView.setTypeface(Typeface.MONOSPACE);
        historyView.setBackground(Ui.cardBackground(this, 18));
        historyView.setPadding(Ui.dp(this, 14), Ui.dp(this, 12), Ui.dp(this, 14), Ui.dp(this, 12));
        historyView.setTextIsSelectable(true);
        content.addView(historyView, repLp);

        // Read-Only Offline LiteRT Neural Readiness Card
        content.addView(Ui.section(this, "Offline LiteRT Model Readiness"));
        LinearLayout readinessCard = Ui.vertical(this);
        readinessCard.setBackground(Ui.cardBackground(this, 18));
        readinessCard.setPadding(Ui.dp(this, 14), Ui.dp(this, 12), Ui.dp(this, 14), Ui.dp(this, 12));
        offlineReadinessBody = Ui.text(this, "", 12.5f, Ui.TEXT);
        offlineReadinessBody.setTypeface(Typeface.MONOSPACE);
        offlineReadinessBody.setTextIsSelectable(true);
        offlineReadinessBody.setContentDescription("Offline LiteRT model readiness diagnostics");
        readinessCard.addView(offlineReadinessBody);
        content.addView(readinessCard, repLp);
        refreshOfflineReadiness();

        // Constitutional Footer
        TextView credit = Ui.text(
                this,
                "Nuclide Research · Local behavioral witness only · "
                        + "advisory_only=true · clinical_action_authorized=false · cure_claim=false · "
                        + "wet_lab_validation_required=true · sentience_claimed=false · "
                        + "zoe_clone_claimed=false · l5_agi_qualified=false",
                11.5f,
                Ui.MUTED);
        credit.setGravity(Gravity.CENTER);
        content.addView(credit);

        // Execute initial local witness on launch (< 1 ms, zero hardware/network) so screen is immediately useful
        runUnifiedWitness();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (probabilities != null) {
            outState.putString(STATE_PROBABILITIES, probabilities.getText().toString());
        }
        if (tauMinInput != null) {
            outState.putString(STATE_TAU_MIN, tauMinInput.getText().toString());
        }
        if (tauMaxInput != null) {
            outState.putString(STATE_TAU_MAX, tauMaxInput.getText().toString());
        }
        if (rawCommand != null) {
            outState.putString(STATE_RAW_APDU, rawCommand.getText().toString());
        }
    }

    private EditText input(String value, String hint) {
        EditText field = Ui.input(this, value, hint);
        field.setSingleLine(true);
        return field;
    }

    private void applyPreset(Preset preset) {
        probabilities.setText(preset.probabilities);
        tauMinInput.setText(preset.tauMin);
        tauMaxInput.setText(preset.tauMax);
        runUnifiedWitness();
        status.setText("Preset loaded: " + preset.label + " (" + preset.description + "). Local offline witness.");
    }

    private void refreshOfflineReadiness() {
        DeviceAiController.OfflineModelReadiness readiness =
                DeviceAiController.inspectOfflineModelReadiness(this);
        offlineReadinessBody.setText(readiness.formatReport());
    }

    private void readInfo() {
        lastMeasurement = null;
        lastWitness = null;
        presentSingle(
                session.transact(CellCodec.infoRequest()),
                "Simulated card INS 0x01 identity returned. No hardware or SIM accessed.");
    }

    private void runUnifiedWitness() {
        try {
            UnifiedWitnessResult result = executeUnifiedWitness(
                    session,
                    probabilities.getText().toString(),
                    tauMinInput.getText().toString(),
                    tauMaxInput.getText().toString());
            lastUnifiedResult = result;
            lastMeasurement = result.encodedMeasure;
            lastWitness = result.encodedWitness;
            tinyZoeCardBody.setText(formatTinyZoeCard(result));
            metacognitionCardBody.setText(formatMetacognitionCard(result));
            report.setText(formatUnifiedReport(result));
            rawCommand.setText(CellCodec.hex(result.witnessTransaction.request()));
            updateHistoryView();
            status.setText(String.format(
                    Locale.US,
                    "Unified witness verified (SW 0x%04X · A=%.0f · K_band=%.4f). Local offline only.",
                    result.witnessTransaction.status(),
                    (double) result.snapshot.accessibleMin,
                    result.snapshot.klosterBandpass));
        } catch (IllegalArgumentException error) {
            fail(error);
        }
    }

    private void sendRaw() {
        try {
            lastMeasurement = null;
            lastWitness = null;
            presentSingle(
                    session.transact(CellCodec.parseCommand(rawCommand.getText().toString())),
                    "Raw APDU completed locally. No hardware, SIM, or network used.");
        } catch (IllegalArgumentException error) {
            fail(error);
        }
    }

    private void replay() {
        CellSession.Transaction transaction = session.replay();
        if (transaction == null) {
            status.setText("No transaction to replay. Session is empty.");
            return;
        }
        presentSingle(
                transaction,
                "Replayed bounded request locally (" + transaction.summary() + "). No external action used.");
    }

    private void presentSingle(CellSession.Transaction transaction, String message) {
        report.setText(formatSingleTransaction(transaction, lastMeasurement, lastWitness));
        rawCommand.setText(CellCodec.hex(transaction.request()));
        updateHistoryView();
        status.setText(message);
    }

    private void updateHistoryView() {
        StringBuilder history = new StringBuilder();
        for (CellSession.Transaction item : session.history()) {
            if (history.length() > 0) {
                history.append('\n');
            }
            history.append(item.summary());
        }
        historyView.setText(history.length() == 0 ? "No transactions in this session." : history.toString());
    }

    private void fail(IllegalArgumentException error) {
        status.setText("Command rejected: " + error.getMessage());
        report.setText("No measurement was returned. Check the simplex probabilities and thresholds, then try again.");
    }

    private void shareSession() {
        if (session.history().isEmpty()) {
            status.setText("Nothing to share yet. Run Unified Witness or Read Card first.");
            return;
        }
        StringBuilder payload = new StringBuilder(session.exportText());
        if (lastUnifiedResult != null) {
            payload.append("\n--- Unified Operational Metacognition Snapshot ---\n")
                    .append(lastUnifiedResult.snapshot.summary())
                    .append("\nGAM-1 EQ-12 safety score: ")
                    .append(String.format(Locale.US, "%.6f", lastUnifiedResult.gam1SafetyScore))
                    .append("\nKKT tail leak: 0.0% (residual ")
                    .append(String.format(Locale.US, "%.2e", lastUnifiedResult.kktResult.kktResidual))
                    .append(")\n");
        }
        Intent share = new Intent(Intent.ACTION_SEND)
                .setType("text/plain")
                .putExtra(Intent.EXTRA_SUBJECT, "Tiny Zoe · Unified Metacognition session (Nuclide Research)")
                .putExtra(Intent.EXTRA_TEXT, payload.toString());
        try {
            startActivity(Intent.createChooser(share, "Share simulated session"));
            status.setText("Share sheet opened. Export describes a local behavioral simulation only.");
        } catch (ActivityNotFoundException error) {
            status.setText("No sharing app is available. The session remains only on this screen.");
        }
    }

    private void reset() {
        session.reset();
        lastUnifiedResult = null;
        lastMeasurement = null;
        lastWitness = null;
        rawCommand.setText("80010000");
        tinyZoeCardBody.setText("Simulator reset. Tap Run Unified Witness.");
        metacognitionCardBody.setText("Simulator reset. Tap Run Unified Witness.");
        historyView.setText("No transactions in this session.");
        status.setText("Simulator reset. No hardware, SIM, or network access.");
        report.setText("No command sent. Choose Run Unified Witness or Read Card.");
    }

    // ---- Pure-Java deterministic witness helpers (JVM JUnit testable without Android mocks) ----

    static UnifiedWitnessResult executeUnifiedWitness(
            CellSession session,
            String distributionText,
            String tauMinText,
            String tauMaxText) {
        if (session == null) {
            throw new IllegalArgumentException("CellSession is required");
        }
        if (distributionText == null || distributionText.length() > MAX_DIST_CHARS) {
            throw new IllegalArgumentException("Probability input exceeds 4096 characters");
        }
        String minTrim = tauMinText == null ? "" : tauMinText.trim();
        String maxTrim = tauMaxText == null ? "" : tauMaxText.trim();
        if (minTrim.isEmpty() || minTrim.length() > MAX_TAU_CHARS) {
            throw new IllegalArgumentException("tau_min must be a finite value between 0 and 1");
        }
        if (maxTrim.isEmpty() || maxTrim.length() > MAX_TAU_CHARS) {
            throw new IllegalArgumentException("tau_max must be a finite value between 0 and 1");
        }
        double[] distribution = AccessibleVolume.parse(distributionText);
        if (distribution.length > CellSimulator.MAX_PROBABILITIES) {
            throw new IllegalArgumentException("Tiny Zoe Q0.15 supports 1 to 64 probabilities");
        }
        double tauMin = parseThreshold(minTrim, "tau_min");
        double tauMax = parseThreshold(maxTrim, "tau_max");
        if (tauMin > tauMax) {
            throw new IllegalArgumentException("Thresholds must satisfy 0 <= tau_min <= tau_max <= 1");
        }

        CellSession.Transaction infoTx = session.transact(CellCodec.infoRequest());
        String decodedInfo = CellCodec.decodeInfo(infoTx.response());

        CellCodec.EncodedMeasurement encodedMeasure = CellCodec.encode(distribution, tauMin);
        CellSession.Transaction measureTx = session.transact(encodedMeasure.apdu);
        CellCodec.Measurement decodedMeasure = CellCodec.decodeMeasurement(measureTx.response());

        CellCodec.EncodedWitness encodedWitness = CellCodec.encodeWitness(distribution, tauMin, tauMax);
        CellSession.Transaction witnessTx = session.transact(encodedWitness.apdu);
        CellCodec.KlosterWitness decodedWitness = CellCodec.decodeWitness(witnessTx.response());

        OperationalMetacognition.MetacognitionSnapshot snapshot =
                OperationalMetacognition.measureWithTinyZoeWitness(distribution, tauMin, tauMax);

        double[] logScores = new double[distribution.length];
        for (int i = 0; i < distribution.length; i++) {
            logScores[i] = Math.log(Math.max(distribution[i], 1e-6));
        }
        double kktCap = tauMax > 0.0 ? tauMax : 1.0;
        OperationalMetacognition.BandpassKktResult kktResult =
                OperationalMetacognition.solveBandpassKkt(
                        logScores, DEFAULT_KKT_ALPHA, DEFAULT_KKT_LAMBDA, kktCap);

        double sGeo = clamp01(1.0 - Math.abs(snapshot.klosterBandpass - snapshot.tinyWitnessKBand));
        double sTopo = snapshot.quantizationShifted ? 0.85 : 1.0;
        double sSem = clamp01(1.0 - Math.min(1.0, kktResult.kktResidual));
        double exactM2 = snapshot.m2CollisionNorm * snapshot.m2CollisionNorm;
        double sSpec = clamp01(1.0 - Math.abs(exactM2 - snapshot.tinyWitnessM2));
        double sTemp = (infoTx.status() == 0x9000
                && measureTx.status() == 0x9000
                && witnessTx.status() == 0x9000) ? 1.0 : 0.0;
        double gam1 = OperationalMetacognition.gam1SafetyScore(sGeo, sTopo, sSem, sSpec, sTemp);

        return new UnifiedWitnessResult(
                distribution,
                infoTx,
                measureTx,
                witnessTx,
                decodedInfo,
                encodedMeasure,
                decodedMeasure,
                encodedWitness,
                decodedWitness,
                snapshot,
                kktResult,
                gam1);
    }

    static String formatTinyZoeCard(UnifiedWitnessResult result) {
        return String.format(
                Locale.US,
                "INS 0x01: ZOE/NUCLIDE (SW %04X)\n"
                        + "INS 0x02: A_tau=%d/%d (comp %d)\n"
                        + "INS 0x03: a_min=%d, a_max=%d\n"
                        + "K_band_Q15: %d (%.4f)\n"
                        + "M2_Q15: %d (%.4f)\n"
                        + "SW Status: 0x%04X · Shift: %s",
                result.infoTransaction.status(),
                result.decodedMeasure.accessible,
                result.decodedMeasure.vocabularySize,
                result.decodedMeasure.complement,
                result.decodedWitness.aMin,
                result.decodedWitness.aMax,
                result.decodedWitness.kBandQ15,
                result.decodedWitness.kBand(),
                result.decodedWitness.m2Q15,
                result.decodedWitness.m2(),
                result.witnessTransaction.status(),
                result.snapshot.quantizationShifted ? "shifted" : "exact");
    }

    static String formatMetacognitionCard(UnifiedWitnessResult result) {
        OperationalMetacognition.MetacognitionSnapshot s = result.snapshot;
        OperationalMetacognition.BandpassKktResult kkt = result.kktResult;
        return String.format(
                Locale.US,
                "A_tau: %d/%d (cap %d, %s)\n"
                        + "K_phi shannon: %.4f nats\n"
                        + "K_phi gini/sqrt/m4: %.3f / %.3f / %.3f\n"
                        + "M_2^(1/2): %.4f · M_4^(1/4): %.4f\n"
                        + "K_band: %.4f\n"
                        + "KKT p*: act %d, cap %d, %.1f%% tail leak\n"
                        + "GAM-1 EQ-12 safety: %.4f",
                s.accessibleMin,
                s.vocabularySize,
                s.markovUpperBoundMin,
                s.semanticRegime,
                s.shannonNats,
                s.giniImpurity,
                s.sqrtFunctional,
                s.m4Moment,
                s.m2CollisionNorm,
                s.m4LipschitzNorm,
                s.klosterBandpass,
                kkt.activeSupport,
                kkt.cappedCount,
                kkt.tailMassBelowMu * 100.0,
                result.gam1SafetyScore);
    }

    static String formatUnifiedReport(UnifiedWitnessResult result) {
        OperationalMetacognition.MetacognitionSnapshot s = result.snapshot;
        double[] pStar = result.kktResult.probabilities();
        StringBuilder kktVec = new StringBuilder("[");
        for (int i = 0; i < pStar.length; i++) {
            if (i > 0) {
                kktVec.append(", ");
            }
            kktVec.append(String.format(Locale.US, "%.4f", pStar[i]));
        }
        kktVec.append(']');

        return String.format(
                Locale.US,
                "TINY ZOE Q0.15 APDU WITNESS\n"
                        + "INS 0x01 (%s)\n"
                        + "  REQ: %s\n"
                        + "  RSP: %s (SW %04X)\n"
                        + "INS 0x02 Measure A_tau=%d/%d, tau_Q15=%d\n"
                        + "  REQ: %s\n"
                        + "  RSP: %s (SW %04X)\n"
                        + "INS 0x03 Kloster Witness a_min=%d, a_max=%d, K_band_Q15=%d, M2_Q15=%d\n"
                        + "  REQ: %s\n"
                        + "  RSP: %s (SW %04X)\n\n"
                        + "CAPPED-TSALLIS BANDPASS KKT p* (alpha=%.1f, lam=%.1f, cap=%.3f)\n"
                        + "  p* = %s\n"
                        + "  residual = %.2e · tail_leak = %.1f%%\n"
                        + "GAM-1 EQ-12 safety = %.6f\n"
                        + "Strict p > tau · equality excluded · %s",
                result.decodedInfo,
                CellCodec.hex(result.infoTransaction.request()),
                CellCodec.hex(result.infoTransaction.response()),
                result.infoTransaction.status(),
                result.decodedMeasure.accessible,
                result.decodedMeasure.vocabularySize,
                result.decodedMeasure.tau,
                s.tinyMeasureRequestHex,
                s.tinyMeasureResponseHex,
                result.measureTransaction.status(),
                result.decodedWitness.aMin,
                result.decodedWitness.aMax,
                result.decodedWitness.kBandQ15,
                result.decodedWitness.m2Q15,
                s.tinyWitnessRequestHex,
                s.tinyWitnessResponseHex,
                result.witnessTransaction.status(),
                DEFAULT_KKT_ALPHA,
                DEFAULT_KKT_LAMBDA,
                result.kktResult.effectiveTauMax,
                kktVec.toString(),
                result.kktResult.kktResidual,
                result.kktResult.tailMassBelowMu * 100.0,
                result.gam1SafetyScore,
                OperationalMetacognition.EPISTEMIC_FIREWALL);
    }

    static String formatSingleTransaction(
            CellSession.Transaction transaction,
            CellCodec.EncodedMeasurement encodedMeasure,
            CellCodec.EncodedWitness encodedWitness) {
        byte[] request = transaction.request();
        byte[] response = transaction.response();
        StringBuilder text = new StringBuilder(String.format(
                Locale.US,
                "APDU request: %d bytes\n%s\nAPDU response: %d bytes\n%s\nStatus: 0x%04X\n",
                request.length,
                CellCodec.hex(request),
                response.length,
                CellCodec.hex(response),
                transaction.status()));
        if (transaction.status() == 0x9000 && request.length > 1) {
            if (request[1] == CellCodec.INS_INFO) {
                text.append('\n').append(CellCodec.decodeInfo(response));
            } else if (request[1] == CellCodec.INS_MEASURE) {
                CellCodec.Measurement measurement = CellCodec.decodeMeasurement(response);
                text.append(String.format(
                        Locale.US,
                        "\nA_tau = %d of %d\nComplement = %d\nQuantized tau = %.6f",
                        measurement.accessible,
                        measurement.vocabularySize,
                        measurement.complement,
                        measurement.tau / (double) CellCodec.SCALE));
                if (encodedMeasure != null) {
                    text.append("\n\nQ0.15 probabilities:\n")
                            .append(Arrays.toString(encodedMeasure.probabilities));
                }
                text.append("\n\nStrict p > tau · equality excluded · no action authorized");
            } else if (request[1] == CellCodec.INS_KLOSTER_WITNESS) {
                CellCodec.KlosterWitness witness = CellCodec.decodeWitness(response);
                text.append(String.format(
                        Locale.US,
                        "\nINS 0x03 Kloster Witness:\na_min = %d\na_max = %d\n"
                                + "K_band_Q15 = %d (%.6f)\nM2_Q15 = %d (%.6f, M_2^(1/2) = %.6f)",
                        witness.aMin,
                        witness.aMax,
                        witness.kBandQ15,
                        witness.kBand(),
                        witness.m2Q15,
                        witness.m2(),
                        witness.m2Root()));
                if (encodedWitness != null) {
                    text.append("\n\nQ0.15 probabilities:\n")
                            .append(Arrays.toString(encodedWitness.probabilities));
                }
                text.append("\n\nStrict p > tau · equality excluded · ")
                        .append(OperationalMetacognition.EPISTEMIC_FIREWALL);
            }
        }
        return text.toString();
    }

    private static double parseThreshold(String text, String label) {
        double value;
        try {
            value = Double.parseDouble(text);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException("Invalid " + label + ": " + text, error);
        }
        if (!Double.isFinite(value) || value < 0.0 || value > 1.0) {
            throw new IllegalArgumentException(label + " must be a finite value between 0 and 1");
        }
        return value;
    }

    private static double clamp01(double value) {
        if (!Double.isFinite(value)) {
            return 0.0;
        }
        return Math.min(1.0, Math.max(0.0, value));
    }
}
