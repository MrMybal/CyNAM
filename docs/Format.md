# The `.cynam` file, version 1

[Français](Format.fr.md)

One instrument that a network has learnt: what it is, what it was taught, what goes into the network and what
comes out, then the network itself, as CyDSP reads it.

`cynam::Model` (C++) and `cynam.model` (Python) read and write it, and refuse the same files. The tests give both
the same 34 false ones.

## Layout

Little-endian, without padding. `u32` is an unsigned integer, `f32` an IEEE 754 number; every one is finite.

| Bytes | Type | Content | Limits |
|---|---|---|---|
| 0 | 4 characters | `CYNM` | |
| 4 | u32 | Version of the format: 1 | |
| 8 | u32 | Size of the whole file, in bytes | |
| 12 | u32 | CRC-32 (zlib's) of all that follows | |
| 16 | u32 | Method: 1, partials | |
| 20 | u32 | 1: the sound is held as long as its key is down. 0: it dies away | |
| 24 | f32 | Sample rate of the sounds learnt | 8000 to 768000 |
| 28 | 2 f32 | Lowest and highest note learnt, MIDI, fractions allowed | 0 to 127 |
| 36 | 2 f32 | Lowest and highest velocity learnt | 0 to 1 |
| 44 | f32 | Seconds learnt. Past them, the time given to the network stops | up to 600 |
| 48 | f32 | Seconds learnt after the key went up. 0: the release was not learnt | up to 60 |
| 52 | 2 f32 | What the sound loses past the seconds learnt, in dB per second, at the lowest and the highest note | 0 to 1000 |
| 60 | u32, f32 each | Stiffness of the strings: how many values, then each | up to 32 values, −100 to 0 |
| | 3 texts | Name, origin and licence of the sounds learnt | |
| | u32, 16 bytes each | Inputs: how many, then each | 1 to 64 |
| | u32, 20 bytes each | Outputs: how many, then each | up to 256 partials and 64 bands |
| | u32, bytes | The network: its size, then CyDSP's block of weights (`CYDN`), unchanged. The file ends with it | |

A text is a `u32`, its size in bytes, up to 4096, then that much UTF-8, without a zero.

## Stiffness

Partial number *k* is at *k* √(1 + *B* *k*²) times the frequency of the note, as in a stiff string. The file gives
ln *B* at notes evenly spaced from the lowest to the highest one learnt, joined by straight lines. No value: *B* is 0.

## Inputs

Each has a `u32`, its kind, then three `f32`: parameter *p*, scale and offset. The network receives
**offset + scale × quantity**, in the order of the file. A result under 10⁻⁷ is given as 0.

| Kind | Quantity | *p* |
|---:|---|---|
| 1 decay | exp(−*t* / *p*) | seconds |
| 2 time | *t* | 0 |
| 3 release | exp(−*r* / *p*) | seconds |
| 4 note | *x* | 0 |
| 5 velocity | the velocity, kept within those learnt | 0 |
| 6 note sine | sin(*p* *x*) | radians |
| 7 note cosine | cos(*p* *x*) | radians |

- *t*: seconds since the note began, at most the seconds learnt.
- *r*: seconds since its key went up; 0 while it is down.
- *x*: the place of the note between the lowest and the highest learnt, from −1 to 1. Further notes are at the edge.

A parameter that is used lies between 0.0001 and 1000.

## Outputs

Each has a `u32`, its kind, then four `f32`: first, second, scale and offset. Its level in dB is
**offset + scale × output**: 0 dB is a sine of amplitude 1, or a noise of the same power.

| Kind | First | Second |
|---:|---|---|
| 1 partial | its number *k*, up to 1024; it may have a fraction | 0 |
| 2 noise | lower edge of the band, in Hz | upper edge |

The partials come first, rising, then the bands, rising, without overlap. There is one partial at least.

## What is refused

| `cynam::Status` | When |
|---|---|
| `unsupported_format` | Another signature, another version of the format, another method |
| `invalid_argument` | A file that is cut, damaged or longer than it says; a value out of its limits or not finite; a kind that the method does not know; a false network |
| `channel_mismatch` | A sound network, but without as many inputs and outputs as the file describes |

The method needs the time (kinds 1 or 2), the note (4) and the velocity (5). The release (3) is there exactly when the
file says that it was learnt. Nothing is changed when a file is refused. Python raises `cynam.model.Refused` and says why.

## How it is played

[`python/cynam/player.py`](../python/cynam/player.py) is the reference: one note, plainly, in double precision. The
instrument in C++ follows the same rules. In short:

- The network is computed every 32 to 512 frames, for the moment that many frames ahead. Straight lines join the levels.
- A partial goes out between 0.40 and 0.45 times the sample rate of the player. Nothing folds.
- A model plays at any sample rate: everything in the file is in seconds and in Hz.
- Under the lowest velocity learnt, the network is given that one, and the level goes on falling.
