package vn.hoctiengtrung;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.Comparator;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Android TTS operations stay on the Android main thread. No Python callback is
 * called by the engine. Each dialogue turn starts only after the prior
 * utterance has finished, and a generation token invalidates delayed turns
 * after Stop, Replay, navigation, or shutdown.
 */
public final class SpeechBridge {
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static TextToSpeech engine;
    private static Voice defaultVoice;
    private static List<Voice> voices = new ArrayList<>();
    private static boolean ready, initializing;
    private static Activity activity;
    private static long engineGeneration, playGeneration, serial;
    private static Request active;
    private static String expected;
    private static volatile String catalog = "{\"status\":\"idle\",\"voices\":[]}";

    private static final class Request {
        final String[] lines;
        final int startRole, gap;
        final float rate;
        final String requestedA, requestedB;
        final boolean dialogue;
        Voice a, b;
        int index;
        boolean differentiatedPitch, warnedFallback;
        Request(String[] lines, boolean dialogue, int role, float rate, int gap, String a, String b) {
            this.lines = lines;
            this.dialogue = dialogue;
            this.startRole = role == 1 ? 1 : 0;
            this.rate = Float.isNaN(rate) ? 1.0f : Math.max(.5f, Math.min(1.5f,rate));
            this.gap = Math.max(0, Math.min(2500,gap));
            this.requestedA = a == null ? "" : a;
            this.requestedB = b == null ? "" : b;
        }
    }

    private SpeechBridge() {}

    private static void toast(String message) {
        if (activity != null) Toast.makeText(activity.getApplicationContext(),message,Toast.LENGTH_LONG).show();
    }

    public static String getVoiceCatalog() { return catalog; }

    public static void prepare(final Activity caller) {
        if (caller == null) return;
        catalog = "{\"status\":\"loading\",\"voices\":[]}";
        caller.runOnUiThread(() -> {
            activity = caller;
            try {
                if (ready) {refreshVoices();publishCatalog("ready");}
                else if (!initializing) initialize();
            } catch (Throwable error) {
                android.util.Log.e("ChineseSpeech","Voice catalog refresh failed",error);
                publishCatalog("error");
            }
        });
    }

    public static void play(final Activity caller, final String text) {
        playAtRate(caller,text,1.0f);
    }

    public static void playAtRate(final Activity caller, final String text, final float rate) {
        if (caller == null || text == null || text.trim().isEmpty()) return;
        submit(caller,new Request(new String[]{text},false,0,rate,0,"",""));
    }

    /** JSON array avoids PyJNIus array conversion ambiguity. */
    public static void playDialogue(final Activity caller, final String linesJson, final int startRole,
                                    final float rate, final int gapMs, final String voiceA, final String voiceB) {
        if (caller == null || linesJson == null) return;
        try {
            JSONArray array = new JSONArray(linesJson);
            if (array.length() == 0 || array.length() > 200) return;
            String[] lines = new String[array.length()];
            for (int i=0;i<array.length();i++) {
                lines[i] = array.getString(i);
                if (lines[i].trim().isEmpty()) return;
            }
            submit(caller,new Request(lines,true,startRole,rate,gapMs,voiceA,voiceB));
        } catch (Exception error) {
            android.util.Log.e("ChineseSpeech","Invalid dialogue",error);
        }
    }

    private static void submit(Activity caller, Request request) {
        caller.runOnUiThread(() -> {
            activity = caller;
            try {
                cancelPlayback();
                active = request;
                if (ready && engine != null) startActive();
                else if (!initializing) initialize();
            } catch (Throwable error) {
                android.util.Log.e("ChineseSpeech","TTS play failed",error);
                failEngine("Không thể phát âm. Hãy kiểm tra dịch vụ TTS tiếng Trung.");
            }
        });
    }

