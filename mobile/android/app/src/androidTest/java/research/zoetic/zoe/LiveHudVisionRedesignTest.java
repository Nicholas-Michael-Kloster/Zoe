package research.zoetic.zoe;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom;
import static androidx.test.espresso.matcher.ViewMatchers.isDescendantOfA;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static androidx.test.espresso.matcher.ViewMatchers.isEnabled;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withTagValue;
import static androidx.test.espresso.matcher.ViewMatchers.withText;
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.is;
import static org.hamcrest.Matchers.not;

import android.Manifest;
import android.text.Layout;
import android.view.View;
import android.view.ViewParent;
import android.widget.Button;
import android.widget.HorizontalScrollView;
import android.widget.TextView;

import androidx.test.core.app.ActivityScenario;
import androidx.test.espresso.UiController;
import androidx.test.espresso.ViewAction;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.rule.GrantPermissionRule;

import org.hamcrest.Description;
import org.hamcrest.Matcher;
import org.hamcrest.TypeSafeMatcher;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

/**
 * Espresso tests for Zoe v1.0.0:
 *   - Full-bleed Live Guided Vision frosted 6-button dock + floating 9-Sister switcher
 *   - ChatGPT / Gemini style Chat-First landing screen with crest, 2x2 capability cards,
 *     floating pill composer, and slide-over navigation drawer
 */
@RunWith(AndroidJUnit4.class)
public class LiveHudVisionRedesignTest {

    @Rule
    public GrantPermissionRule permissions = GrantPermissionRule.grant(
            Manifest.permission.CAMERA,
            Manifest.permission.RECORD_AUDIO);

    @Test
    public void persistentSixButtonDockAndFloatingSwitcherDisplayedOnLaunch() {
        try (ActivityScenario<ZoeLiveActivity> scenario = ActivityScenario.launch(ZoeLiveActivity.class)) {
            onView(withId(R.id.live_sister_switcher_bar)).check(matches(isDisplayed()));
            onView(withId(R.id.live_quick_photo_btn)).check(matches(isDisplayed()));
            onView(withId(R.id.live_quick_gallery_btn)).check(matches(isDisplayed()));
            onView(withId(R.id.live_quick_teach_btn)).check(matches(isDisplayed()));

            onView(withId(R.id.live_dock_camera_btn)).check(matches(allOf(isDisplayed(), withText("Cam"))));
            onView(withId(R.id.live_talk_button)).check(matches(allOf(isDisplayed(), withText("Talk"))));
            onView(withId(R.id.live_dock_pause_sight_btn)).check(matches(allOf(isDisplayed(), withText("Pause"), not(isEnabled()))));
            onView(withId(R.id.live_dock_flip_btn)).check(matches(allOf(isDisplayed(), withText("Flip"))));
            onView(withId(R.id.live_ar_toggle)).check(matches(allOf(isDisplayed(), withText("Focus"))));
            onView(withId(R.id.live_stop_button)).check(matches(allOf(isDisplayed(), withText("End"))));
        }
    }

    @Test
    public void switchingSistersInFloatingBarKeepsLiveCameraActive() {
        try (ActivityScenario<ZoeLiveActivity> scenario = ActivityScenario.launch(ZoeLiveActivity.class)) {
            onView(withId(R.id.live_dock_camera_btn)).perform(click());
            onView(withId(R.id.live_dock_camera_btn)).check(matches(withText("Cam On")));
            onView(withId(R.id.live_dock_pause_sight_btn)).check(matches(isEnabled()));
            onView(withId(R.id.live_state_badge)).check(matches(not(withText(containsString("Mic & camera off")))));

            onView(allOf(isDescendantOfA(withId(R.id.live_sister_switcher_bar)), withTagValue(is((Object) "gemma"))))
                    .perform(scrollHorizontalIntoView(), click());
            onView(withId(R.id.live_dock_camera_btn)).check(matches(withText("Cam On")));
            onView(withId(R.id.live_state_badge)).check(matches(not(withText(containsString("Mic & camera off")))));
            onView(withId(R.id.live_caption_view)).check(matches(withText(containsString("camera live"))));

            onView(allOf(isDescendantOfA(withId(R.id.live_sister_switcher_bar)), withTagValue(is((Object) "tetra"))))
                    .perform(scrollHorizontalIntoView(), click());
            onView(withId(R.id.live_dock_camera_btn)).check(matches(withText("Cam On")));
            onView(withId(R.id.live_state_badge)).check(matches(not(withText(containsString("Mic & camera off")))));
            onView(withId(R.id.live_caption_view)).check(matches(withText(containsString("camera live"))));

            onView(withId(R.id.live_dock_pause_sight_btn)).perform(click());
            onView(withId(R.id.live_dock_pause_sight_btn)).check(matches(withText("Resume")));
            onView(withId(R.id.live_state_badge)).check(matches(withText(containsString("Sight paused"))));
            onView(withId(R.id.live_dock_camera_btn)).check(matches(withText("Cam On")));

            onView(withId(R.id.live_dock_pause_sight_btn)).perform(click());
            onView(withId(R.id.live_dock_pause_sight_btn)).check(matches(withText("Pause")));

            onView(withId(R.id.live_stop_button)).perform(click());
            onView(withId(R.id.live_dock_camera_btn)).check(matches(withText("Cam")));
            onView(withId(R.id.live_state_badge)).check(matches(withText(containsString("Mic & camera off"))));
        }
    }

