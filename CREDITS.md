# Credits

- **slimpdev**, [konkr-mcu-flasher](https://github.com/slimpdev/konkr-mcu-flasher) (MIT). The controller's update mode and block format were worked out with the help of this project. Its licence notice is below.
- **mrdidit**, [kpfe-controller-fw-restore](https://github.com/mrdidit/kpfe-controller-fw-restore). It documents the stock v8 and v9 firmware and how to restore them.
- **AYANEO** made the device, its driver and its firmware. None of their files are included here. This project is not made or endorsed by AYANEO, slimpdev or mrdidit.

## Licences

- Everything outside `driver/` is under the MIT licence in [LICENSE](LICENSE).
- `driver/` is under [GPL-2.0-only](driver/LICENSE), because it extends a kernel module that AYANEO marks as GPL. The same applies to the driver bytes in `native/patches.h`, which are built from `driver/paddles.s`.
- These licences do not cover AYANEO's firmware or driver.

## konkr-mcu-flasher licence

MIT License

Copyright (c) 2026 slimpdev

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
