package com.meilleursprix.app;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.webkit.*;
import android.widget.FrameLayout;
import java.util.Calendar;

public class MainActivity extends Activity {
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        root.addView(web);
        root.setOnApplyWindowInsetsListener((v, i) -> {
            v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(),
                    i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
            return i;
        });
        setContentView(root);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.addJavascriptInterface(new Bridge(), "Android");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (!r.getUrl().toString().startsWith("http")) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); }
                catch (Exception e) { return false; }
                return true;
            }
        });
        web.loadUrl("file:///android_asset/index.html");
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::back);
        }
    }

    /** The page decides what "back" means; the app closes only from its first screen. */
    private void back() {
        web.evaluateJavascript("goBack()", result -> {
            if (!"true".equals(result)) finish();
        });
    }

    @Override
    public void onBackPressed() {
        back();
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        boolean ok = results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED;
        Reminder.prefs(this).edit().putBoolean("on", ok).apply();
        Reminder.schedule(this);
        web.evaluateJavascript("reminderResult(" + ok + ")", null);
    }

    public class Bridge {
        @JavascriptInterface
        public void setReminder(boolean on, String title, String text) {
            runOnUiThread(() -> {
                Reminder.prefs(MainActivity.this).edit().putBoolean("on", on)
                        .putString("title", title).putString("text", text).apply();
                if (on && Build.VERSION.SDK_INT >= 33 && checkSelfPermission(
                        Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
                } else {
                    Reminder.schedule(MainActivity.this);
                }
            });
        }
    }

    /** Weekly notification, Thursday around 10:00. */
    public static class Reminder extends BroadcastReceiver {
        static SharedPreferences prefs(Context c) {
            return c.getSharedPreferences("reminder", Context.MODE_PRIVATE);
        }

        static void schedule(Context c) {
            AlarmManager alarms = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
            PendingIntent intent = PendingIntent.getBroadcast(c, 0,
                    new Intent(c, Reminder.class),
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            alarms.cancel(intent);
            if (!prefs(c).getBoolean("on", false)) return;
            Calendar next = Calendar.getInstance();
            next.set(Calendar.HOUR_OF_DAY, 10);
            next.set(Calendar.MINUTE, 0);
            next.set(Calendar.SECOND, 0);
            while (next.get(Calendar.DAY_OF_WEEK) != Calendar.THURSDAY
                    || next.getTimeInMillis() <= System.currentTimeMillis()) {
                next.add(Calendar.DAY_OF_MONTH, 1);
            }
            alarms.setInexactRepeating(AlarmManager.RTC_WAKEUP, next.getTimeInMillis(),
                    7 * AlarmManager.INTERVAL_DAY, intent);
        }

        @Override
        public void onReceive(Context c, Intent in) {
            if (Intent.ACTION_BOOT_COMPLETED.equals(in.getAction())) {
                schedule(c);
                return;
            }
            if (!prefs(c).getBoolean("on", false)) return;
            NotificationManager manager =
                    (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            Notification.Builder note;
            if (Build.VERSION.SDK_INT >= 26) {
                manager.createNotificationChannel(new NotificationChannel(
                        "weekly", "Rabais du jour", NotificationManager.IMPORTANCE_DEFAULT));
                note = new Notification.Builder(c, "weekly");
            } else {
                note = new Notification.Builder(c);
            }
            note.setSmallIcon(android.R.drawable.ic_popup_reminder)
                    .setContentTitle(prefs(c).getString("title", "Rabais du jour"))
                    .setContentText(prefs(c).getString("text", ""))
                    .setContentIntent(PendingIntent.getActivity(c, 0,
                            new Intent(c, MainActivity.class), PendingIntent.FLAG_IMMUTABLE))
                    .setAutoCancel(true);
            manager.notify(1, note.build());
        }
    }
}