    private static void initialize() {
        initializing = true;
        publishCatalog("loading");
        final long current = ++engineGeneration;
        final Activity owner = activity;
        try {
            engine = new TextToSpeech(owner.getApplicationContext(), status -> MAIN.post(() -> {
                if (current != engineGeneration) return;
                initializing = false;
                try {
                    if (status != TextToSpeech.SUCCESS || engine == null) {
                        failEngine("Không khởi tạo được giọng đọc. Hãy kiểm tra cài đặt TTS.");
                        return;
                    }
                    int result = engine.setLanguage(Locale.SIMPLIFIED_CHINESE);
                    if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED) {
                        failEngine("Cần cài đặt giọng tiếng Trung trong mục Chuyển văn bản thành giọng nói.");
                        return;
                    }
                    defaultVoice = engine.getVoice();
                    refreshVoices();
                    int listenerResult = engine.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                        @Override public void onStart(String utteranceId) {}
                        @Override public void onDone(String utteranceId) { MAIN.post(() -> finished(current,utteranceId,false)); }
                        @Override public void onError(String utteranceId) { MAIN.post(() -> finished(current,utteranceId,true)); }
                    });
                    if (listenerResult != TextToSpeech.SUCCESS) {
                        failEngine("Dịch vụ TTS không hỗ trợ theo dõi lượt đọc.");
                        return;
                    }
                    ready = true;
                    publishCatalog("ready");
                    if (active != null) startActive();
                } catch (Throwable error) {
                    android.util.Log.e("ChineseSpeech","TTS initialization failed",error);
                    failEngine("Chưa thể phát âm tiếng Trung trên thiết bị này.");
                }
            }));
        } catch (Throwable error) {
            android.util.Log.e("ChineseSpeech","TTS constructor failed",error);
            failEngine("Không khởi động được dịch vụ giọng đọc.");
        }
    }

    private static boolean mandarin(Voice voice) {
        if (voice == null || voice.getLocale() == null) return false;
        Locale locale = voice.getLocale();
        String language = locale.getLanguage();
        // zh-HK/MO engines may provide Cantonese rather than Mandarin.
        return ("zh".equalsIgnoreCase(language) || "cmn".equalsIgnoreCase(language))
            && !"HK".equalsIgnoreCase(locale.getCountry()) && !"MO".equalsIgnoreCase(locale.getCountry());
    }

    private static void refreshVoices() {
        voices = new ArrayList<>();
        Set<Voice> all = engine.getVoices();
        if (all != null) for (Voice voice : all) if (mandarin(voice)
            && (voice.getFeatures() == null || !voice.getFeatures().contains("notInstalled"))) voices.add(voice);
        if (defaultVoice != null && mandarin(defaultVoice) && !voices.contains(defaultVoice)) voices.add(defaultVoice);
        // Offline first; mainland Mandarin preferred; quality descending, stable name order.
        voices.sort(Comparator.comparing(Voice::isNetworkConnectionRequired)
            .thenComparing(v -> !"CN".equals(v.getLocale().getCountry()))
            .thenComparing(Comparator.comparingInt(Voice::getQuality).reversed())
            .thenComparing(Voice::getName));
    }

    private static void publishCatalog(String status) {
        try {
            JSONArray list = new JSONArray();
            if ("ready".equals(status)) for (Voice voice : voices) {
                JSONObject item = new JSONObject();
                item.put("name",voice.getName());
                item.put("locale",voice.getLocale().toLanguageTag());
                item.put("network",voice.isNetworkConnectionRequired());
                list.put(item);
            }
            JSONObject result = new JSONObject();
            result.put("status",status);
            result.put("voices",list);
            catalog = result.toString();
        } catch (Exception error) {
            catalog = "{\"status\":\"error\",\"voices\":[]}";
        }
    }

    private static Voice named(String name) {
        if (name == null || name.isEmpty()) return null;
        for (Voice voice:voices) if (name.equals(voice.getName())) return voice;
        return null;
    }

    private static Voice bestOther(Voice other) {
        for (Voice voice:voices) if (other == null || !voice.getName().equals(other.getName())) return voice;
        return other != null ? other : defaultVoice;
    }

    /** Voice has no standard gender property. Only honor explicit name hints,
        otherwise use different available voices, with manual preview/selection. */
    private static Voice hinted(boolean female, Voice exclude) {
        for (Voice voice:voices) {
            if (exclude != null && voice.getName().equals(exclude.getName())) continue;
            String name = voice.getName().toLowerCase(Locale.ROOT);
            String regex = female ? ".*(^|[^a-z])(female|woman)([^a-z]|$).*" : ".*(^|[^a-z])(male|man)([^a-z]|$).*";
            if (name.matches(regex)) return voice;
        }
        return null;
    }

    private static boolean same(Voice a, Voice b) {
        return a == null || b == null || a.getName().equals(b.getName());
    }

    private static void configure(Request request) {
        request.a = named(request.requestedA);
        request.b = named(request.requestedB);
        boolean missing = (!request.requestedA.isEmpty() && request.a == null)
                       || (!request.requestedB.isEmpty() && request.b == null);
        if (request.a == null) {
            request.a = hinted(false,request.b);
            if (request.a == null) request.a = bestOther(request.b);
        }
        if (request.b == null) {
            request.b = hinted(true,request.a);
            if (request.b == null) request.b = bestOther(request.a);
        }
        request.differentiatedPitch = same(request.a,request.b);
        if (missing) toast("Giọng đã lưu không có trên máy. Đang dùng lựa chọn tự động.");
        if (request.differentiatedPitch) toast("Chỉ có một giọng hoặc A/B trùng nhau: dùng cao độ khác nhau, không phải hai giới tính thật.");
    }

    private static void startActive() {
        if (!ready || engine == null || active == null) return;
        if (active.dialogue) configure(active);
        speakCurrent(playGeneration);
    }

    private static void speakCurrent(long token) {
        if (!ready || engine == null || active == null || token != playGeneration) return;
        Request request=active;
        if (request.index >= request.lines.length) { active=null; expected=null; return; }
        try {
            int role=(request.startRole+request.index)%2;
            Voice desired = request.dialogue ? (role==0 ? request.a : request.b) : defaultVoice;
            boolean fallback = false;
            if (desired != null) {
                if (engine.setVoice(desired) != TextToSpeech.SUCCESS) fallback=true;
            } else fallback=true;
            if (fallback) {
                int result=engine.setLanguage(Locale.SIMPLIFIED_CHINESE);
                if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED) {
                    abort("Không có giọng tiếng Trung khả dụng.");
                    return;
                }
                if (request.dialogue && !request.warnedFallback) {
                    request.warnedFallback=true;
                    request.differentiatedPitch=true;
                    toast("Giọng đã chọn không phát được; dùng giọng mặc định.");
                }
            }
            engine.setSpeechRate(request.rate);
            engine.setPitch(request.dialogue && request.differentiatedPitch ? (role==0 ? .91f : 1.09f) : 1.0f);
            expected="xz-"+token+"-"+(++serial);
            int result=engine.speak(request.lines[request.index],TextToSpeech.QUEUE_FLUSH,new Bundle(),expected);
            if (result == TextToSpeech.ERROR) abort("Không đọc được câu này. Hãy thử giọng khác hoặc kiểm tra kết nối.");
        } catch (Throwable error) {
            android.util.Log.e("ChineseSpeech","TTS utterance failed",error);
            abort("Không thể phát câu tiếng Trung.");
        }
    }

    private static void finished(long engineToken, String id, boolean error) {
        if (engineToken != engineGeneration || active == null || expected == null || !expected.equals(id)) return;
        expected=null;
        if (error) {
            abort("Giọng đọc gặp lỗi. Hãy thử giọng khác hoặc tải giọng về máy.");
            return;
        }
        active.index++;
        if (active.index >= active.lines.length) {active=null;return;}
        final long token=playGeneration;
        MAIN.postDelayed(() -> speakCurrent(token),active.gap);
    }

    private static void cancelPlayback() {
        playGeneration++;
        active=null;
        expected=null;
        try {if (engine != null) engine.stop();}
        catch (Throwable error) {android.util.Log.w("ChineseSpeech","TTS stop failed",error);}
    }

    private static void abort(String message) {
        cancelPlayback();
        toast(message);
    }

    private static void failEngine(String message) {
        toast(message);
        reset();
        publishCatalog("error");
    }

    public static void stop(final Activity caller) {
        if (caller != null) caller.runOnUiThread(SpeechBridge::cancelPlayback);
    }

    public static void shutdown(final Activity caller) {
        if (caller != null) caller.runOnUiThread(() -> {reset();publishCatalog("idle");activity=null;});
    }

    private static void reset() {
        engineGeneration++;
        cancelPlayback();
        ready=false;
        initializing=false;
        defaultVoice=null;
        voices=new ArrayList<>();
        if (engine != null) {
            try {engine.shutdown();}
            catch (Throwable error) {android.util.Log.w("ChineseSpeech","TTS shutdown failed",error);}
            engine=null;
        }
    }
}
