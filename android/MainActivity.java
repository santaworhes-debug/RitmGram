package chat.ritmgram.android;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.util.Locale;

public final class MainActivity extends Activity {
    private static final String HOST = "ritmgram.144-31-203-153.sslip.io";
    private static final String HOME = "https://" + HOST + "/";
    private WebView web;
    private FrameLayout root;
    private LinearLayout offline;
    private ProgressBar progress;
    private ValueCallback<Uri[]> pending;
    private boolean trusted(Uri uri) {
        return "https".equals(uri.getScheme()) && HOST.equalsIgnoreCase(uri.getHost())
                && (uri.getPort()==-1 || uri.getPort()==443) && uri.getUserInfo()==null;
    }
    private void openOutside(Uri uri) {
        if (!"https".equals(uri.getScheme()) && !"http".equals(uri.getScheme())) return;
        try { startActivity(new Intent(Intent.ACTION_VIEW,uri)); }
        catch(ActivityNotFoundException e) { Toast.makeText(this,"Нет браузера",Toast.LENGTH_SHORT).show(); }
    }
    private void load() {
        offline.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(HOME);
    }
    private void failed() {
        progress.setVisibility(View.GONE);
        web.setVisibility(View.GONE);
        offline.setVisibility(View.VISIBLE);
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.WHITE);
        root.setFitsSystemWindows(true);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);
        getWindow().setStatusBarColor(Color.WHITE);
        setContentView(root);
        web = new WebView(this);
        root.addView(web, -1, -1);
        progress = new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        root.addView(progress,-1,12);
        offline = new LinearLayout(this);
        offline.setGravity(Gravity.CENTER);
        offline.setOrientation(LinearLayout.VERTICAL);
        TextView title = new TextView(this);
        title.setText("RitmGram");
        title.setTextSize(30);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextColor(Color.rgb(38,128,232));
        offline.addView(title);
        TextView info = new TextView(this);
        info.setText("Нет соединения с сервером.\nПроверьте интернет и попробуйте ещё раз.");
        info.setTextSize(16);
        info.setGravity(Gravity.CENTER);
        info.setPadding(35,42,35,42);
        offline.addView(info);
        Button retry = new Button(this);
        retry.setText("Повторить");
        retry.setOnClickListener(v -> load());
        offline.addView(retry);
        root.addView(offline,-1,-1);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest request) {
                Uri uri=request.getUrl();
                if (trusted(uri)) return false;
                if (request.isForMainFrame() && request.hasGesture()) openOutside(uri);
                return true;
            }
            @Override public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e) {
                if(r.isForMainFrame()) failed();
            }
            @Override public void onReceivedHttpError(WebView w,WebResourceRequest r,WebResourceResponse e) {
                if(r.isForMainFrame()) failed();
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public void onProgressChanged(WebView w,int percent) {
                progress.setProgress(percent);
                progress.setVisibility(percent<100 && w.isShown()?View.VISIBLE:View.GONE);
            }
            @Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams params) {
                if (pending!=null) pending.onReceiveValue(null);
                pending=cb;
                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.setType("*/*");
                i.addCategory(Intent.CATEGORY_OPENABLE);
                try { startActivityForResult(i,42); }
                catch(ActivityNotFoundException ex){pending=null;cb.onReceiveValue(null);}
                return true;
            }
        });
        web.setDownloadListener((url,ua,disposition,mime,size)->{
            Uri uri=Uri.parse(url);
            if(!trusted(uri) || !uri.getPath().startsWith("/api/file/"))return;
            if(Build.VERSION.SDK_INT<29) {
                Toast.makeText(this,"Сохранение файлов доступно с Android 10",Toast.LENGTH_LONG).show();
                return;
            }
            String name=URLUtil.guessFileName(url,disposition,mime).replaceAll("[^a-zA-Z0-9а-яА-ЯёЁ._ -]","_");
            DownloadManager.Request req=new DownloadManager.Request(uri);
            String cookies=CookieManager.getInstance().getCookie(url);
            if(cookies!=null) req.addRequestHeader("Cookie",cookies);
            req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS,System.currentTimeMillis()+"-"+name);
            try { getSystemService(DownloadManager.class).enqueue(req); }
            catch(RuntimeException e) {Toast.makeText(this,"Не удалось скачать файл",Toast.LENGTH_SHORT).show();}
        });
        load();
    }
    @Override protected void onActivityResult(int requestCode,int resultCode,Intent data) {
        super.onActivityResult(requestCode,resultCode,data);
        if(requestCode==42 && pending!=null){
            Uri uri=resultCode==RESULT_OK && data!=null ? data.getData() : null;
            pending.onReceiveValue(uri!=null && "content".equals(uri.getScheme())?new Uri[]{uri}:null);
            pending=null;
        }
    }
    @Override public void onBackPressed(){
        if(web.canGoBack())web.goBack();else super.onBackPressed();
    }
    @Override protected void onPause(){CookieManager.getInstance().flush();super.onPause();}
    @Override protected void onDestroy(){
        if(pending!=null)pending.onReceiveValue(null);
        root.removeView(web);web.destroy();super.onDestroy();
    }
}
