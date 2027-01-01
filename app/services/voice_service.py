import os
import re
from dotenv import load_dotenv
from groq import Groq
from fastapi import HTTPException, status, UploadFile
from pydantic import BaseModel, Field

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  raise ValueError("Groq api is missing from environmnet!")

client = Groq(api_key=api_key)

# Maximum allowed audio upload (10 MB per turn)
MAX_AUDIO_SIZE_BYTES = 10 * 1024 * 1024

# Allowed audio extensions 
ALLOWED_AUDIO_EXTENSIONS = {".m4a", ".mp3", ".mp4", ".wav", ".webm", ".ogg"}

# Regex pattern for verbal hesitations
FILLER_WORDS_PATTERN = re.compile(
  r"\b(um|uh|er|ah|like|you know|basically|actually|literally)\b",
  re.IGNORECASE
)

# Output data structure for the voice service
class AudioAnalysisResult(BaseModel):
  transcript: str
  duration_seconds: float
  wpm: float
  filler_count: int
  filler_words: list[str] = Field(default_factory=list)

async def process_spoken_audio(file: UploadFile) -> AudioAnalysisResult:
  """
  Validates, transcribes (via Groq Whisper), and extracts fluency metrics from an audio upload.
  All processing is performed directly in memory.
  """
  # Validate file extension
  file_ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
  if file_ext not in ALLOWED_AUDIO_EXTENSIONS:
    raise HTTPException(
      status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
      detail=f"Unsupported audio format '{file_ext}'. Allowed formats: {list(ALLOWED_AUDIO_EXTENSIONS)}"
    )

  # Read bytes into memory
  contents = await file.read()

  # Security checks: Size and empty payload
  if len(contents) > MAX_AUDIO_SIZE_BYTES:
    raise HTTPException(
      status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
      detail="Audio file size exceeds the 10MB limit."
    )

  if len(contents) == 0:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="The uploaded audio file is empty."
    )

  # Stream directly to Groq Whisper in memory
  try:
    # Tuple format: (filename, bytes, content_type) allows in-memory transmission
    audio_payload = (file.filename or "recording.webm", contents, file.content_type or "audio/webm")

    transcription = client.audio.transcriptions.create(
      model="whisper-large-v3",
      file=audio_payload,
      response_format="verbose_json",
      language="en",
      prompt="Um, uh, well, let me think... Transcribe all verbal fillers, stutters, and hesitations like um, uh, ah, er, and like verbatim."
    )

  except Exception as e:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Whisper transcription failed: {str(e)}"
    )

  transcript_text = transcription.text.strip()
  duration_seconds = float(transcription.duration)

  # Algorithmic Metric: Filler word extraction
  filler_matches = FILLER_WORDS_PATTERN.findall(transcript_text)
  filler_count = len(filler_matches)

  # Algorithmic Metric: Words Per Minute (WPM)
  words = transcript_text.split()
  word_count = len(words)

  if duration_seconds > 0:
    minutes = duration_seconds / 60.0
    wpm = round(word_count / minutes, 1)
  else:
    wpm = 0.0

  return AudioAnalysisResult(
    transcript=transcript_text,
    duration_seconds=duration_seconds,
    wpm=wpm,
    filler_count=filler_count,
    filler_words=filler_matches
  )