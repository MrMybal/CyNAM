"""Makes and plays .cynam models: python -m cynam train | render | evaluate, or python python/cynam ...

  train FOLDER MODEL.cynam --licence CC0-1.0     from a folder of WAV notes to a model and its report
  render MODEL.cynam OUT.wav --note 60           one note, as the reference player gives it
  evaluate MODEL.cynam FOLDER --wav OUT          a model against recordings, with the sounds to compare
"""
from __future__ import annotations

import sys
from pathlib import Path

if not __package__:  # Run as a folder: its own modules are not to be found by their short names.
    sys.path[0] = str(Path(__file__).resolve().parent.parent)

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from dataclasses import asdict  # noqa: E402

from cynam import model as files  # noqa: E402
from cynam.matching.audio_io import write_wav  # noqa: E402


def _reading(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--kind", choices=("auto", "held", "dying"), default="auto",
                        help="whether the notes sound as long as their key is down (default: what most of them do)")
    parser.add_argument("--seconds", type=float, help="of each note, at most (default: 8 when held, else 6)")
    parser.add_argument("--jobs", type=int, default=6, help="processes that read and measure the notes")


def _write(path: Path, data: bytes) -> None:
    """All of it or nothing: a file half written never replaces one that was good."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    os.replace(part, path)


def _summary(report: dict) -> str:
    shown = lambda value: "none" if value is None else f"{value:.1f} dB"
    return (f"{report['verdict']}: {report['advice']}\n  notes learnt {shown(report['learntDb'])}, kept aside "
            f"{shown(report['controlDb'])}, nearest recording {shown(report['samplerDb'])}")


def train(options) -> int:
    from cynam.notes import read_folder
    from cynam.report import evaluate, markdown
    try:
        from cynam.training import Options, train as learn
    except ModuleNotFoundError as error:
        if error.name != "torch":
            raise
        raise SystemExit("cynam: training needs PyTorch, in the project's environment")
    if options.model.suffix != ".cynam":
        raise ValueError("the model's name ends with .cynam")
    tell = lambda text: print(f"  {text}", flush=True)
    print(f"reading {options.folder}", flush=True)
    folder = read_folder(options.folder, options.kind, options.jobs, options.seconds)
    for remark in folder.remarks:
        tell(remark)
    tell(f"{len(folder.learnt)} notes to learn, {len(folder.control)} kept aside; the sound is {'held' if folder.held else 'dying away'}")
    chosen = Options(hidden=tuple(int(width) for width in options.hidden.split(",")), steps=options.steps, refine=options.refine,
                     seed=options.seed, threads=options.threads)
    data, log = learn(folder, options.name or options.folder.resolve().name, options.origin or options.folder.resolve().name,
                      options.licence, chosen, tell)
    print("measuring", flush=True)
    report = evaluate(data, folder, options.jobs, options.wav) | {"training": {"options": asdict(chosen), "log": log}}
    _write(options.model, data)
    _write(options.model.with_suffix(".report.json"), json.dumps(report, indent=1, ensure_ascii=False).encode())
    _write(options.model.with_suffix(".report.md"), markdown(report).encode())
    print(f"{options.model}: {_summary(report)}")
    return 0


def evaluate_(options) -> int:
    from cynam.notes import read_folder
    from cynam.report import evaluate, markdown
    data = options.model.read_bytes()
    kind = options.kind if options.kind != "auto" else "held" if files.read(data).held else "dying"
    report = evaluate(data, read_folder(options.folder, kind, options.jobs, options.seconds), options.jobs, options.wav)
    if options.report:
        _write(options.report, markdown(report).encode())
    print(_summary(report))
    return 0


def render_(options) -> int:
    from cynam.notes import name_to_midi
    from cynam.player import Settings, render
    note = name_to_midi(options.note)
    if note is None or not 0 <= note <= 127:
        raise ValueError(f"{options.note} is not a note")
    if not 0 <= options.velocity <= 1:
        raise ValueError("the velocity goes from 0 to 1")
    model = files.read(options.model.read_bytes())
    sound = render(model, note, options.velocity, options.seconds, options.held, options.rate,
                   Settings(gain_db=options.gain), seed=options.seed)
    options.out.parent.mkdir(parents=True, exist_ok=True)
    write_wav(options.out, sound, options.rate, float32=True)
    print(f"{options.out}: {model.name}, note {note:g}, {options.seconds:g} s")
    return 0


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cynam", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True, metavar="command")

    one = commands.add_parser("train", help="learns a folder of notes")
    one.add_argument("folder", type=Path, help="WAV files named after their notes, or with a notes.csv")
    one.add_argument("model", type=Path, help="the .cynam to write; its report goes beside it")
    one.add_argument("--licence", required=True, help="of the sounds, as CC0-1.0; the model keeps it")
    one.add_argument("--name", help="of the instrument (default: the folder's)")
    one.add_argument("--origin", help="where the sounds come from (default: the folder's name)")
    one.add_argument("--seed", type=int, default=1)
    one.add_argument("--steps", type=int, default=1500, help="on the levels that were analysed")
    one.add_argument("--refine", type=int, default=2100, help="then on the sound")
    one.add_argument("--hidden", default="64,64", help="the widths of the layers")
    one.add_argument("--threads", type=int, default=4, help="another number may give another network")
    one.add_argument("--wav", type=Path, help="a folder for the recordings and the model, one after the other")
    _reading(one)
    one.set_defaults(run=train)

    one = commands.add_parser("render", help="plays one note into a WAV file")
    one.add_argument("model", type=Path)
    one.add_argument("out", type=Path)
    one.add_argument("--note", default="60", help="a number, or a name: C4 is 60")
    one.add_argument("--velocity", type=float, default=0.8)
    one.add_argument("--seconds", type=float, default=3.0)
    one.add_argument("--held", type=float, help="when the key goes up (default: never)")
    one.add_argument("--rate", type=int, default=48000)
    one.add_argument("--gain", type=float, default=0.0, help="in dB")
    one.add_argument("--seed", type=int, default=0, help="of the noise")
    one.set_defaults(run=render_)

    one = commands.add_parser("evaluate", help="compares a model to recordings")
    one.add_argument("model", type=Path)
    one.add_argument("folder", type=Path)
    one.add_argument("--report", type=Path, help="a Markdown file to write")
    one.add_argument("--wav", type=Path, help="a folder for the recordings and the model, one after the other")
    _reading(one)
    one.set_defaults(run=evaluate_)

    options = parser.parse_args(arguments)
    try:
        return options.run(options)
    except (OSError, ValueError) as error:
        print(f"cynam: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
