"""Free Indian neural Text-to-Speech helper using edge-tts."""

import edge_tts

VOICE_MAP = {
    "en": "en-IN-NeerjaNeural",
    "te": "te-IN-ShrutiNeural",
    "hi": "hi-IN-SwaraNeural",
}


async def synthesize_speech_mp3(text_content: str, lang: str = "en") -> bytes:
    voice = VOICE_MAP.get(lang.lower(), VOICE_MAP["en"])
    communicator = edge_tts.Communicate(text=text_content, voice=voice)
    chunks = bytearray()
    async for event in communicator.stream():
        if event["type"] == "audio":
            chunks.extend(event["data"])
    return bytes(chunks)
