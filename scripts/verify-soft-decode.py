"""Run the patched MPV frame-rate fallback and VP9 deblocking guard on the host."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "libmpv"
mpv = (root / "mpv/player/video.c").read_text(encoding="utf-8")
vp9 = (root / "ffmpeg/libavcodec/vp9.c").read_text(encoding="utf-8")
vd = (root / "mpv/video/decode/vd_lavc.c").read_text(encoding="utf-8")
assert vp9.count("if (vp9_filter_row(avctx, s))") == 2
assert "[Perf] decode-summary" in vd and "[Perf] decode-send monoNs=" not in vd
assert "drop == 1 && opts->framedrop == AVDISCARD_NONREF" in vd
start = mpv.index("float fps = ", mpv.index("static void check_framedrop("))
end = mpv.index("\n    }", start)
guard = vp9.index("static int vp9_filter_row(")
skip = vp9.index("static int vp9_skip_reconstruction(")
assert "if (!omit_output && !s->s.h.invisible)" in vp9
assert "ctx->framedrop_flags == 3 && !ctx->offered_skip" in vd
program = """
#include <assert.h>
#include <stdbool.h>
#include <math.h>
#define AVDISCARD_NONREF 8
#define MPCLAMP(x,a,b) fmin(fmax((x),(a)),(b))
typedef struct {int skip_loop_filter, skip_frame, hwaccel, export_side_data;} AVCodecContext;
typedef struct {struct {struct {struct {int level;} filter;
    int refreshrefmask, keyframe, invisible, intraonly;} h;} s; int pass;} VP9Context;
""" + vp9[guard:vp9.index("\n}", guard)+2] + """
""" + vp9[skip:vp9.index("\n}", skip)+2] + """
struct history {
    int num_past_frames;
    struct {double duration, approx_duration;} past_frames[8];
    double last_av_difference;
};
struct filter {float container_fps;};
struct chain {struct filter *filter;};
static int drops;
#define mp_decoder_wrapper_set_frame_drops(dec, num) (drops = (num))
static void check(struct history *mpctx, struct chain *vo_c) {
""" + mpv[start:end] + """
}
int main(void) {
    struct filter f = {0};
    struct chain c = {&f};
    struct history h = {0};
    h.last_av_difference = 0.30;
    for(int i=0;i<8;i++) h.past_frames[i].duration = i%2 ? .033 : .034;
    h.past_frames[0].approx_duration = 1.0/30;
    h.num_past_frames = 7;
    check(&h,&c); assert(drops==0);
    h.num_past_frames = 8;
    check(&h,&c); assert(drops==8);
    h.past_frames[5].duration = .05;
    check(&h,&c); assert(drops==0);
    f.container_fps = 30;
    check(&h,&c); assert(drops==8);
    h.last_av_difference = -.25;
    check(&h,&c); assert(drops==0);
    AVCodecContext a = {0};
    VP9Context s = {0};
    s.s.h.filter.level = 12;
    assert(vp9_filter_row(&a,&s));
    a.skip_loop_filter = AVDISCARD_NONREF;
    assert(!vp9_filter_row(&a,&s));
    for (int i=0;i<8;i++) {
        s.s.h.refreshrefmask = 1 << i;
        assert(vp9_filter_row(&a,&s));
    }
    s.s.h.refreshrefmask = 0;
    s.s.h.invisible = 1;
    assert(vp9_filter_row(&a,&s));
    s.s.h.invisible = 0;
    s.s.h.keyframe = 1;
    assert(vp9_filter_row(&a,&s));
    s.s.h.keyframe = 0;
    s.pass = 1;
    assert(!vp9_skip_reconstruction(&a,&s));
    a.skip_frame = AVDISCARD_NONREF;
    assert(vp9_skip_reconstruction(&a,&s));
    for (int i=0;i<8;i++) {
        s.s.h.refreshrefmask = 1 << i;
        assert(!vp9_skip_reconstruction(&a,&s));
    }
    s.s.h.refreshrefmask = 0;
    s.pass = 0; assert(!vp9_skip_reconstruction(&a,&s));
    s.pass = 2; assert(!vp9_skip_reconstruction(&a,&s));
    s.pass = 1;
    s.s.h.keyframe = 1; assert(!vp9_skip_reconstruction(&a,&s)); s.s.h.keyframe = 0;
    s.s.h.invisible = 1; assert(!vp9_skip_reconstruction(&a,&s)); s.s.h.invisible = 0;
    s.s.h.intraonly = 1; assert(!vp9_skip_reconstruction(&a,&s)); s.s.h.intraonly = 0;
    a.hwaccel = 1; assert(!vp9_skip_reconstruction(&a,&s)); a.hwaccel = 0;
    a.export_side_data = 1; assert(!vp9_skip_reconstruction(&a,&s));
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp) / "catchup.c"
    source.write_text(program, encoding="utf-8")
    exe = Path(tmp) / ("catchup.exe" if os.name == "nt" else "catchup")
    cc = os.environ.get("CC", "cc")
    args = [cc] if Path(cc).is_file() else shlex.split(cc)
    subprocess.run(args + ["-std=c11", str(source), "-o", str(exe)] +
                   ([] if os.name == "nt" else ["-lm"]), check=True)
    subprocess.run([str(exe)], check=True)
print("Frame timing fallback and VP9 reference protection passed")
