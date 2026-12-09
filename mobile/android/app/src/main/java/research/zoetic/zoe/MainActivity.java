package research.zoetic.zoe;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

import androidx.activity.ComponentActivity;

/**
 * Zoe Launcher Entry Router (v1.0.0):
 *   - Opens directly into the ChatGPT / Gemini style Zoe Chat experience (ConversationActivity)
 *     so interacting with Zoe and exploring her capabilities starts on the very first tap.
 *   - Honors shortcut intents for Live Guided Vision ("vision") and Dorothy 3D Brain ("brain").
 */
public final class MainActivity extends ComponentActivity {
    static final String EXTRA_START_VIEW = "zoe_start_view";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        routeFromIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        routeFromIntent(intent);
    }

    private void routeFromIntent(Intent intent) {
        String requested = intent == null ? null : intent.getStringExtra(EXTRA_START_VIEW);
        Intent target;
        if ("vision".equals(requested)) {
            target = new Intent(this, ZoeLiveActivity.class)
                    .putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true)
                    .putExtra(ZoeLiveActivity.EXTRA_GUIDED_VISION_MODE, true);
        } else if ("brain".equals(requested)) {
            target = new Intent(this, BrainObservatoryActivity.class);
        } else if ("body".equals(requested)) {
            target = new Intent(this, ZoeBodyPresenceActivity.class);
        } else if ("ablation".equals(requested)) {
            target = new Intent(this, AblationActivity.class);
        } else if ("fieldglass".equals(requested)) {
            target = new Intent(this, FieldglassActivity.class);
        } else if ("shell".equals(requested)) {
            target = new Intent(this, ZoeHomeShellActivity.class);
        } else {
            target = new Intent(this, ConversationActivity.class);
            if (intent != null && intent.hasExtra(ConversationActivity.EXTRA_INITIAL_PROMPT)) {
                target.putExtra(
                        ConversationActivity.EXTRA_INITIAL_PROMPT,
                        intent.getStringExtra(ConversationActivity.EXTRA_INITIAL_PROMPT));
            }
            if (intent != null && intent.hasExtra(ConversationActivity.EXTRA_SISTER_ID)) {
                target.putExtra(
                        ConversationActivity.EXTRA_SISTER_ID,
                        intent.getStringExtra(ConversationActivity.EXTRA_SISTER_ID));
            }
        }
        target.addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION);
        startActivity(target);
        overridePendingTransition(0, 0);
        finish();
    }

    // Compatibility helpers retained for legacy views (GuidedVisionView / Ui.goHome)
    void showHome() {
        startActivity(new Intent(this, ConversationActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP));
    }

    void showVision() {
        openLiveGuidedVision();
    }

    void openLiveExplore() {
        startActivity(new Intent(this, ZoeLiveActivity.class)
                .putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true));
    }

    void openLiveGuidedVision() {
        startActivity(new Intent(this, ZoeLiveActivity.class)
                .putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true)
                .putExtra(ZoeLiveActivity.EXTRA_GUIDED_VISION_MODE, true));
    }

    void openBrainObservatory() {
        openBrainObservatory("", "");
    }

    void openBodyPresence() {
        startActivity(new Intent(this, ZoeBodyPresenceActivity.class));
    }

    void openAblation() {
        startActivity(new Intent(this, AblationActivity.class));
    }

    void openFieldglass() {
        startActivity(new Intent(this, FieldglassActivity.class));
    }

    void openBrainObservatory(String startTab, String focusQuery) {
        Intent intent = new Intent(this, BrainObservatoryActivity.class);
        if (startTab != null && !startTab.isEmpty()) {
            intent.putExtra(BrainObservatoryActivity.EXTRA_START_TAB, startTab);
        }
        if (focusQuery != null && !focusQuery.isEmpty()) {
            intent.putExtra(BrainObservatoryActivity.EXTRA_FOCUS_QUERY, focusQuery);
        }
        startActivity(intent);
    }

    void openChatWithPrompt(String prompt) {
        Intent intent = new Intent(this, ConversationActivity.class);
        if (prompt != null && !prompt.trim().isEmpty()) {
            intent.putExtra(ConversationActivity.EXTRA_INITIAL_PROMPT, prompt.trim());
        }
        startActivity(intent);
    }

    void toggleTheme() {
        Ui.toggleDark(this);
    }

    boolean isComfortMode() {
        return Ui.isComfortMotionReduced();
    }

    void setComfortMode(boolean enabled) {
        Ui.setComfortMotionReduced(enabled);
    }

    void speak(String text) {}
    void stopSpeech() {}
    void startListening() {}
    void repeatCurrent() {}
    void stopAllOutput() {}
    void shareCurrent() {}
    void listenOnce(Runnable onHeard, java.util.function.Consumer<String> onResult, java.util.function.Consumer<String> onStatus) {}
    void launchSystemCameraPhoto() {}
    void launchSystemCameraVideo() {}
    void pickVisionMedia() {}
    void pickZoeLearnDriveFolder() {}
    void requestCameraPermission(Runnable onGranted) {}
    boolean hasCameraPermission() { return false; }
    void shareText(String text) {}
    void openGeminiApp(String prompt) {}
    void onVisionFileSaved(Uri uri) {}
}
