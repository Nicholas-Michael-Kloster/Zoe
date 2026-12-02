package research.zoetic.zoe;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withText;

import android.Manifest;

import androidx.test.ext.junit.rules.ActivityScenarioRule;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.rule.GrantPermissionRule;

import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

/**
 * Verifies Zoe v1.0.0 launches directly into the ChatGPT / Gemini style
 * conversational interface with Capabilities showcase and slide-over Drawer.
 */
@RunWith(AndroidJUnit4.class)
public class MainActivityTest {
    @Rule
    public ActivityScenarioRule<MainActivity> activity = new ActivityScenarioRule<>(MainActivity.class);

    @Rule
    public GrantPermissionRule permissions = GrantPermissionRule.grant(
            Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO);

    @Test
    public void startupOpensDirectlyIntoZoeChatWithCapabilitiesAndComposer() {
        onView(withId(R.id.home_crest_view)).check(matches(isDisplayed()));
        onView(withText("Hi, I'm Zoe")).check(matches(isDisplayed()));
        onView(withId(R.id.home_quick_cards)).check(matches(isDisplayed()));
        onView(withId(R.id.conversation_input)).check(matches(isDisplayed()));
        onView(withId(R.id.conversation_live_btn)).check(matches(isDisplayed()));
    }

    @Test
    public void openingNavigationDrawerShowsCapabilitiesAndSettings() {
        onView(withId(R.id.conversation_threads_btn)).perform(click());
        onView(withText("Live Guided Vision")).check(matches(isDisplayed()));
        onView(withText("Dorothy 3D Brain")).check(matches(isDisplayed()));
        onView(withText("Settings & Accessibility")).check(matches(isDisplayed()));
    }
}
