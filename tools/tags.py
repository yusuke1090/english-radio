#!/usr/bin/env python3
"""できた曲に何の音が入っているかを、AudioSet で学習した音の分類モデル（AST）で調べる。
ACE-Step の Python で動かす（transformers と torchaudio がある）。

  tools/tags.sh                 全部の曲
  tools/tags.sh celtic lyre     この曲だけ

1曲ごとに「電子音らしさ」（Synthesizer・Electronic music・Drum machine などの合計）と、
多く聞こえた音の上位を出す。電子音らしさが高い曲は作り直す。
"""
import sys

import numpy as np
import soundfile as sf
import torch
import torchaudio
from transformers import ASTFeatureExtractor, ASTForAudioClassification

import light
import songs

MODEL = "MIT/ast-finetuned-audioset-10-10-0.4593"
ELECTRONIC = ["Synthesizer", "Electronic music", "Drum machine", "Techno", "Electronic dance music", "House music",
              "Dubstep", "Trance music", "Electronica", "Drum and bass", "Electro", "Video game music", "Sampler",
              "Hip hop music", "Dance music"]
SKIP = {"Music", "Musical instrument"}


def load(path, sr=16000):
    y, r = sf.read(str(path), dtype="float32", always_2d=True)
    y = torch.from_numpy(y.mean(1))
    return torchaudio.functional.resample(y, r, sr).numpy()


def main():
    light.ensure()  # 優先度を下げ、メモリを5GBまでにして動かし直す（VS Code が落ちないように）
    names = sys.argv[1:] or [n for n in songs.all_files() if songs.path(n).exists()]
    fe = ASTFeatureExtractor.from_pretrained(MODEL)
    model = ASTForAudioClassification.from_pretrained(MODEL).to("cuda").eval()
    labels = model.config.id2label
    elec_ids = [i for i, l in labels.items() if l in ELECTRONIC]
    for name in names:
        y = load(songs.path(name))
        chunks = [y[i: i + 160000] for i in range(0, max(1, len(y) - 80000), 160000)]  # 10秒ずつ
        feats = fe(chunks, sampling_rate=16000, return_tensors="pt")
        with torch.no_grad():
            p = torch.sigmoid(model(**{k: v.to("cuda") for k, v in feats.items()}).logits).mean(0).cpu().numpy()
        elec = float(sum(p[i] for i in elec_ids))
        top = [f"{labels[i]} {p[i]:.2f}" for i in np.argsort(-p) if labels[i] not in SKIP][:6]
        voice = sum(float(p[i]) for i, l in labels.items() if l in ("Speech", "Singing", "Male singing", "Female singing", "Choir", "Chant", "Rapping", "Narration, monologue", "Child speech, kid speaking"))
        why = [f"{labels[i]} {p[i]:.2f}" for i in sorted(elec_ids, key=lambda i: -p[i]) if p[i] >= 0.03]
        print(f"{name:24} 電子音{elec:5.2f} 声{voice:5.2f} | " + ", ".join(top) + (f"  ← {', '.join(why)}" if why else ""), flush=True)


if __name__ == "__main__":
    main()
