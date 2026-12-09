package research.zoetic.zoe;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.action.ViewActions.scrollTo;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static androidx.test.espresso.matcher.ViewMatchers.withContentDescription;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withText;
import static org.hamcrest.Matchers.containsString;

import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.os.SystemClock;

import androidx.test.ext.junit.rules.ActivityScenarioRule;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

/**
 * On-device hardware Espresso verification for CellActivity (Tiny Zoe · Unified Metacognition).
 * Verifies INS 0x01 / INS 0x02 / INS 0x03 APDU witness, OperationalMetacognition metrics,
 * Offline LiteRT Model Readiness diagnostics, preset switching, replay/reset, and rotation safety.
 */
@RunWith(AndroidJUnit4.class)
public class CellActivityTest {
    @Rule
    public ActivityScenarioRule<CellActivity> activity = new ActivityScenarioRule<>(CellActivity.class);

    @Test
    public void cellActivityRendersUnifiedWitnessAndOfflineReadiness() {
        onView(withText(containsString("Tiny Zoe · Unified Metacognition")))
                .perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.cell_status)).perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.cell_budget)).perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.cell_probabilities)).perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.cell_threshold)).perform(scrollTo()).check(matches(isDisplayed()));

        // Verify exact Default INS 0x02 + INS 0x03 APDU hex witness & OperationalMetacognition metrics
        onView(withId(R.id.cell_measure)).perform(scrollTo(), click());
        onView(withId(R.id.cell_report)).perform(scrollTo())
                .check(matches(withText(containsString("800200000A0666599A199A0A3D028F"))))
                .check(matches(withText(containsString("00030001000406669000"))))
                .check(matches(withText(containsString("800300000C0666199A599A199A0A3D028F"))))
                .check(matches(withText(containsString("000300012A3F44B49000"))))
                .check(matches(withText(containsString("GAM-1 EQ-12"))));

        onView(withContentDescription("Tiny Zoe Q0.15 APDU witness summary"))
                .perform(scrollTo())
                .check(matches(withText(containsString("INS 0x03"))))
                .check(matches(withText(containsString("K_band_Q15: 10815"))));

        onView(withContentDescription("Unified Operational Metacognition summary"))
                .perform(scrollTo())
                .check(matches(withText(containsString("K_phi shannon"))))
                .check(matches(withText(containsString("M_2^(1/2)"))))
                .check(matches(withText(containsString("M_4^(1/4)"))))
                .check(matches(withText(containsString("0.0% tail leak"))));

        onView(withId(R.id.cell_history)).perform(scrollTo())
                .check(matches(withText(containsString("INS 03"))))
                .check(matches(withText(containsString("SW 9000"))));

        onView(withContentDescription("Offline LiteRT model readiness diagnostics"))
                .perform(scrollTo())
                .check(matches(withText(containsString("advisory_only=true"))))
                .check(matches(withText(containsString("sentience_claimed=false"))))
                .check(matches(withText(containsString("clinical_action_authorized=false"))));
    }

    @Test
    public void cellActivityHandlesPresetsReplayResetAndRotationWithZeroCrashes() {
        // Switch presets and verify live recalculation
        onView(withText("Conflict")).perform(scrollTo(), click());
        onView(withId(R.id.cell_status)).perform(scrollTo())
                .check(matches(withText(containsString("Conflict"))));

        onView(withText("Uniform")).perform(scrollTo(), click());
        onView(withId(R.id.cell_status)).perform(scrollTo())
                .check(matches(withText(containsString("Uniform"))));

        // Replay last INS 0x03 transaction locally
        onView(withId(R.id.cell_replay)).perform(scrollTo(), click());
        onView(withId(R.id.cell_report)).perform(scrollTo())
                .check(matches(withText(containsString("INS 0x03 Kloster Witness"))));

        // Read Card INS 0x01
        onView(withId(R.id.cell_info)).perform(scrollTo(), click());
        onView(withId(R.id.cell_report)).perform(scrollTo())
                .check(matches(withText(containsString("ZOE/NUCLIDE"))));

        // Rotate Landscape -> Portrait and recreate cleanly without crashes
        rotateAndSettle(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE, Configuration.ORIENTATION_LANDSCAPE);
        onView(withId(R.id.cell_measure)).perform(scrollTo(), click());
        onView(withId(R.id.cell_report)).perform(scrollTo())
                .check(matches(withText(containsString("SW 9000"))));

        rotateAndSettle(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT, Configuration.ORIENTATION_PORTRAIT);
        activity.getScenario().recreate();
        InstrumentationRegistry.getInstrumentation().waitForIdleSync();

        onView(withText(containsString("Tiny Zoe · Unified Metacognition")))
                .perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.cell_reset)).perform(scrollTo(), click());
        onView(withId(R.id.cell_history)).perform(scrollTo())
                .check(matches(withText(containsString("No transactions"))));
    }

    private void rotateAndSettle(int requestedOrientation, int expectedConfigOrientation) {
        activity.getScenario().onActivity(a -> a.setRequestedOrientation(requestedOrientation));
        long deadline = SystemClock.uptimeMillis() + 3000L;
        AtomicInteger current = new AtomicInteger(Configuration.ORIENTATION_UNDEFINED);
        while (SystemClock.uptimeMillis() < deadline) {
            InstrumentationRegistry.getInstrumentation().waitForIdleSync();
            activity.getScenario().onActivity(a ->
                    current.set(a.getResources().getConfiguration().orientation));
            if (current.get() == expectedConfigOrientation) {
                break;
            }
            SystemClock.sleep(50L);
        }
        // Allow Android Shell rotation leash animation to finish before injecting Espresso clicks.
        SystemClock.sleep(450L);
        InstrumentationRegistry.getInstrumentation().waitForIdleSync();
    }
}
