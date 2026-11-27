# English Radio

通勤の車で聞く英語のラジオ（ポッドキャスト）。毎回ちがう形（3話つづきの物語・TED ふうの話・Vlog・お笑い・DJ の音楽番組・クイズ・電話相談など）で、話す人も毎回ちがう。声はアメリカ英語とイギリス英語だけ。話題は歴史やうんちく（タンザニアの歴史・地図・楽器・星・紅茶など）。

曲はギター・ピアノ・ベース・ドラム・歌などの生楽器の音で、このPCの GPU で動く作曲モデル ACE-Step 1.5（sft 版。turbo 版は電子音になりやすかった）で作る（tools/songs.py。歌詞も自作）。効果音と環境音は numpy で作る（tools/music.py）。

- 聞く: https://yusuke1090.github.io/english-radio/ の「Podcast アプリで登録」。うまく開かないときは、Podcast アプリの「ライブラリ」→「…」→「URLで番組をフォロー」に `https://yusuke1090.github.io/english-radio/feed.xml`
- 1回は20〜25分くらい（DJ の回は30分）。最後に、その回の話し手がその回の単語（単語・日本語の意味・番組の中の文）を読む

## 回を足す

1. `episodes/NNN.txt` を書く（形は下）。`.venv/bin/python tools/check.py NNN` で語数（3,000語くらいで25分）と単語の数（18〜25）を見る
2. `.venv/bin/python tools/build.py` で、読み上げ（edge-tts）と曲を混ぜて mp3 を作り、Release `audio` に上げ、`episodes.json` と `feed.xml` を書き直す（`--only N --local` は1回分だけ試しに作る）
3. コミットしてプッシュする（Actions が Release の mp3 と一緒に Pages に出す。Release の URL のままだと iPhone でその場で再生できない）

最初の準備: `python3 -m venv .venv && .venv/bin/pip install edge-tts imageio-ffmpeg mutagen numpy scipy`

重い処理（build.py・songs.py・tags.py）は、tools/light.py で自分を動かし直し、優先度を最低にしてメモリを5GBまでにする（メモリ15GBのこの PC で VS Code が落ちたため）。

曲の準備: ACE-Step 1.5 を `~/.local/share/ace-step-1.5` に入れて（`git clone https://github.com/ace-step/ACE-Step-1.5` → `uv sync`）、`~/.local/share/ace-step-1.5/.venv/bin/python tools/songs.py` でまだない曲を `audio/songs/` に作る（曲を作り直すときは名前をつける）。`~/.local/share/ace-step-1.5/.venv/bin/python tools/tags.py` で、できた曲に何の音が聞こえるか（AudioSet の分類モデル AST）と「電子音らしさ」を出す。0.10 を超える曲や曲調がずれた曲は、説明を具体的にして作り直す（説明に「no synthesizers」のような打ち消しを書くと逆に電子音になる）。歌のある曲は歌なし版（`-inst`）も作り、声の後ろではそちらを使う

## 台本の形

```
title: Duchess Is Missing (1/3)
date: 2026-11-01
description: 説明
voice: ELLIE = en-GB-MaisieNeural
voice: WALTER = en-IE-ConnorNeural -12% -10Hz

# 見出し（音は鳴らない。ページの区切り）
[music mapmaker 16]       曲を頭から16秒（名前は tools/songs.py の SONGS）
[bgm village-folk]        声の後ろで小さく流す（声のない所では大きくなる。歌のある曲は歌なし版）。[bgm off] で止める
[amb rain]                環境音（rain fire waves wind night birds typing sizzle boil）。[amb off]
[sfx knock]               効果音（knock applause thunder ring ringtone buzz doorbell whistle slam steps car beep tick swoosh static ...）。最後に & をつけると次と重ねる
[pause 1.5]
ELLIE: 1行が1つの発話。[[symptoms|symptom]] のように単語帳の言葉を囲む。
ELLIE (whisper): 気分をつけると速さ・高さ・大きさが変わる（excited sad whisper angry shout tired dry calm warm など。tools/build.py の MOODS）
```

- 最初の `voice:` がその回の話し手（最後の単語の振り返りを読む）。声は `.venv/bin/edge-tts --list-voices`。後ろの `-12% -10Hz` で速さと高さを変える
- 曲: tools/songs.py の SONGS に、名前・楽器と曲調の説明・テンポ・長さ・歌詞を書く。新しい曲を足したら tools/songs.py を ACE-Step の Python で動かす
- `wordsbgm:` で単語のふり返りの曲、`outro:` で終わりの曲を決められる
- `[[語]]`・`[[文の中の形|単語帳の形]]` は `~/apps/textbooks/books/ielts/words` にある言葉だけ使える。`tools/mark.py N --dry` で候補を探せる（意味がずれるものは `--skip=語,語` で外す）
- 大文字だけの強調（CUP など）は読み上げで1文字ずつ読まれることがあるので書かない
