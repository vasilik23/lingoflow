# Language rules for web courses

A version 1 course catalogue can optionally include:

```json
{
  "rules": {
    "voice_locale": "it-IT",
    "tokenization": "whitespace",
    "ignore_marks": []
  }
}
```

The example is for a package whose learning language is Italian. The voice
locale must match the learning language, not the interface language. Browser
playback can use the closest available voice in that language, and recorded
audio still takes precedence.

Typed answers are case-insensitive and canonically normalized. The default
tokenization collapses whitespace; `literal` preserves internal whitespace.
Accents count by default. A course can explicitly ignore `acute`, `grave`,
`circumflex` or `diaeresis`. Other marks and letters are never transliterated
by this setting: e.g. Spanish ñ and Polish ł stay distinct. Valid alternative
answers are authored per question, not inferred from global synonyms or from
the interface locale.

Polish typed dictionary practice uses these rules with the existing strict
defaults. Spanish reading uses the same course voice configuration with its
existing es-ES preference. This changes neither the native app nor the
choice-only format of the third-course prototype. Its catalogue can now
validate language rules before typed questions are supported there.
