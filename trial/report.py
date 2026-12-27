"""What the trial gives its reader: python trial/report.py measures|sounds|page|tables <instrument>...

measures: the notes kept aside, played by each method, measured (results/measures-<instrument>.json);
sounds:   some of them as WAV files, and a phrase on notes that no method heard;
page:     results/index.html, the sounds and the tables together;
tables:   the tables of docs/Trial.fr.md, and how far apart the seeds and the notes are.
The networks chosen on the validation notes are named in chosen.json."""
from __future__ import annotations

import html
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import torch

from classic import classic_model, render_classic
from common import CACHE, HERE, INSTRUMENTS, RATE, RESULTS, load_notes
from cynam.dense import multiplications, pack
from cynam.matching.audio_io import resample, write_wav
from evaluate import measure
from methods import Model, play, play_a

# The same trainings from other seeds: they say how much is chance.
SEEDS = {name: {"A2": f"{name}-A-64x64x64-f0-e2.npz", "B2": f"{name}-B-64x64-{fourier}-e2.npz",
                "B3": f"{name}-B-64x64-{fourier}-e3.npz"}
         for name, fourier in (("clarinet", "f0"), ("flute", "f0"), ("piano", "f2"))}
CHOSEN = json.loads((HERE / "chosen.json").read_text(encoding="utf-8")) if (HERE / "chosen.json").exists() else {}
FRENCH = {"clarinet": "Clarinette (son tenu)", "flute": "Flûte (son tenu, soufflé)", "piano": "Piano (son qui s'éteint)"}
VERSIONS = {"recording": "Enregistrement", "harmonic": "Classique", "A": "A : échantillons", "B": "B : partiels"}
LISTEN = {"clarinet": ("F3_v1", "F3_v3", "F4_v2", "A#3_v2"), "flute": ("E4_v1", "E4_v3", "C5_v2"),
          "piano": ("F#2_vl4", "E3_vl2", "D4_vl3", "C5_vl4")}
# (note, start, length, velocity): between the learnt pitches, soft and loud.
PHRASES = {"clarinet": [(60, 0.0, .5, .5), (64, .5, .5, .55), (67, 1.0, .5, .6), (72, 1.5, 1.0, .8), (71, 2.5, .25, .7),
                        (69, 2.75, .25, .65), (67, 3.0, .5, .6), (76, 3.5, 1.5, .9), (59, 5.2, 1.6, .35)],
           "flute": [(67, 0.0, .5, .5), (71, .5, .5, .55), (74, 1.0, .5, .6), (79, 1.5, 1.0, .85), (78, 2.5, .25, .7),
                     (76, 2.75, .25, .65), (74, 3.0, .5, .6), (83, 3.5, 1.5, .85), (66, 5.2, 1.6, .4)],
           "piano": [(41, 0.0, 3.5, .7), (57, .0, .6, .5), (61, .5, .6, .55), (65, 1.0, .6, .6), (69, 1.5, 1.2, .8),
                     (67, 2.5, .4, .6), (65, 2.75, .4, .6), (61, 3.0, .6, .5), (39, 3.5, 3.5, .8), (72, 3.5, 3.0, .9)]}


def models_of(name: str) -> dict[str, Model]:
    return {method: Model.load(CACHE / file) for method, file in CHOSEN[name].items()}


def aliasing_db(model: Model, note: float) -> float:
    """What network A adds by folding, against the note: the same network at four times the rate shows it."""
    plain = play_a(model, note, 0.9, 1.0, noise=False)
    clean = resample(play_a(model, note, 0.9, 1.0, oversampling=4, noise=False), 4 * RATE, RATE)
    part = slice(int(0.4 * RATE), int(0.8 * RATE))
    return float(10.0 * np.log10(np.sum((plain - clean)[part] ** 2) / np.sum(clean[part] ** 2)))


def _measure(job: tuple) -> list[dict]:
    """One note played by every method."""
    name, label = job
    torch.set_num_threads(2)
    torch.set_flush_denormal(True)
    sustained = INSTRUMENTS[name].sustained
    note = next(note for note in load_notes(name) if note.label == label)
    versions = {}
    if note.split != "train":
        folder = CACHE / f"{name}-classic"
        versions = {version: np.load(folder / f"{note.label}-{version}.npy") for version in ("own", "mixed", "harmonic")}
    models = models_of(name) | {method: Model.load(CACHE / file) for method, file in SEEDS[name].items()}
    for method, model in models.items():
        versions[method] = play(model, note.note, note.velocity, note.seconds, note.held if sustained else None)
    return [{"note": note.label, "split": note.split, "method": method, **measure(note, sound, sustained)}
            for method, sound in versions.items()]


