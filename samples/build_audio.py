from pathlib import Path
from common import (
    ASSETS_DIR,
    generate_ambient_music,
    get_audio_duration,
    mix_voice_and_music,
    synthesize_hindi_voice,
)

SCRIPTS = {
    "01_manim": (
        "सोचो, दस लाख नामों में से एक नाम ढूँढना हो। "
        "नॉर्मल सर्च को दस लाख स्टेप लग सकते हैं। "
        "पर बाइनरी सर्च हर बार लिस्ट आधी कर देता है, "
        "और सिर्फ बीस स्टेप में जवाब मिल जाता है! "
        "यही है एल्गोरिदम का जादू!"
    ),
    "02_motion": (
        "भाई, अभी भी सब कुछ मैनुअली कर रहे हो? "
        "ये तीन शॉर्टकट्स आज से यूज़ करो। "
        "पहला, वॉइस से नोट्स बनाओ। "
        "दूसरा, स्क्रीनशॉट से तुरंत टेक्स्ट कॉपी करो। "
        "तीसरा, एआई से ईमेल सेकंड्स में लिखवाओ। "
        "डेली टेक टिप्स के लिए फॉलो करो!"
    ),
    "03_chart_race": (
        "देखो भाई, दो हज़ार बाईस से दो हज़ार छब्बीस तक "
        "एआई ऐप्स की रेस कितनी तेज़ी से बदली! "
        "शुरुआत में चैट जीपीटी अकेला दौड़ रहा था, "
        "फिर जेमिनी, क्लॉड, और डीपसीक ने गेम ही पलट दिया। "
        "तुम्हारा फेवरेट कौन सा है? कमेंट करो!"
    ),
    "04_kenburns": (
        "क्या तुम्हें पता है, अब तुम्हारा फोन "
        "इंटरनेट के बिना भी स्मार्ट बन चुका है? "
        "नए एआई चिप्स फोटो, ट्रांसलेशन और वॉइस को "
        "सीधे फोन के अंदर ही प्रोसेस करते हैं। "
        "मतलब ज़बरदस्त स्पीड, और प्राइवेसी भी फुल सेफ!"
    ),
    "05_ffmpeg": (
        "ये देखो, ऑटोमेटेड वीडियो एडिटिंग का कमाल! "
        "एक रॉ क्लिप से ऑटो कट, स्मूथ ट्रांज़िशन, "
        "कलर ग्रेडिंग, वॉटरमार्क, और लाइव सबटाइटल्स, "
        "सब कुछ सिर्फ एक कमांड से सेकंड्स में तैयार हो गया!"
    ),
}

def main():
    music_wav = ASSETS_DIR / "ambient_bed.wav"
    print("Generating copyright-free ambient music bed...")
    generate_ambient_music(music_wav, duration=26.0)

    tts_working = None
    for key, text in SCRIPTS.items():
        voice_mp3 = ASSETS_DIR / f"{key}_voice.mp3"
        mixed_m4a = ASSETS_DIR / f"{key}_audio.m4a"
        ok = False
        if voice_mp3.exists() and voice_mp3.stat().st_size > 1000:
            ok = True
            voice = "hi-IN-SwaraNeural" if key in {"02_motion", "04_kenburns"} else "hi-IN-MadhurNeural"
        elif tts_working is not False:
            voice = "hi-IN-SwaraNeural" if key in {"02_motion", "04_kenburns"} else "hi-IN-MadhurNeural"
            ok = synthesize_hindi_voice(text, voice_mp3, voice=voice, rate="+12%")
            if tts_working is None:
                tts_working = ok
        if ok:
            vdur = get_audio_duration(voice_mp3)
            dur = vdur + 0.7
            mix_voice_and_music(voice_mp3, music_wav, mixed_m4a, duration=dur, music_vol=0.16)
            print(f"{key}: VOICE OK ({voice}) voice={vdur:.2f}s -> mix={dur:.2f}s")
        else:
            dur = 12.0
            mix_voice_and_music(None, music_wav, mixed_m4a, duration=dur, music_vol=0.45)
            print(f"{key}: MUSIC ONLY (TTS unavailable) -> mix={dur:.2f}s")


if __name__ == "__main__":
    main()
