package io.github.rahiqueali.neuralos;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.net.Uri;
import android.webkit.*;
import java.io.IOException;

public final class MainActivity extends Activity {
    private WebView web;
    private static final String HOST = "appassets.androidplatform.net";

    private static final String ONLINE = "neuralos-rahique.onrender.com";
    private static final String POCKET = "https://" + HOST + "/index.html";
    private ValueCallback<Uri[]> picker;
    private boolean multiple;

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != 42 || picker == null) return;
        ValueCallback<Uri[]> callback = picker;
        picker = null;
        if (result != RESULT_OK || data == null) {
            callback.onReceiveValue(null);
            return;
        }
        android.content.ClipData clip = data.getClipData();
        int count = clip == null ? 1 : clip.getItemCount();
        if (count < 1 || count > (multiple ? 4 : 1)) {
            android.widget.Toast.makeText(this, multiple ? "Choose up to four files." : "Choose one file.",
                android.widget.Toast.LENGTH_SHORT).show();
            callback.onReceiveValue(null);
            return;
        }
        Uri[] selected = new Uri[count];
        for (int i = 0; i < count; i++) {
            Uri uri = clip == null ? data.getData() : clip.getItemAt(i).getUri();
            if (uri == null || !"content".equals(uri.getScheme())) {
                callback.onReceiveValue(null);
                return;
            }
            selected[i] = uri;
        }
        callback.onReceiveValue(selected);
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xff0c0c16);
        android.widget.FrameLayout frame = new android.widget.FrameLayout(this);
        frame.addView(web);
        setContentView(frame);
        frame.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setUserAgentString(settings.getUserAgentString() + " NeuralOSAndroid/0.10.1");
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (picker != null) return false;
                multiple = params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE;
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, multiple).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*").putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"text/*", "application/json"});
                try {
                    startActivityForResult(intent, 42);
                    picker = callback;
                    return true;
                } catch (android.content.ActivityNotFoundException ignored) { return false; }
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                Uri uri = req.getUrl();
                if (!HOST.equals(uri.getHost())) return null;
                String file = uri.getLastPathSegment();
                String type;
                if ("index.html".equals(file)) type = "text/html";
                else if ("style.css".equals(file)) type = "text/css";
                else if ("app.js".equals(file)) type = "application/javascript";
                else return new WebResourceResponse("text/plain","UTF-8",null);
                try {
                    return new WebResourceResponse(type,"UTF-8",getAssets().open(file));
                } catch (IOException e) {
                    return new WebResourceResponse("text/plain","UTF-8",null);
                }
            }
            private void fallback(WebResourceRequest req) {
                if (req.isForMainFrame() && ONLINE.equals(req.getUrl().getHost()))
                    web.post(() -> web.loadUrl(POCKET));
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError error) {
                fallback(req);
            }
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest req, WebResourceResponse response) {
                if (response.getStatusCode() >= 500) fallback(req);
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri uri = req.getUrl();
                if (!"https".equals(uri.getScheme())) return true;
                if (HOST.equals(uri.getAuthority()) || ONLINE.equals(uri.getAuthority())) return false;
                if (req.isForMainFrame() && req.hasGesture()) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
                    catch (android.content.ActivityNotFoundException ignored) {}
                }
                return true;
            }
        });
        web.loadUrl("https://" + ONLINE + "/");
    }

    @Override protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}
