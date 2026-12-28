# Sources and third-party material

[Project home](README.md) · [Documentation](docs/README.md)

- Original IR960 code and documentation are available under the [MIT license](LICENSE). The prototype came from `toolchain/ir960` at local i960-rtems revision `86bc7e6f72d7a6342aad7630010fc2797691c8e9`. The first IR960 commit preserves that tree. The functional interpreter came from the same project's [offline profiler](https://github.com/mitgor/i960-rtems/tree/1b5617c57d8508073d1017426043f6e8870f1d66/docs/research/i960-doom-offline-profiler/tools).
- [FTLC](https://github.com/rysana-os/ftlc) is a separate upstream project by Rysana, Inc. Its [notice](FTLC-LICENSE) accompanies the patch material. The [upstream license and runtime notices](https://github.com/rysana-os/ftlc/blob/48c7655ab593d9dcc4db158b709341d89e688f54/LICENSE) apply to the pinned source. IR960 uses a modified exporter.
- Intel published the [source manuals](docs/i960/README.md). Their rights remain with their owners. IR960 supplies independent reading guides, a mnemonic index and a local conversion tool.
- External benchmarks depend on the i960 project, GCC, binutils, newlib, Doomgeneric, Freedoom and in some cases user-supplied game data. Each retains its own terms. The IR960 license covers original work here. It grants no additional rights to those dependencies or assets.
