Custom Sound Overrides for a-as Gamification
=============================================

By default, a-as Gamification plays crisp synthesized Duolingo-inspired tones
with zero audio files required.

To override any rating sound with your own audio file:
1. Drop a .wav, .mp3, .ogg, .m4a, or .flac file into this folder named:
     - again.wav  (or again.mp3 / again.ogg / ...)
     - hard.wav
     - good.wav
     - easy.wav
     - show_answer.wav  (when play_show_answer_sound is enabled)
2. Alternatively, specify filenames or full file paths in Anki under:
     Tools -> Add-ons -> a-as Gamification -> Config -> "custom_sounds"

Files placed inside user_files/ are preserved automatically across Anki add-on updates.
