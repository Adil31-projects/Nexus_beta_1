"""Audio normalization helpers."""
def pcm16_bytes(audio):
    if isinstance(audio, bytes): return audio
    return bytes(audio)
