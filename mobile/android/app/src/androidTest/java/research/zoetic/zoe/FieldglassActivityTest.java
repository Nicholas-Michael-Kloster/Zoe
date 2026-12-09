package research.zoetic.zoe;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.scrollTo;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withText;
import static org.hamcrest.Matchers.containsString;

import androidx.test.ext.junit.rules.ActivityScenarioRule;
import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public class FieldglassActivityTest {
    @Rule
    public ActivityScenarioRule<FieldglassActivity> activity = new ActivityScenarioRule<>(FieldglassActivity.class);

    @Test
    public void fieldglassActivityDisplaysControlsAndNonClinicalNotice() {
        onView(withId(R.id.fieldglass_status_badge)).check(matches(isDisplayed()));
        onView(withId(R.id.fieldglass_pick_video_btn)).check(matches(isDisplayed()));
        onView(withId(R.id.fieldglass_record_video_btn)).check(matches(isDisplayed()));
        onView(withId(R.id.fieldglass_prompt_input)).perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.fieldglass_upload_btn)).perform(scrollTo()).check(matches(isDisplayed()));
        onView(withId(R.id.fieldglass_ask_talk_btn)).perform(scrollTo()).check(matches(isDisplayed()));
        onView(withText(containsString("advisory_only=true"))).perform(scrollTo()).check(matches(isDisplayed()));
    }
}
