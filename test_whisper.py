import whisper

print("Loading model...")
model = whisper.load_model("base")

print("Transcribing...")
result = model.transcribe(r"C:\Users\kondu\Downloads\WhatsApp Audio 2026-04-17 at 1.41.55 PM.wav")

print("\nTRANSCRIPT:")
print(result["text"])