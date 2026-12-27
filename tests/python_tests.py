"""The Python side: python tests/python_tests.py files <folder> | training <folder> | examples <folder>

files: the format, the names of the notes, true and false, the limits of the inputs. training: from a folder of notes made up here
to a model, by the command line, twice the same. examples: a network that can only know its examples is reported."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "python"), str(HERE)]
from cynam import model as files  # noqa: E402
from cynam import notes  # noqa: E402
from cynam.notes import read_folder  # noqa: E402
from cynam.player import Settings, render  # noqa: E402
from cynam.report import verdict  # noqa: E402
from make_notes import notes as make_notes  # noqa: E402
from write_instrument import made_up  # noqa: E402


def refused(call, what: str) -> None:
    try:
        call()
    except ValueError:
        return
    raise AssertionError(f"accepted: {what}")


def check_files() -> None:
    random = np.random.default_rng(3)
    for held in (True, False):
        data = files.write(made_up(random, held, 20, 6))
        model = files.read(data)
        assert files.write(model) == data, "a model does not come back the same"
        for at in range(0, len(data), 7):
            refused(lambda: files.read(data[:at]), f"cut at {at}")
            refused(lambda: files.read(data[:at] + bytes([data[at] ^ 16]) + data[at + 1:]), f"a wrong bit at {at}")

        # Outside of what was learnt, the network is given the edge of it.
        low, high = model.notes
        soft, loud = model.velocities
        same = lambda *a: np.array_equal(files.inputs_of(model, *a[0]), files.inputs_of(model, *a[1]))
        assert same((0.05, 0, low - 30, 0.5), (0.05, 0, low, 0.5)) and same((0.05, 0, high + 30, 0.5), (0.05, 0, high, 0.5))
        assert same((0.05, 0, 60, 0), (0.05, 0, 60, soft)) and same((0.05, 0, 60, 1), (0.05, 0, 60, loud))
        assert same((99.0, 0, 60, 0.5), (model.hold_seconds, 0, 60, 0.5)) and not same((0.05, 0, 60, 0.5), (0.06, 0, 60, 0.5))
        for note in (0.0, 127.0):
            sound = render(model, note, 1.0, 0.1, 0.05, 44100, Settings(control=512))
            assert np.all(np.isfinite(sound)) and np.abs(sound).max() < 1.5

    for stem, wanted in {"DCClar_susLong_A#2_v1_rr1_sum": (46, "1"), "Piano_Close_F#0_vl2_rr1": (18, "2"), "piano-60-ff": (60, "ff"),
                         "Bb3 mf": (58, "mf"), "violin_072_vel100": (72, "100"), "Harp_C-1_p": (0, "p"), "kick": (None, None)}.items():
        assert notes._named(stem) == wanted, (stem, notes._named(stem))
    assert notes._velocities({"1", "2", "4"}) == {"1": 1 / 3, "2": 2 / 3, "4": 1.0}
    assert notes._velocities({"mf", "pp", "ff"}) == {"pp": 1 / 3, "mf": 2 / 3, "ff": 1.0}
    assert notes._velocities({"127", "32"}) == {"32": 32 / 127, "127": 1.0} and notes._velocities({None}) == {None: 1.0}


def check_verdicts() -> None:
    for (learnt, control, sampler), wanted in {(3.8, 5.5, 5.5): "ok", (3.0, 5.5, 6.2): "ok", (0.7, 0.7, 3.4): "ok", (2.0, 3.0, 1.0): "ok",
                                               (1.4, 5.0, 3.4): "examples only", (6.0, 12.4, 13.0): "examples only",
                                               (8.5, 9.5, 12.0): "poor", (3.0, None, None): "unknown"}.items():
        assert verdict(learnt, control, sampler)[0] == wanted, (learnt, control, sampler)


def check_names(folder: Path) -> None:
    """One name is false, by so many semitones: what becomes of its file, and what the report says of it."""
    for away, name, wanted, said in ((0, "D#3", 63, None), (2, "F3", 63, "taken as it is heard"), (4, "G3", None, "left out"),
                                     (12, "D#4", 75, "octaves away")):
        shutil.rmtree(folder, ignore_errors=True)
        make_notes(folder, held=True, pitches=(48, 53, 58, 63, 68), layers=1)
        (folder / "Made_D#3_v1.wav").rename(folder / f"Made_{name}_v1.wav")
        read = read_folder(folder, "held", 3, 1.0)
        assert len(read.notes) == (4 if wanted is None else 5), (away, read.remarks)
        assert wanted is None or any(abs(note.note - wanted) < 0.1 for note in read.notes), away
        assert any("octaves of the names" in remark for remark in read.remarks)
        about = [remark for remark in read.remarks if f"{name}_v1" in remark]
        assert len(about) == (said is not None) and all(said in remark for remark in about), (away, read.remarks)
    shutil.rmtree(folder)


def check_stiffness() -> None:
    """The strings of a piano: none is measured at the top, a few are measured wrongly."""
    from cynam.training import STIFFEST, _stiffness
    true = lambda note: -9.0 + max(0.0, note - 50.0) * 0.085
    note = lambda at, b: SimpleNamespace(note=float(at), velocity=1.0, zone=SimpleNamespace(inharmonicity=b))
    notes = [note(at, 0.0 if at > 84 else math.exp(true(at) + (1.8 if at in (34, 66) else 0.0))) for at in range(24, 105, 2)]
    values = _stiffness(notes)
    found = np.interp([24, 38, 50, 60, 70, 84, 104], np.linspace(24, 104, len(values)), values)
    assert np.abs(found - [min(true(at), STIFFEST) for at in (24, 38, 50, 60, 70, 84, 104)]).max() < 0.35, found
    assert max(values) <= STIFFEST
    assert _stiffness([note(at, 0.0) for at in range(24, 105, 2)]) == ()


def command(*words) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(HERE.parent / "python/cynam"), *map(str, words)], capture_output=True, text=True,
                          encoding="utf-8")


def train(source: Path, model: Path, *more) -> dict:
    done = command("train", source, model, "--licence", "MIT", "--name", "Test", "--origin", "Made here", "--steps", 400, "--refine", 60,
                   "--threads", 2, "--jobs", 3, *more)
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(model.with_suffix(".report.json").read_text(encoding="utf-8"))


def check_training(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)
    make_notes(folder / "held", held=True)
    report = train(folder / "held", folder / "held.cynam", "--wav", folder / "wav")
    print({key: report[key] for key in ("learntDb", "controlDb", "samplerDb", "verdict", "remarks")})
    assert report["verdict"] == "ok" and report["learntDb"] < 2.5 and report["controlDb"] < report["samplerDb"]
    # The names are an octave under what is heard; the lowest note is 48.
    assert any("octaves" in remark for remark in report["remarks"]) and abs(report["model"]["notes"][0] - 48) < 0.1
    kept = {row["note"] for row in report["notes"] if row["control"]}
    assert len(kept) == 2 and len(list((folder / "wav").glob("control-*.wav"))) == 2
    assert "| kept aside |" in (folder / "held.report.md").read_text(encoding="utf-8")
    model = files.read((folder / "held.cynam").read_bytes())
    assert model.held and model.licence == "MIT" and model.origin == "Made here" and model.release_seconds > 0.1

    train(folder / "held", folder / "again.cynam")
    assert (folder / "again.cynam").read_bytes() == (folder / "held.cynam").read_bytes(), "the same seed gives another model"
    train(folder / "held", folder / "other.cynam", "--seed", 2)
    assert (folder / "other.cynam").read_bytes() != (folder / "held.cynam").read_bytes(), "the seed changes nothing"

    done = command("render", folder / "held.cynam", folder / "note.wav", "--note", "C4", "--seconds", 0.5, "--held", 0.3)
    assert done.returncode == 0 and (folder / "note.wav").stat().st_size == 44 + 4 * 24000, done.stderr
    done = command("evaluate", folder / "held.cynam", folder / "held")
    assert done.returncode == 0 and f"{report['controlDb']:.1f} dB" in done.stdout, done.stdout + done.stderr
    # What cannot be done says why, and writes nothing.
    (folder / "empty").mkdir()
    done = command("train", folder / "empty", folder / "none.cynam", "--licence", "MIT")
    assert done.returncode == 1 and "no WAV file" in done.stderr and not (folder / "none.cynam").exists()
    assert command("train", folder / "held", folder / "none.cynam").returncode == 2  # Without a licence.
    (folder / "broken.cynam").write_bytes((folder / "held.cynam").read_bytes()[:-5])
    done = command("render", folder / "broken.cynam", folder / "none.wav")
    assert done.returncode == 1 and "cut" in done.stderr and not (folder / "none.wav").exists()


def check_examples(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)
    # Each note has a spectrum of its own, at random: nothing leads from one to another.
    make_notes(folder / "chance", held=True, chance=5)
    # Struck, with a table instead of names, and too few notes to keep any aside.
    make_notes(folder / "few", held=False, pitches=(55, 62), layers=1)
    rows = ["file,note,velocity"]
    for index, path in enumerate(sorted((folder / "few").glob("*.wav"))):
        path.rename(path.with_name(f"take {index}.wav"))
        rows.append(f"take {index}.wav,{('D4', 55)[index]},0.8")
    (folder / "few/notes.csv").write_text("\n".join(rows), encoding="utf-8")
    report = train(folder / "chance", folder / "chance.cynam")
    print({key: report[key] for key in ("learntDb", "controlDb", "samplerDb", "verdict")})
    assert report["verdict"] == "examples only", report["verdict"]
    report = train(folder / "few", folder / "few.cynam")
    print({key: report[key] for key in ("learntDb", "controlDb", "samplerDb", "verdict", "remarks")})
    assert report["verdict"] == "unknown" and report["remarks"] and report["learntDb"] < 4
    model = files.read((folder / "few.cynam").read_bytes())
    assert not model.held and model.release_seconds == 0 and min(model.decays) > 5 and abs(model.velocities[0] - 0.8) < 1e-6


if __name__ == "__main__":
    which, folder = sys.argv[1], Path(sys.argv[2])
    if which == "files":
        check_files()
        check_verdicts()
        check_names(folder)
    elif which == "training":
        check_training(folder)
    else:
        check_stiffness()
        check_examples(folder)
    print("ok")
