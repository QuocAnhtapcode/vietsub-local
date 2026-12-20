"""Drop what speech models make up: loops, phrases from their training, spelled-out noises."""

import re

SURE = -0.5  # Average log probability of clearly heard speech.
DOUBT = -1.5  # Anything below this is a guess, not a transcript.
# Whisper invents these on noise. They come from the videos it was trained on.
INVENTED = re.compile(
    r"ご視聴|視聴ありがとう|チャンネル登録|字幕|私はあなたを愛しています"
    r"|ご覧(いただ|頂)き|感想をお聞かせ|エンディング】"
)
# Real lines at times, but a common invention when nothing else is heard.
SUSPECT = re.compile(
    r"(おやすみ(なさい)?|お疲れ様(でした)?|ありがとうございました|おわり|エンディング)+"
)
REPLY = re.compile(r"(はい|うん|ええ?|えっ|へ[えぇー]|いい)+[ねよ]?")
# Eating, drinking and similar sounds spelled out as words. They are not speech to translate.
SOUND = re.compile(
    r"[ちぢじ][ゅゎゥ]|ぢ|ち(?=[っゎゥ]|$)|れ[ろる]|れりゅ|ぺろ|も[ぐご]|[ごこ](く|きゅ)|[あんは]む"
    r"|くちゅ|ぴちゃ|っぷ|[ぱぷぽる](?=[ぱぷぽるっぅぁぉんー]|$)"
)
VOICED = set("あぁアァうぅウゥえぇエェおぉオォんンっッはハひヒふフへヘほホいぃイィやゃぁーー〜~")
# The same for English. Whisper was trained on captioned videos, and it shows on noise.
INVENTED_EN = re.compile(
    r"thank(s| you)( all)?( so| very)?( much)? for watching|(like and|please|to) subscribe"
    r"|(subtitles|captions|transcription|translation|captioning) (made |provided )?by|amara\.org|www\.|©",
    re.IGNORECASE,
)
SUSPECT_EN = re.compile(r"(thank you|thanks|bye|you|the end)( (thank you|thanks|bye|you))*")
VOICE_EN = re.compile(r"a+h+|o+h+|o+w+|m+|h+m+|u+h+|u+m+|u+g+h+|h+u+h+|(ha)+h?|(he)+h?|e+h+|a+w+")


def bare(text):
    return re.sub(r"[^\w〜~]", "", text)


def spaced(text):
    """Lower-case words with one space between them, for languages that have spaces."""
    return " ".join(re.findall(r"[\w']+", text.lower()))


def looping(text, language="ja"):
    if language == "en":
        # People do say "no, no, no, no". Six times in a row is the model.
        return re.search(
            r"\b(\w[\w']*(?: [\w']+){0,7}?)(?: \1){5,}\b|(\w{1,4}?)\2{6,}", spaced(text)
        )
    return re.search(r"(.{1,6}?)\1{4,}", bare(text)) is not None


def sounds_only(text):
    plain = bare(text)
    return SOUND.search(plain) is not None and set(SOUND.sub("", plain)) <= VOICED


def without_sounds(text):
    """Take such sounds out of a line that also has words."""
    parts = re.findall(r"[^、…。!?！？\s]+[、…。!?！？\s]*", text)
    if not any(sounds_only(part) for part in parts):
        return text
    return "".join(part for part in parts if not sounds_only(part)).strip(" 、")


def worth_keeping(text, conf, language="ja"):
    """Drop loops, invented phrases and wordless voices. Doubtful speech stays, for review."""
    if language == "en":
        plain = spaced(text)
        if conf < DOUBT or not re.search("[a-z]", plain) or looping(text, language):
            return False
        if INVENTED_EN.search(text) or re.fullmatch(r"\s*([\[(*]).*[\])*]\s*", text):
            return False  # Captions of sounds, such as [Music], are not speech.
        if SUSPECT_EN.fullmatch(plain):
            return conf > SURE
        words = plain.split()
        wordless = all(VOICE_EN.fullmatch(w) for w in words)
        return not wordless or (len(words) <= 2 and conf > -0.8)
    plain = bare(text)
    if not plain or conf < DOUBT or looping(text) or INVENTED.search(text) or sounds_only(text):
        return False
    if SUSPECT.fullmatch(plain):
        return conf > SURE
    if set(plain) <= VOICED:
        return REPLY.fullmatch(plain) is not None and conf > -0.8
    return re.search(r"[\u3040-\u30ff\u3400-\u9fff]", plain) is not None


def tidy(rows, language="ja"):
    """Clean the finished [start, end, text, conf] lines of a whole film.

    Noise makes models repeat one line, or answer "yes" to nobody. Neither shows in a
    single line, so look at its neighbours.
    """
    if language == "ja":
        rows = [[a, b, without_sounds(text), conf] for a, b, text, conf in rows]
    plain, suspect, reply = (
        (spaced, SUSPECT_EN, SUSPECT_EN) if language == "en" else (bare, SUSPECT, REPLY)
    )
    rows = [row for row in rows if worth_keeping(row[2], row[3], language)]
    kept = []
    at = 0
    while at < len(rows):
        end = at + 1
        while (
            end < len(rows)
            and plain(rows[end][2]) == plain(rows[at][2])
            and rows[end][0] - rows[end - 1][1] < 10
        ):
            end += 1
        run = rows[at:end]
        if len(run) < 4:
            kept += run
        elif not suspect.fullmatch(plain(run[0][2])):
            kept.append([*run[0][:3], min(run[0][3], -1.01)])  # Keep one, marked doubtful.
        at = end
    said = [row for row in kept if not reply.fullmatch(plain(row[2]))]
    return [
        row
        for row in kept
        if not reply.fullmatch(plain(row[2]))
        or any(a - 4 < row[1] and row[0] < b + 4 for a, b, *_ in said)
    ]
