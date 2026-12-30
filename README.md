# libmpv-ohos-build

Build scripts of [libmpv](https://github.com/mpv-player/mpv) for OpenHarmony ARM64 and x86_64.

With playback diagnostics enabled, `[Perf] decode-summary` reports decoder
threading, output frames, send and receive costs and catch-up requests once
per second. A request is not a count of skipped frames. When container FPS
is missing, decoder catch-up requires eight consistent video intervals.
During catch-up the software VP9 decoder may omit deblocking on displayed
non-reference pictures. With six or more frames of forward backlog, at
most every other accepted packet is eligible to skip the reconstruction
pass on a disposable two-pass VP9 picture. Reference pictures, entropy
updates and decoder progress are preserved. Seeking keeps its own policy.

CI builds ARM64 only. The `artifact` download contains `libmpv_aarch64.zip`
with `libmpv.so` and its matching public headers under `include/`. Use the
matching headers when rebuilding the app wrapper for FFmpeg 9.

For a local Linux/macOS build, run `MPV_BUILD_ARCH=arm64 ./bundle.sh` (default) or
`MPV_BUILD_ARCH=x86_64 ./bundle.sh`. Do not use `TARGET_ARCH`: GNU Make treats
that variable as compiler flags. Use a **separate fresh checkout per architecture**:
dependency source directories contain in-tree build caches and cannot be shared
between architectures. Outputs go to `libmpv/<architecture>-build/`.
Install NASM for x86_64 assembly. ARM here means ARM64, not 32-bit ARM.
The emulator also needs x86_64 app-side native libraries; hardware decoding,
HDR and VPE availability depend on its system image and GPU capabilities.
The AudioSuite integration requires API 23+, with HOA rendering requiring API 26.
Linux CI uses the pinned HarmonyOS 7.0 Release public NDK `26.0.0.38`
(`20260829` archive, verified by SHA-256). Its AudioSuite base and engine headers
are identical to the local DevEco `26.0.0.105` SDK headers.
The SDK preflight checks version, API 26 AVCodec declarations, and the HOA node;
the final binary check also requires the `ohaudiosuite-hoa` feature.

Scripts are compatible with macOS, Linux and WSL, Windows is not supported.

### Default native C/C++ ThinLTO

`MPV_BUILD_ARCH=arm64 ./bundle.sh` always builds the self-built target C/C++
components with ThinLTO: FFmpeg (including the HEVC software decoder), mpv,
dav1d, Mbed TLS, nghttp3, the DVD/Blu-ray/archive libraries, libxml2,
libass and its font dependencies, lcms, shaderc and its C/C++ dependencies,
libplacebo, and Lua. Meson, CMake and Make receive their own explicit compile,
archive and link settings; there is no enable/disable switch or silent fallback
to a non-LTO build. CI uses the same default build.
Use a fresh, separate checkout for each architecture. Switching the SDK path
or reusing untracked old build caches is rejected; the scripts never
delete/rebuild unknown cached objects on the user's behalf.

The build retains `-O3`, assembly/NEON and normal bitstream safety. There is no
fast-math, unsafe decoder flag, PGO, CPU-specific device tuning or new runtime
dependency. ThinLTO is not exported through global CFLAGS to Rust or host-side
tests/tools. Rust's `dovi_tools` keeps its existing release static-library build:
cross-language LTO requires a separately matched rustc/LLVM toolchain. System
libraries and prebuilt binaries remain native code, and hand-written NEON/NASM
assembly is not rewritten into bitcode. These native objects can still link
with the ThinLTO objects. Optimization can cross participating static-library
boundaries at the final libmpv link, but not an already-linked shared-library
boundary. The application's separate `libmpvnative.so` build is maintained in
its own repository; this bundle does not build or package that wrapper.

All bitcode/archive/link tools come from the selected SDK. A small target
compile/archive/ranlib/LLD link probe checks module summaries and actual
cross-module inlining before each participating component is configured.
The bundle also tests CMake's linked ABI probes: target executables are linked,
never executed, so byte order, pointer size and `ssize_t` remain detectable with
ThinLTO. nghttp3 rejects old static-only probe caches; use a fresh checkout after
a failed build with the older settings rather than reusing incomplete ABI data.
`MPV_LTO_JOBS` bounds backend link parallelism (default `4`, allowed `1`–`64`).
`verify.sh` checks effective build settings and installed bitcode archives,
including the exact FFmpeg HEVC core object, Meson compile/link options, final
exported FFmpeg APIs and existing optional-library protections.
The early CMake ABI fixture also runs the production ThinLTO verifier against
its generated cache, including CMake's comments and blank lines; unit tests
cover both LF and CRLF cache files without weakening flag/archive checks.
`scripts/app-ffmpeg-exports.txt` lists the wrapper's required decoder, frame,
demuxer, IO and swscale exports; `scripts/app-native-exports.txt` covers its mpv
and libplacebo imports. Update these when the wrapper's imported APIs change.
The archive includes `build-optimization.json`, which records ThinLTO verification
and the verified final ELF's SHA-256; an environment flag or a string in an old
library alone is not evidence that ThinLTO was used.

This changes build scripts only until a complete Linux/macOS/WSL build succeeds
and its library is installed into the application. A Windows SDK probe is not
a full FFmpeg/mpv build. Device decode performance and regressions still need
measurement; ThinLTO does not guarantee a fixed screenshot speedup. Cross-module
inlining may make debugging harder, and target links can take more time and
memory, especially for shaderc/SPIRV. No minimum device API or CPU baseline is
raised by this build policy.

### Network Blu-ray folders

The optional `bluray-network-root` option accepts an HTTP(S) directory URL ending
in `/`. `bluray-device` points at an application-owned local cache containing
`BDMV/index.bdmv`, `BDMV/PLAYLIST/*.mpls` and `BDMV/CLIPINF/*.clpi`.
The application downloads navigation files only; `BDMV/STREAM/00000.m2ts` files
are opened on demand through FFmpeg's seekable HTTP reader. SMB uses the app's
loopback directory proxy, while WebDAV uses the configured server and session
headers. The existing libbluray title selection, chapter and multi-clip timeline
remain in use. This does not add Blu-ray menus, BD-J or encrypted-disc support.

Network requests are cancelled with their MPV stream, use bounded timeouts and
disable redirects to avoid forwarding WebDAV authorization to another endpoint.
Clear `bluray-network-root` before loading ordinary files or local discs.
An app using this option must report unsupported older cores instead of falling
back to opening `index.bdmv` as a video. This adapter adds no system-library dependency.
`scripts/verify-network-bluray.sh` checks the patched sources and FFmpeg redirect
option; `verify.sh` checks that the adapter is present in the final library.

The optional `network-disc-image` option supplies the app's loopback HTTP URL
for an SMB Blu-ray, DVD-Video or DVD-Audio ISO. Opening `network-disc://longest`
tries the Blu-ray, DVD-Video and DVD-Audio parsers in that order. All three use
the same seekable FFmpeg HTTP reader. The app clears the option when leaving
ISO playback. The directory path, local discs and the SACD demuxer retain
their existing open modes.

The core uses mpv 0.42.0, FFmpeg 9.1 and libplacebo 7.387.0, with
OpenHarmony changes applied from `patches/`. It builds with the HarmonyOS 7.0
Release native SDK (API 26). On OpenHarmony, `tls-verify` defaults to `no`.
Set `tls-verify=yes` in `mpv.conf` to enable verification.

## Experimental optional HTTP/3

HTTPS GET connections automatically try RCP QUIC / nghttp3 after the original
server advertises same-host, same-port `h3` in Alt-Svc. The first ordinary request
is unchanged. Plain HTTP IPTV, UDP/RTP, RTSP and local playback are unaffected.
No application setting or URL rewrite is required. Both video output modes use
the same network layer; actual improvement requires an HTTP/3-enabled source.

QUIC APIs are dynamically resolved and nghttp3 1.19.0 is statically linked.
Neither the application nor libmpv may require a system QUIC library at load
time. Missing capabilities, unsupported TLS/proxy configuration or failed H3
setup use existing TCP/TLS. Failed endpoints back off for five minutes. HLS can
reuse eight requests per connection before a bounded-state rotation. This is
not a full multi-player connection pool. TLS verification policy is preserved;
custom client certificates and alternative H3 authorities are not supported.

Successful H3 response parsing logs `[OHHTTP3] HTTP/3 response received; QUIC active`.
This is different from an attempt or mere API availability. Phone/tablet/2in1/TV
API 26 coverage is documented, but each real device still needs library, TLS,
cancel/close and weak-network validation. See `tests/ohos-http3-integration.md`.
CI runs host protocol regressions after the target build and verifies optional
dependencies in the final libmpv. Host mocks do not prove on-device QUIC works.

The FFmpeg patch exports `ohos_http3_extralibs` through `avformat_extralibs`,
so the installed static `libavformat.pc` carries nghttp3 to mpv's final link.
The build checks that metadata after installation and rejects all unresolved
`nghttp3_*` imports in the final ELF, not merely a shared-library dependency.
The same check can audit a library extracted from a HAP with
`bash scripts/verify-ohos-http3-elf.sh /path/to/libmpv.so` (set `NM`/`READELF`
to the SDK tools when needed). This prevents a network feature's missing static
dependency from breaking the shared native module and both player engines.

## Optional playback scheduling hints

OHOS builds export `int mpv_ohos_get_perf_tids(mpv_handle *ctx, int *out, int capacity)`.
Keep the client alive during the call. The return value counts positive thread IDs
written for this core. The companion `mpv_ohos_get_perf_slots` has the same
signature and returns the number of slots written, including zeroes. Slots 0–2
are core, optional asynchronous decoder and VO, 3–5 are demuxers and 6–15
are FFmpeg software frame workers. Synchronous decoding runs on the core.
This does not enable decoder queues or change FFmpeg thread counts. External
codec libraries and slice workers are outside the frame pool. Take a fresh
snapshot per request. IDs can disappear during playback.

Observe `ohos-video-ready` after re-enabling video when audio continued playing.
It follows the synchronized frame submission even without a playback restart.
Run `python3 scripts/verify-mpv-perfhint.py path/to/patched/mpv` for host checks.

The app resolves this extension dynamically. Older libraries still allow scene
hints without thread IDs. The wrapper resolves FAST Kit at runtime and handles
foreground state, cooldowns and termination. libmpv itself has no FAST dependency.
Verify the export in the final ARM64 library and compare first-frame and seek
latencies with hints enabled and disabled on a physical device.

## Default optional audio workgroup

The `ohaudio` PCM output automatically probes all seven API 20 audio-workgroup
symbols in the already-used `libohaudio.so`. Both ordinary PCM copying and
AudioSuite rendering share the same per-callback scheduling scope. No UI or mpv
option, new processing thread, extra audio queue, or mandatory new symbol is
added. Unsupported systems and operation failures keep the original output.

Groups are created outside callbacks. The actual callback thread registers once
(again only if its kernel thread ID changes); successful Start calls are paired
with Stop. Scheduling timestamps use system-clock epoch milliseconds, separate
from mpv's A/V-sync clock. The requested output duration gives a conservative
budget with a 10%/minimum-1ms handoff margin, capped at 100ms; sub-2ms requests
skip workgroup hints. This is an estimate, not a measured hardware deadline.

An off-callback log distinguishes `ready` from `Audio workgroup active (PCM).`
or `Audio workgroup active (AudioSuite).` Runtime failure is reported once and
disables further scheduling calls for that AO. Teardown releases the renderer
before workgroup members/group/library; unconfirmed teardown pins optional
resources instead of unloading live code. Existing buffering, music route
policy, AudioSuite optional loading and A/V timing remain unchanged.

Host fault-injection/concurrency tests run during patch verification; final ELF
verification rejects mandatory workgroup imports. See
[workgroup acceptance and limitations](tests/ohaudio-workgroup-integration.md).
Passing these tests does not demonstrate lower device underruns or power use.
Native Vivid, compressed E-AC3, USB-exclusive and system AVPlayer outputs are
separate paths and are not changed by this integration.

## Audio Vivid speed policy

The dedicated OHAudio Vivid output retains PCM/metadata frame pairing. Playback
speed is delegated to the system renderer (0.25–4x), not mpv tempo/resampling
filters. A rate is accepted only when the setter and readback agree. Rejection
keeps the old rate and native Vivid; there is no automatic PCM downgrade.
Readiness failures and device rejection are reported to the caller. Device
acceptance is still required; API availability alone does not prove Vivid speed
support. See `tests/audio-native-integration.md` for verification scope.

## OHCodec Surface output

The `patches/mpv/support-ohcodec-surface-osd.patch` patch adds the
`ohcodec-osd` video output:

- decoded OHCodec frames are presented directly to the Surface passed through
  `--wid`;
- mpv/libass subtitles and OSD are rendered into a second transparent BGRA
  Surface;
- the embedding library supplies or replaces that second Surface with
  `ohos_osd_set_global_surface(surface_id, width, height)`;
- the OSD Surface may be supplied before or after `mpv_initialize()`.

The two ArkUI surfaces must have the same on-screen bounds, with the transparent
OSD XComponent above the video XComponent. The application remains responsible
for making the upper XComponent transparent.

The existing `gpu-next` OHCodec OpenGL/Vulkan path remains available as buffer
mode. `ohcodec-osd` is the direct Surface mode: it avoids a video-frame copy,
but mpv GPU shaders such as Anime4K do not run on the direct video plane.
Subtitles and normal mpv OSD remain available through the separate OSD plane.

The OHCodec buffer path treats NativeImage as a single mutable external image.
It therefore disables temporal frame mixing and requests one decoder frame at
a time. This keeps the zero-copy path short and prevents playback-speed changes
from exhausting the decoder output pool. Spatial GPU shaders remain available;
software-decoded video is unaffected and may still use temporal interpolation.

Both OHCodec Surface paths identify hardware-frame depth from the decoder's
actual `video_graphic_pixel_format` before consulting other hints. Explicit
NV12/NV21 allocations remain 8-bit even when the input is AVC High 10; P010
allocations remain 10-bit even if the generic `pixel_format` reports NV12.
Older codecs that omit allocation information use an explicit 8/10-bit output
hint first, then retain the existing input-profile compatibility fallback.
Unsupported graphic formats are reported as errors instead of being labelled
NV12/P010. `[OHCodecFormat]` logs identify the selected format and its source.
This does not force AVC High 10 to software decoding or change color metadata.

`scripts/verify-ohcodec-output-format.sh` compiles the patched format-selection
and stream-change functions with mocked codec APIs, covering conflicting
metadata and 8/10-bit output changes. Set `FFMPEG_SOURCE` to test another patched
source tree. These host checks do not replace playback tests on a device.

## System video super resolution

SDR-to-HDR takes priority over super resolution. When `ohos-sdr-to-hdr` is
`pq` or `hlg`, VPE is bypassed even if `ohos-super-resolution=yes`. Changing
SDR-to-HDR recreates the video output so an existing VPE chain is removed;
turning it off allows the requested super resolution setting to apply again.

`--ohos-super-resolution=yes` enables VPE detail enhancement at fixed HIGH
quality. The default is `no`. There are no selectable quality levels. The same
option covers direct OHCodec Surface output, GPU hardware decoding, and software
decoding, including both OpenGL and Vulkan GPU contexts. GPU processing enhances
the rendered output; direct decoding feeds the VPE input Surface before display.
Direct-mode subtitles remain on their separate OSD Surface.

Direct-mode VPE buffers are prepared on the VO thread after codec headers are
available and before opening OHCodec. Their dimensions retain the unrotated
source display aspect ratio, including sample aspect ratio, for that decoder.
Remembered 4:3/stretch modes and later window resizes only change the final
Surface fit/stretch operation. Switching to another source geometry retires
the old output producer and uses a new device; retained old frames cannot
render into the new generation. VPE initialization failure keeps ordinary
Surface hardware decoding available.

Changing the option recreates the video output and decoder through mpv's normal
VO update path, restoring the current playback position. The VPE input remains
alive until its producer is released. Unsupported initialization uses normal
output; asynchronous processing errors switch the live option off and rebuild
normal output. Logs use the `[SuperResolution]` prefix. Device support and visual
quality require on-device testing; VPE is not guaranteed to match AVPlayer's SR.

VPE output callbacks enqueue buffer tokens for an application-owned worker;
they never call back into VPE rendering. Once frame submission begins, missing
the first output for three seconds requests normal output and wakes the VO.
This guard does not count file loading time or require performance statistics.
Successful buffer submission is logged once; it does not prove physical display.

`scripts/verify-vpe-adapter.sh` exercises initialization failures, fixed HIGH
quality, output callbacks, resize, fallback, and failed vendor destruction.
`scripts/verify-ohcodec-surface-aspect.py` host-tests the production decoder
preparation, aspect geometry, generation ownership, and resize path. See
`tests/ohcodec-surface-aspect.md` for the device acceptance scenarios.
`verify.sh` requires the final binary to include the option and VPE dependency.

## Runtime performance diagnostics

The performance patches add debug-level `[Perf]` records for packet/frame calls,
OHCodec queue waits and policy changes, direct Surface submission and OSD work,
and OHAudio hardware-clock queries/underflows. Request `debug` through
`mpv_request_log_messages()` to enable them and `info` to disable them without
rebuilding or restarting the core. FFmpeg instrumentation follows the decoder's
runtime log level via `avcodec_ohcodec_set_diagnostics()`; no audio callback logs
or per-callback timing counters are introduced. `verify.sh` checks the markers
in the built library.

The SweetVideo bridge adds 250ms property summaries and a hidden `mpvDiagnostics`
boolean Want parameter, with separate bounded frame-log and ordinary-log budgets.
New instrumentation requires one updated core build; subsequent toggles are
runtime-only. API call timings measure host-side work and waiting, not physical
screen presentation or hardware execution time. Missing/limited log records
must not be interpreted as dropped video frames.

## Automatic OHCodec playback policy

Both OHCodec output paths automatically pass the source frame rate to the
decoder and request decoder-side variable refresh rate support. Playback-speed
changes are forwarded internally to OHCodec: on systems exposing the API 26
smart-fluency keys, Configure first requests ADAPTIVE (and a valid 1x speed) to
prepare hardware motion-vector output. Before submitting packets, normal/slow
playback restores FULL; speeds above 1x use ADAPTIVE. Preroll and timestamp
repair always preserve full frames. Only a parameter/format rejection triggers
an initialization retry without smart-fluency keys: first Reset the same decoder,
and recreate it once only if Reset fails. A failed baseline retry or memory,
service/state error is handled as a decoder error, not a feature-support verdict.
VRR is independent: Configure contains no VRR key; the first decoder-thread
policy update after Start sends the requested VRR state via SetParameter.

The internal `ohos-vrr` boolean (default yes) lets an embedding application
disable decoder VRR analysis when a visible, non-empty danmaku overlay is
enabled, and restore it when the overlay is disabled/hidden. It is set before
decoder creation and updated on the decoder thread without a seek or restart.
SweetVideo follows its existing danmaku state; no additional UI setting or
N-API symbol is required. Older libmpv builds without this hook keep playing.

Policy results are emitted automatically with the `[OHCodecPolicy]` prefix at
warning level so hosts using the default mpv warning log level can diagnose the
feature without a user-facing setting. A successful decoder request reports
`vrr=requested ... set-parameter=0` with `mode=direct-surface` or `mode=gpu-buffer`;
smart fluency reports `smart-fluency=adaptive ... set-parameter=ok` and reports
`smart-fluency=full` when playback returns to 1x. `smart-fluency=prepared` means
MV output was requested at initialization, not proof the hardware supplies MV.
Dynamic VRR logs report `requested`/`disabled` and the platform result, never
claim that the display rate changed. Parameter rejection stops updates only for
the corresponding enhancement: smart fluency requests FULL, and a rejected VRR
enable makes one best-effort off request. Neither resets nor recreates a running
decoder. If FULL cannot be restored, or an API returns a memory/service/state
error, the existing decode error path is used instead of assuming normal frames.
A failed FULL restoration blocks further frame output until context recreation;
it does not run an unbounded parameter-retry loop. VRR initialization/re-enable
also preserves the existing preroll decode-rate floor.
A rejected VRR off keeps the last known applied state in the log; it is never
reported as successfully disabled. Current official VRR documentation only
guarantees hardware-decoded direct presentation. Retaining a request in the GPU
buffer path does not establish that final display presentation benefits from it.

When video is re-enabled after audio-only playback, preroll demand now follows
the player's moving audio synchronization phase through first-frame submission,
rather than ending at the first decoded picture. The cross-thread flag uses a
short cache lock and wakes the decoder filter without waiting for hardware.
It changes only decode demand; reference-frame dependencies, timestamps and
playback speed remain intact. Long-GOP recovery still depends on decoder speed.
`scripts/verify-mpv-playback-sync.py` tests the patched mpv functions and lifecycle
call sites; device acceptance is described in `tests/ohcodec-decode-hints.md`.

See Huawei's [smart fluency guide](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/video-smart-fluency-decoding)
and [VRR guide](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/video-variable-refreshrate).

The API 26 SDK declarations and official `OH_FrameRetentionMode` values are
used at compile time, while optional metadata-key symbols are resolved with
`dlsym` and are never hard-linked. Older HarmonyOS releases therefore keep the
normal playback path without requiring an application target-SDK change or
user-facing settings.

The build also adds:

- AVS+ / AVS1-P16 software decoding through FFmpeg's `cavs` decoder
- DVD navigation and CSS support (`libdvdnav`, `libdvdread`, `libdvdcss`)
- Blu-ray support (`libbluray`)
- archive/ISO9660 support (`libarchive`)
- an ISO9660 file lookup fallback when a DVD image has unreadable UDF metadata
- a fix for calculating the combined size of split VOB/AOB title files

The optical-media dependencies are linked statically into `libmpv.so`.
Enabling libdvdnav and libdvdcss changes the resulting combined work to GPL.

AVS+ support is based on the public
[`ffmpeg_cavs_dra`](https://github.com/maliwen2015/ffmpeg_cavs_dra)
implementation pinned in `download/deps-version.sh`. The build imports only
its `libcavs` video decoder files into FFmpeg 9.1; the DRA audio decoder is
not included. mpv selects the resulting `cavs` decoder automatically for CAVS
streams, including AVS1-P16 broadcast TS files, with no player-side option.

The OSD plane uses mpv's libass/OSD bitmap pipeline.

`libdvdcss` is included for CSS-encrypted DVDs. Blu-ray navigation is included,
but BD-J, `libaacs` and `libbdplus` are not; encrypted Blu-ray images therefore
still require an external decryption solution.

OHAudio translates the hardware CLOCK_MONOTONIC timestamp into mpv's timebase
before calculating queued audio. A coherent atomic snapshot lets the audio
callback read clock updates without waiting for the background query thread.
Audio callbacks have no performance timing counters or periodic statistics;
clock availability and AudioSuite errors are reported on state changes by the
background thread. The patch stage tests timestamp conversion, stale samples,
stream epochs, and concurrent snapshot publication on the build host.
After start/seek, a hardware sample that still reports zero played frames is
treated as stationary. Its cached timestamp must not be extrapolated into
fictional playback progress, followed by a video wait when the hardware clock
starts advancing. Normal interpolation resumes at the first positive frame
position. The `audio-clock` diagnostic includes `zeroHold` for this state, and
the patch stage tests stale zero samples and normal advancing samples.

OHAudio PCM playback tracks each queued audio frame's actual speed and timestamp.
Both the playback clock and video scheduling use this timeline when a speed
change leaves old- and new-speed audio in the output queue. This avoids clock
jumps on acceleration and restoration without flushing buffered audio. Missing
timestamps and unavailable history retain mpv's existing timing fallback. The
patch stage runs regression tests for both speed-change directions, rapid
switching, timestamp gaps, and bounded history.

Runtime debug diagnostics include `[Perf] audio-timeline` every 250 ms. OHCodec
queue/policy diagnostics use FFmpeg's verbose level, which maps to mpv debug,
so the existing hidden diagnostics switch also enables these records.

Decoder throughput now stays high until queued faster audio has drained when
speed is restored. Video sync projections and frame durations also follow the
queued timeline, avoiding false frame-drop requests during transitions.
OHCodec starts background font preparation for the built-in OSD and first
external ASS overlay. Video does not wait for these font scans. Until fonts
are ready, text overlays are deferred and incoming overlay content is retained;
size queries use provisional metrics. The worker uses a private OSD/config
snapshot, then transfers independently owned renderers under a short lock.
OSD destruction joins the worker before releasing its global context.
Additional external overlays retain their normal on-demand setup.
Debug records `osd-font-async`, `osd-font-preload async-ready`, `font-setup`,
and `osd-font-reuse` distinguish preparation from display. The patch stage
tests that a blocked font provider does not block startup or the playback OSD
lock, and checks renderer ownership with and without a pending overlay.

## Experimental E-AC3 passthrough

The optional `ohaudio-eac3` backend is disabled by default. Applications must
set `ohaudio-eac3-enabled=yes` before requesting `audio-spdif=eac3`. Only complete
48 kHz E-AC3 access units are accepted; the active route must report bitstream
support. Missing capability APIs, initialization errors, route changes and
transport errors fall back to PCM. Capability functions are resolved dynamically
from `libohaudio.so`; no additional system library dependency is introduced.
FFmpeg's `spdif` muxer is enabled for this path. Ordinary OHAudio rejects
compressed formats instead of treating them as PCM.

This is an unverified experimental transport, not a device compatibility claim.
Its raw E-AC3 callback framing and timestamp assumptions still require vendor or
device confirmation. See [scope, assumptions and device checks](tests/audio-passthrough-integration.md).
The patch stage runs `scripts/verify-ohaudio-eac3.sh`; packet tests and local
compilation do not establish actual receiver passthrough.

## Experimental USB exclusive audio

`ao=usb-exclusive` accepts a USBManager-authorized descriptor using
`usb-exclusive-fd`. It bypasses OHAudio/system mixing and never changes system
volume. Supported UAC1/UAC2 DACs negotiate the source rate with lossless integer
PCM packing; unsupported formats stop rather than resample. `ao-volume` controls
the DAC's master Feature Unit where available.

`usb-exclusive-compatible=yes` opts PCM into mpv format negotiation (including
float-to-integer conversion and stereo downmix), DAC-width quantization and,
when the source rate is unavailable, 48/96 kHz resampling. It does not claim
bit-perfect output. The default remains strict; DoP/native DSD never enter this
conversion path. Applications can use software `volume` in compatible PCM mode
when `ao-volume` is unavailable. Do not digitally scale opaque DSD frames.
Gain is enabled only after compatible PCM negotiation; strict PCM and DSD retain
unity gain. Pause/reset drains cancelled URBs before reuse, retrying temporary
EAGAIN/EINTR results; cancellation timeout fails the output instead of restarting
with stale transfers. Applications using USB must distinguish the platform
AudioSession idle timeout from actual focus loss, since USB bypasses AudioRenderer.
Transfer failures include source location, queue state and URB/packet errors;
the application must handle audio-output failure by reloading ordinary output
at the saved position, rather than leaving the video stopped or silent.

Local SACD ISO playback uses the backported
[FFmpeg SACD demuxer](https://github.com/FFmpeg/FFmpeg/commit/7791b7562bf4f5fd6893300a65e027998ecb8207).
It reads 2048-byte and raw 2064-byte sector images without extracting tracks.
Stereo is preferred when both stereo and multi-channel mixes are present.
SACD tracks appear as MPV chapters for the primary mix; DST seeking requires
a valid access list. Network images and physical discs are outside the app's
SACD integration.
The host-side FATE smoke test is documented in `tests/sacd-image.py`.

`audio-spdif=dop` plus `usb-exclusive-dsd-mode=dop` preserves raw DSD, DST and
DSD WavPack as DoP; the DAC must explicitly support DoP. The legacy
`usb-exclusive-dop=yes` option remains compatible. `audio-spdif=native-dsd` plus
`usb-exclusive-dsd-mode=native` enables experimental native U32 DSD for known
USB device IDs/alternate settings (including the listed XMOS devices and known
Amanero firmware revisions). Unknown devices/revisions are rejected. This does
not implement every vendor-specific mode switch or U8/U16 native transport.
DST/WavPack retain their compatibility decoders on FFmpeg 9.1. The opt-in
`dsd_raw` option preserves the existing byte layout for USB output. Normal
playback uses the existing PCM conversion. Compressed DSD is unpacked
losslessly before DoP/native framing, without a DSD-to-PCM step. PCM WavPack remains PCM.
The current implementation supports mono
and stereo integer PCM, direct UAC2 clocks and explicit asynchronous feedback;
float decoded audio requires compatible mode; implicit feedback and complex
clock topologies are rejected.

The application must probe backend options before opening USB output, disable
effects/rate conversion in strict mode, retain its authorized descriptor during playback, and
keep normal AVSession/background playback management. No additional system
shared-library dependency is introduced. USBManager availability does not imply
usbfs transfer permission on every commercial device.

See [USB acceptance tests and limitations](tests/usb-audio-integration.md).
The patch stage runs host-only DST/WavPack byte-exact decoder tests in a separate
temporary build; target build caches and dependency versions are not changed.
Protocol tests and cross-compilation do not establish bit-perfect device playback
or screen-off reliability; both require real DAC testing.

## Default GPU optimizations

`zz-maleoon-artcnn-workgroup.patch` detects Maleoon from the actual GLES renderer
or Vulkan device name. Opted-in ArtCNN assets use 8x8 (64-thread) workgroups on
supported devices, retaining the output-block/invocation ratio, shared barriers,
coefficients and original FP16-extension/FP32 fallback. Unmarked custom shaders
and non-Maleoon devices retain their original metadata. Assets opt in with an
ordinary `// @sweetvideo-maleoon-artcnn-8x8` GLSL comment in each compute body;
older libraries accept the assets unchanged, but do not apply the optimization.
No new platform library or UI setting is introduced. The patch stage runs a
host-only policy/output-coverage test; this does not establish faster device
rendering or pixel-equivalent GPU output.

The matching SweetVideo native wrapper enables the existing gpu-next disk cache
in the application's private cache directory, applies a validated shader list in
one property update and skips unchanged lists. Its danmaku renderer uploads one
vertex batch per frame, packs bounded atlases with extruded gutters, and merges
adjacent draws only (preserving transparent sprite order). See
[GPU acceptance and audit](tests/maleoon-gpu-acceptance.md) before making
performance claims. Native wrapper/application changes live in SweetVideo and
its libmpvnative submodule, not in this build repository.

GLES 3 software video uploads reuse a bounded pixel-unpack buffer pool (six
slots, at most 64 MiB per context). This keeps decoder reference frames in
cached CPU memory, preserves YUV bytes, and allows source frames to be released
after staging. Busy buffers are never waited on; unsupported sizes/capabilities
and staging failures retain client-memory uploads. Vulkan and hardware external
textures retain their existing paths. This requires rebuilding `libmpv.so`.
See [software upload acceptance](tests/gles-upload-integration.md) for limits,
runtime confirmation and device performance checks. Host tests do not establish
a CPU or power reduction on real hardware.

HDR Vivid raw metadata transport is automatic for eligible Vulkan OHCodec frames;
there is no configuration switch. The original bytes follow the selected frame
and are staged before output acquire. Only neutral, single-frame, 10-bit output
is eligible; incompatible filters, LUT/ICC/color overrides, VPE and missing
metadata retain ordinary rendering. Seek/reset invalidates prior metadata.
This is not a new tone mapper. Setter success and last-flushed readback do not
prove that vendor WSI paired the correct frame or that the panel applied dynamic
mapping. See [HDR Vivid acceptance](tests/ohos-vivid-integration.md) for the
remaining device checks. This requires rebuilding `libmpv.so`.

## Build Dependencies

- git
- make
- python3
- pkg-config
- gperf
- meson

ohos sdk is automatically downloaded on Linux / WSL, but you need to manually download DevEco Studio on your mac.

## Build

Secondary subtitle positioning uses `secondary-sub-pos`. The downstream
`secondary-sub-scale` option independently scales text/ASS and bitmap secondary
subtitles without following the primary `sub-scale`. SweetVideo's independent
secondary size controls require a library rebuilt with this patch; updating
only `libmpvnative.so` is insufficient. `patch.sh` checks the source and
`verify.sh` checks that the option is included in the resulting library.

```shell
chmod +x *.sh */*.sh
./bundle.sh
```

`bundle.sh` validates the enabled mpv features, public libmpv API,
static optical-media linkage, dynamic dependencies, and SHA-256 before creating
`libmpv/arm64-build/libmpv_aarch64.zip`.
