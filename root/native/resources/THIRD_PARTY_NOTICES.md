# Resource pipeline third-party notices

## SHA-256

`sha256.c` includes the SHA-256 implementation and header from the pinned
[MicroPython source](https://github.com/micropython/micropython/tree/0fd6c573ea815774668bbb16b8e197c8822368b2/lib/crypto-algorithms).
The original is [Brad Conte's crypto-algorithms](https://github.com/B-Con/crypto-algorithms/tree/02b66ec38b474445d10a5d1f0114bc0e8326707e).
The author releases it into the public domain and requests, but does not
require, acknowledgement. It is supplied without warranty. It is used here
for resource integrity checks, not as a security protocol.

The MicroPython copy is adapted: it renames the context to
`CRYAL_SHA256_CTX`, makes the transform private, removes an unused header and
casts the high input byte before shifting. The wrapper does not modify the
included source. The pinned Git blob IDs are `ce0377208d4e45b0948e39bb49caec90c17cda25`
(`sha256.c`) and `9c19472ea292f98b2127d6f044971129612d2095` (`sha256.h`).
The source headers retain the original attribution and disclaimer. Include
this notice and the applicable MicroPython license when redistributing the
adapted source or a binary containing it.

MicroPython's [license](https://github.com/micropython/micropython/blob/0fd6c573ea815774668bbb16b8e197c8822368b2/LICENSE)
identifies `crypto-algorithms` as public domain. Its general MIT notice is:

Copyright (c) 2013-2026 Damien P. George

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