def measures(name: str) -> None:
    models, notes = models_of(name), load_notes(name)
    learnt = [note.label for note in notes if note.split == "train"]
    # Every note of the test, and a few of the learnt ones.
    labels = [note.label for note in notes if note.split in ("pitch", "velocity")] + learnt[::max(1, len(learnt) // 6)][:6]
    with ProcessPoolExecutor(4) as pool:
        rows = [row for of in pool.map(_measure, [(name, label) for label in labels]) for row in of]
    # What the classic model gives on a note that it holds.
    rows += [{"note": note.label, "split": "train", "method": "harmonic", "band": note.classic_report["bandErrorDb"]}
             for note in notes if note.label in labels and note.split == "train"]
    learnt = [note.note for note in load_notes(name) if note.split == "train"]
    networks = {}
    for method, model in models.items():
        packed = pack(model.layers)
        (RESULTS / f"{name}-{method}.cydn").write_bytes(packed)
        networks[method] = {"file": CHOSEN[name][method], "hidden": model.hidden, "bytes": len(packed),
                            "inputs": model.layers[0][0].shape[1], "outputs": model.layers[-1][0].shape[0],
                            "multiplications": multiplications(model.layers), "training": model.log}
        if method == "A":
            networks[method]["aliasingDb"] = {str(round(note, 1)): round(aliasing_db(model, note), 1)
                                              for note in (min(learnt), float(np.median(learnt)), max(learnt))}
    classic = {version: (CACHE / f"{name}-{version}.cysound").stat().st_size for version in ("mixed", "harmonic")}
    (RESULTS / f"measures-{name}.json").write_text(
        json.dumps({"networks": networks, "classicBytes": classic, "rows": rows}, indent=1), encoding="utf-8")
    print(name, "measured")


def file_name(label: str) -> str:
    return label.replace("#", "s")


def sounds(name: str) -> None:
    folder = RESULTS / name
    folder.mkdir(parents=True, exist_ok=True)
    sustained, models = INSTRUMENTS[name].sustained, models_of(name)
    notes = load_notes(name)

    def write(label: str, versions: dict[str, np.ndarray]) -> None:
        # One gain for all: their levels compare too.
        gain = 0.7 / max(np.max(np.abs(sound)) for sound in versions.values())
        gap = np.zeros(int(0.5 * RATE))
        for order, (version, sound) in enumerate(versions.items()):
            write_wav(folder / f"{file_name(label)}-{order}-{version}.wav", sound * gain, RATE)
        if "recording" in versions:
            first = [np.concatenate([sound[:int(4 * RATE)], gap]) for sound in versions.values()]
            write_wav(folder / f"{file_name(label)}-all.wav", np.concatenate(first) * gain, RATE)

    for note in notes:
        if note.label in LISTEN[name]:
            versions = {"recording": note.audio, "harmonic": np.load(CACHE / f"{name}-classic" / f"{note.label}-harmonic.npy")}
            for method, model in models.items():
                versions[method] = play(model, note.note, note.velocity, note.seconds, note.held if sustained else None)
            write(note.label, versions)
    classic, sources = classic_model(name, notes, True)
    phrase = PHRASES[name]
    total = int((max(start + length for _, start, length, _ in phrase) + 1.0) * RATE)
    versions = {version: np.zeros(total) for version in ("harmonic", *models)}
    for index, (note, start, length, velocity) in enumerate(phrase):
        seconds = length + (0.8 if sustained else 0.35)
        # The piano's dampers are not learnt: a plain fade, the same for all.
        count = int(seconds * RATE)
        fade = np.ones(count) if sustained else np.clip((seconds - np.arange(count) / RATE) / 0.3, 0, 1)
        held = length if sustained else None
        for version in versions:
            if version == "harmonic":
                sound = render_classic(classic, sources, note, velocity, seconds, held)
            else:
                sound = play(models[version], note, velocity, seconds, held, seed=index + 1)
            at = int(start * RATE)
            sound = (sound[:count] * fade[:len(sound)])[:total - at]
            versions[version][at:at + len(sound)] += sound
    write("phrase", versions)
    print(name, "played")


def mean(rows: list[dict], method: str, split: str | None, key: str) -> float:
    """Over a split, or over the whole test."""
    values = [abs(row[key]) if key == "level" else row[key] for row in rows if row["method"] == method and key in row
              and (row["split"] == split if split else row["split"] != "train")]
    return float(np.mean(values)) if values else float("nan")


def table(name: str) -> list[list[str]]:
    data = json.loads((RESULTS / f"measures-{name}.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    lines = []
    for method, label in (("own", "Plafond : la note elle-même, analysée"), ("harmonic", "Classique"), ("A", "A : échantillons"),
                          ("B", "B : partiels")):
        size = (f"{data['classicBytes']['harmonic'] / 1024:.0f} Kio" if method == "harmonic"
                else f"{data['networks'][method]['bytes'] / 1024:.0f} Kio" if method in data["networks"] else "—")

        def cell(split: str | None, key: str) -> str:
            value = mean(rows, method, split, key)
            return "—" if np.isnan(value) else f"{value:.1f}".replace(".", ",")
        lines.append([label, cell("train", "band") if method != "own" else "—", cell("pitch", "band"), cell("velocity", "band"),
                      cell(None, "partials"), cell(None, "noise"), cell(None, "attack"), cell(None, "level"), size])
    return lines


HEAD = ["Méthode", "Notes apprises", "Hauteurs jamais entendues", "Vélocités jamais entendues", "Partiels", "Bruit", "Attaque",
        "Niveau", "Taille"]


def page(names: list[str]) -> None:
    parts = ["""<!doctype html><html lang="fr"><meta charset="utf-8"><title>CyNAM, étape 1 : écouter et comparer</title>
<meta name="viewport" content="width=device-width"><style>
:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;max-width:68rem;margin:2rem auto;padding:0 1rem}
h1{font-size:1.6rem}h2{margin-top:2.5rem;font-size:1.25rem}table{border-collapse:collapse;width:100%;margin:1rem 0}
th,td{text-align:right;padding:.4rem .6rem;border-bottom:1px solid #8885;font-variant-numeric:tabular-nums}
th:first-child,td:first-child{text-align:left}th{font-weight:600;font-size:.85rem;vertical-align:bottom}
audio{width:100%;min-width:9rem;height:2rem}.scroll{overflow-x:auto}p{max-width:46rem}</style>
<h1>CyNAM, étape 1 : écouter et comparer</h1>
<p>Les notes à écouter ont été tenues hors de l'apprentissage, et les phrases ne jouent que des notes que personne n'a
apprises. Sur une même ligne, le même gain est appliqué à tous les sons.</p>
<p>Dans les tableaux, les écarts à l'enregistrement sont en dB : plus petit, c'est mieux. Les trois premières colonnes
donnent l'écart par tiers d'octave ; les suivantes portent sur toutes les notes jamais entendues. Deux entraînements de la
même méthode s'écartent couramment de 0,2 dB, et jusqu'à 3 dB pour B sur la flûte. Les réseaux n'ont pas appris
l'étouffoir du piano : dans sa phrase, un simple fondu le remplace, le même pour tous.</p>"""]
    for name in names:
        parts.append(f"<h2>{html.escape(FRENCH[name])}</h2><div class=scroll><table><tr>"
                     + "".join(f"<th>{cell}</th>" for cell in HEAD) + "</tr>")
        parts += ["<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in line) + "</tr>" for line in table(name)]
        parts.append("</table></div><div class=scroll><table><tr><th>Note</th>"
                     + "".join(f"<th>{label}</th>" for label in VERSIONS.values()) + "</tr>")
        for label in (*LISTEN[name], "phrase"):
            cells = []
            for version in VERSIONS:
                found = sorted((RESULTS / name).glob(f"{file_name(label)}-?-{version}.wav"))
                cells.append(f'<td><audio controls preload=none src="{name}/{found[0].name}"></audio></td>' if found
                             else "<td>—</td>")
            parts.append(f"<tr><td>{'Phrase' if label == 'phrase' else html.escape(label.replace('_', ' '))}</td>"
                         + "".join(cells) + "</tr>")
        parts.append("</table></div>")
    (RESULTS / "index.html").write_text("\n".join(parts) + "</html>", encoding="utf-8")
    print("page written")


def tables(names: list[str]) -> None:
    for name in names:
        data = json.loads((RESULTS / f"measures-{name}.json").read_text(encoding="utf-8"))
        rows = data["rows"]
        print(f"\n### {FRENCH[name]}\n\n| {' | '.join(HEAD)} |\n|---{'|---:' * (len(HEAD) - 1)}|")
        for line in table(name):
            print(f"| {' | '.join(line)} |")
        for key in ("band", "partials", "noise", "attack"):
            for methods in (("A", "A2"), ("B", "B2", "B3")):
                print(f"{key}, by seed: " + ", ".join(f"{method} {mean(rows, method, None, key):.2f}" for method in methods))
        # Note by note: a mean of a few notes can hide that they disagree.
        for split in ("pitch", "velocity"):
            for note in sorted({row["note"] for row in rows if row["split"] == split}):
                of = {row["method"]: row for row in rows if row["note"] == note}
                print(f"  {split:8} {note:8} " + "  ".join(f"{method} {of[method]['band']:.1f}/{of[method]['attack']:.1f}"
                                                           for method in ("own", "harmonic", "mixed", "A", "A2", "B", "B2", "B3")))
        for method, network in data["networks"].items():
            print(method, network["file"], network["hidden"], network["inputs"], network["outputs"], network["bytes"],
                  network["multiplications"], network.get("aliasingDb", ""))
        print("classic bytes", data["classicBytes"])


def main() -> None:
    torch.set_num_threads(3)
    torch.set_flush_denormal(True)
    RESULTS.mkdir(exist_ok=True)
    what, names = sys.argv[1], sys.argv[2:] or list(CHOSEN)
    if what in ("page", "tables"):
        {"page": page, "tables": tables}[what](names)
    else:
        for name in names:
            {"measures": measures, "sounds": sounds}[what](name)


if __name__ == "__main__":
    main()