    @Test
    public void chatFirstShellDisplaysCrestCapabilitiesAndFloatingComposer() {
        try (ActivityScenario<ConversationActivity> scenario = ActivityScenario.launch(ConversationActivity.class)) {
            onView(withId(R.id.home_crest_view)).check(matches(isDisplayed()));
            onView(withId(R.id.home_quick_cards)).check(matches(isDisplayed()));
            onView(withId(R.id.conversation_attach_btn)).check(matches(isDisplayed()));
            onView(withId(R.id.conversation_input)).check(matches(isDisplayed()));
            onView(withId(R.id.conversation_live_btn)).check(matches(isDisplayed()));
        }
    }

    @Test
    public void bottomDockButtonsRenderWithoutTextEllipsisAndToolsSheetTogglesCleanly() {
        try (ActivityScenario<ZoeLiveActivity> scenario = ActivityScenario.launch(ZoeLiveActivity.class)) {
            int[] dockIds = {
                    R.id.live_dock_camera_btn,
                    R.id.live_talk_button,
                    R.id.live_dock_pause_sight_btn,
                    R.id.live_dock_flip_btn,
                    R.id.live_ar_toggle,
                    R.id.live_stop_button
            };
            for (int id : dockIds) {
                onView(withId(id)).check(matches(allOf(isDisplayed(), hasNoEllipsis())));
            }
            onView(allOf(isDisplayed(), withText("Screen"))).check(matches(hasNoEllipsis()));

            onView(withId(R.id.live_ar_toggle)).perform(click());
            onView(withId(R.id.live_ar_toggle)).check(matches(allOf(isDisplayed(), withText("● Focus"), hasNoEllipsis())));
            onView(withId(R.id.live_dock_pause_sight_btn)).check(matches(isEnabled()));

            onView(withId(R.id.live_tools_button)).perform(click());
            onView(withId(R.id.live_tools_sheet)).check(matches(isDisplayed()));
            onView(withId(R.id.live_tools_button)).perform(click());

            onView(withId(R.id.live_stop_button)).perform(click());
            onView(withId(R.id.live_dock_camera_btn)).check(matches(withText("Cam")));
            onView(withId(R.id.live_ar_toggle)).check(matches(withText("Focus")));
            onView(withId(R.id.live_state_badge)).check(matches(withText(containsString("Mic & camera off"))));
        }
    }

    private static Matcher<View> hasNoEllipsis() {
        return new TypeSafeMatcher<>() {
            @Override
            public void describeTo(Description description) {
                description.appendText("TextView/Button with zero ellipsized characters");
            }

            @Override
            protected boolean matchesSafely(View item) {
                if (!(item instanceof TextView)) {
                    return false;
                }
                TextView tv = (TextView) item;
                if (tv.getWidth() <= 0 || tv.getHeight() <= 0) {
                    return false;
                }
                Layout layout = tv.getLayout();
                if (layout == null || layout.getLineCount() <= 0) {
                    return true;
                }
                return layout.getEllipsisCount(0) == 0;
            }
        };
    }

    private static ViewAction scrollHorizontalIntoView() {
        return new ViewAction() {
            @Override
            public Matcher<View> getConstraints() {
                return isDescendantOfA(isAssignableFrom(HorizontalScrollView.class));
            }

            @Override
            public String getDescription() {
                return "scroll HorizontalScrollView to reveal sister chip";
            }

            @Override
            public void perform(UiController uiController, View view) {
                ViewParent p = view.getParent();
                while (p != null && !(p instanceof HorizontalScrollView)) {
                    p = p.getParent();
                }
                if (p instanceof HorizontalScrollView) {
                    HorizontalScrollView hsv = (HorizontalScrollView) p;
                    int targetX = Math.max(0, view.getLeft() - (hsv.getWidth() - view.getWidth()) / 2);
                    hsv.scrollTo(targetX, 0);
                    uiController.loopMainThreadUntilIdle();
                }
            }
        };
    }
}
