import pymupdf
from fastapi import HTTPException, UploadFile, status

# File size maximun 5 MB
MAX_SIZE_FILE = 5 * 1024 * 1024

async def extract_text_from_upload(file: UploadFile) -> str:
  """
  Safely validates an upload PDF and extract its text directly in memory
  """
  # Validate file extraction
  if not file.filename.lower().endswith(".pdf"):
    raise HTTPException(
      status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
      detail="Invalid file format. Only PDF files are supported."
    )

  # Read file bytes into memory
  contents = await file.read()

  # Security: check file size
  if len(contents) > MAX_SIZE_FILE:
    raise HTTPException(
      status_code=status.HTTP_413_CONTENT_TOO_LARGE,
      detail="File size exceeds the 5MB limit."
    )

  if (contents) == 0:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="The upload PDF file is empty."
    )

  # Extract text in RAM using pymupdf stream
  try:
    full_text = ""
    with pymupdf.open(stream=contents, filetype="pdf") as doc:
      if len(doc) == 0:
        raise HTTPException(
          status_code=status.HTTP_400_BAD_REQUEST,
          detail="PDF contains no pages."
        )

      for page in doc:
        full_text += page.get_text() + "\n"
    
    extract_text = full_text.strip()

    if len(extract_text) < 30:
      raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Unable to extract readable text."
      )

    return extract_text
  
  except pymupdf.FileDataError:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="Corrupted PDF file. Could not parse document."
    )