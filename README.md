# Fastest Run-Length Decoder in Python 3.13

![bounty](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8.svg)
![rank](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/TINYIUS/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/rank.svg)
![reward](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/TINYIUS/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/reward.svg)

[Bounty page](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)

`main.py` reads the run-length encoded line from the single file in
`/input` and writes the decoded string to the matching file in
`/output`. Small inputs use a plain byte loop. Large inputs use the
input bytes as lanes of a big integer (SWAR) to turn every pair into
one or two 16-bit codes in parallel, then expand the codes through a
prebuilt table of byte strings with a single join.
