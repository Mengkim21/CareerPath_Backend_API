# playground/test_whisper.py
import os
import re
import time
from dotenv import load_dotenv
from groq import Groq

# 1. Setup Environment
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("Error: GROQ_API_KEY is missing from .env!")
    exit(1)

client = Groq(api_key=api_key)

# 👉 Ensure your audio clip exists in the playground folder:
AUDIO_FILE_PATH = "playground/sampleVoice/sample_voice_2.m4a"  # Supports .m4a, .mp3, .wav, .webm

# 2. Filler Word Regex Pattern
FILLER_WORDS_PATTERN = re.compile(
    r"\b(um|uh|er|ah|like|you know|basically|actually|literally)\b", 
    re.IGNORECASE
)

def analyze_audio_response(audio_path: str):
    if not os.path.exists(audio_path):
        print(f"Audio file not found at '{audio_path}'")
        print("Please record a 5-second voice clip and place it in the playground/ folder.")
        exit(1)

    print(f"🎙️ Sending '{audio_path}' to Groq Whisper (whisper-large-v3)...")
    
    start_time = time.time()
    
    # 3. Call Groq Whisper API
    with open(audio_path, "rb") as audio_file:
        transcription = client.audio.transcriptions.create(
            model="whisper-large-v3",
            file=audio_file,
            response_format="verbose_json",  # Returns text AND exact audio duration
            language="en",
            prompt="Um, uh, well, let me think... Transcribe all verbal fillers, stutters, and hesitations like um, uh, ah, er, and like verbatim."
        )
        
    latency = round(time.time() - start_time, 2)
    
    transcript_text = transcription.text.strip()
    duration_seconds = float(transcription.duration)

    # 4. Algorithmic Metric: Filler Word Count
    filler_matches = FILLER_WORDS_PATTERN.findall(transcript_text)
    filler_count = len(filler_matches)

    # 5. Algorithmic Metric: Words Per Minute (WPM)
    words = transcript_text.split()
    word_count = len(words)
    
    # Avoid division by zero on very short clips
    if duration_seconds > 0:
        minutes = duration_seconds / 60.0
        wpm = round(word_count / minutes, 1)
    else:
        wpm = 0.0

    return {
        "transcript": transcript_text,
        "duration_seconds": duration_seconds,
        "latency_seconds": latency,
        "word_count": word_count,
        "wpm": wpm,
        "filler_count": filler_count,
        "filler_words_found": filler_matches
    }

if __name__ == "__main__":
    result = analyze_audio_response(AUDIO_FILE_PATH)

    print("\n" + "=" * 60)
    print("🗣️ GROQ WHISPER STT & VOICE METRICS RESULT")
    print("=" * 60)
    print(f"⏱️ Transcription Latency : {result['latency_seconds']} seconds")
    print(f"⏳ Audio Duration        : {result['duration_seconds']} seconds")
    print(f"📝 Raw Transcript        :\n\"{result['transcript']}\"\n")
    print(f"📊 Words Count           : {result['word_count']} words")
    print(f"⚡ Speaking Speed (WPM)  : {result['wpm']} WPM")
    print(f"⚠️ Filler Words Count    : {result['filler_count']} ({result['filler_words_found']})")
    print("=" * 60)

    # Benchmark commentary for your Capstone
    if 120 <= result['wpm'] <= 160:
        print("Pace Assessment: Ideal conversational pace (120 - 160 WPM).")
    elif result['wpm'] < 120:
        print("Pace Assessment: A bit slow / hesitant (< 120 WPM).")
    else:
        print("Pace Assessment: Fast speaking pace (> 160 WPM).")