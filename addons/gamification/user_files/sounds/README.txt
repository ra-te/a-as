Custom Sound Overrides for Gamification
=======================================

By default, Gamification plays crisp synthesized Duolingo-inspired tones
with zero audio files required.

To override any rating sound with your own audio file:
1. Drop a .wav, .mp3, .ogg, .m4a, or .flac file into this folder named:
     - again.wav  (or again.mp3 / again.ogg / ...)
     - hard.wav
     - good.wav
     - easy.wav
     - show_answer.wav  (when play_show_answer_sound is enabled)
     - deck_complete.wav  (when finishing a deck)
2. Alternatively, specify filenames or full file paths in Anki under:
     Tools -> Add-ons -> Gamification -> Config -> "custom_sounds"

Files placed inside user_files/ are preserved automatically across Anki add-on updates.
