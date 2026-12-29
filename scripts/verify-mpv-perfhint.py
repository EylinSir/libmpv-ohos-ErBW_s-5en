#!/usr/bin/env python3
"""Exercise the OHOS registry and actual exported getter with simulated thread IDs."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
mpv = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "libmpv/mpv"
for file, role in [("player/client.c", "CORE"), ("filters/f_decoder_wrapper.c", "VIDEO"),
                   ("video/out/vo.c", "VO"), ("demux/demux.c", "DEMUX")]:
    source = (mpv / file).read_text(encoding="utf-8")
    for state in (1, 0):
        if source.count(f", MP_PERF_{role}, {state});") != 1:
            raise SystemExit(f"Missing or duplicate {role} hook in {file}")

header = (mpv / "common/global.h").read_text(encoding="utf-8")
client = (mpv / "player/client.c").read_text(encoding="utf-8")
start = client.index("MPV_EXPORT int mpv_ohos_get_perf_tids(")
slots = client.index("MPV_EXPORT int mpv_ohos_get_perf_slots(")
getter = client[slots:client.index("\n}", start) + 2]
program = """
#define __OHOS__ 1
#define MPV_EXPORT
#define MPMIN(a,b) ((a)<(b)?(a):(b))
#define MP_ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define mp_client_get_global(ctx) (ctx)
static int current;
static int gettid(void) { return current; }
typedef struct mpv_global mpv_handle;
""" + header.replace("#include <unistd.h>", "") + getter + """
#define CHECK(x) do { if (!(x)) return __LINE__; } while (0)
int main(void) {
    mpv_handle a = {0}, b = {0};
    int tids[16] = {0};
    CHECK(!mpv_ohos_get_perf_tids(0, tids, 4));
    CHECK(!mpv_ohos_get_perf_tids(&a, 0, 4));
    for (int i = 0; i < 4; ++i) {
        current = i + 1;
        mp_perf_thread(&a, i, 1);
    }
    CHECK(mpv_ohos_get_perf_tids(&a, tids, 2) == 2 && tids[2] == 0);
    CHECK(mpv_ohos_get_perf_tids(&a, tids, 4) == 4);
    CHECK(mpv_ohos_get_perf_tids(&b, tids, 4) == 0);
    current = 99;
    mp_perf_thread(&a, MP_PERF_DEMUX, 1);
    CHECK(mpv_ohos_get_perf_slots(&a, tids, 16) == 16);
    CHECK(tids[3] == 4 && tids[4] == 99);
    CHECK(mpv_ohos_get_perf_slots(&a, tids, 3) == 3);
    CHECK(!mpv_ohos_get_perf_slots(&a, 0, 16));
    for (int i = 0; i < 4; ++i) {
        current = i + 1;
        mp_perf_thread(&a, i, 0);
    }
    CHECK(mpv_ohos_get_perf_tids(&a, tids, 4) == 1 && tids[0] == 99);
    current = 99;
    mp_perf_thread(&a, MP_PERF_DEMUX, 0);
    CHECK(!mpv_ohos_get_perf_tids(&a, tids, 4));
    current = 5;
    mp_perf_thread(&a, MP_PERF_VIDEO, 1);
    current = 6;
    mp_perf_thread(&a, MP_PERF_VIDEO, 1);
    current = 5;
    mp_perf_thread(&a, MP_PERF_VIDEO, 0);
    CHECK(mpv_ohos_get_perf_tids(&a, tids, 16) == 1 && tids[0] == 6);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "registry.c"
    src.write_text(program, encoding="utf-8")
    exe = Path(tmp) / ("registry.exe" if os.name == "nt" else "registry")
    compiler = os.environ.get("CC", "cc")
    command = [compiler] if Path(compiler).is_file() else shlex.split(compiler)
    subprocess.run(command + ["-std=c11", "-O2", str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print("PerfHint registry hooks, capacity, core isolation, replacement and shutdown passed")
