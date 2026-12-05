#!/bin/bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.."; pwd)
MPV_SOURCE=${MPV_SOURCE:-$ROOT/libmpv/mpv}
FFMPEG_SOURCE=${FFMPEG_SOURCE:-$ROOT/libmpv/ffmpeg}
grep -Fq 'char *bluray_network_root;' "$MPV_SOURCE/options/options.h"
grep -Fq '"network-root", OPT_STRING(bluray_network_root)' "$MPV_SOURCE/stream/stream_bluray.c"
grep -Fq 'char *network_disc_image;' "$MPV_SOURCE/options/options.h"
grep -Fq '"network-disc-image", OPT_STRING(network_disc_image)' "$MPV_SOURCE/options/options.c"
grep -Fq 'bd_network_open_image(bd, s, opts->network_disc_image)' "$MPV_SOURCE/stream/stream_bluray.c"
grep -Fq 'dvdnav_open_stream2(dest, disc, &image_logger, &dvd_image_callbacks)' "$MPV_SOURCE/stream/stream_dvdnav.c"
grep -Fq 'return dvdnav_open2(dest, priv, &logger_cb, path);' "$MPV_SOURCE/stream/stream_dvdnav.c"
grep -Fq 'DVDOpenStreamAudio(disc, &image_logger, &dvd_image_callbacks)' "$MPV_SOURCE/stream/stream_dvda.c"
grep -Fq 'DVDOpenAudio(priv, &logger_cb, path)' "$MPV_SOURCE/stream/stream_dvda.c"
grep -Fq 'demuxer->filetype = "dvd";' "$MPV_SOURCE/demux/demux_disc.c"
grep -Fq 'bd_network_open(bd, s, device_tmp, network_root)' "$MPV_SOURCE/stream/stream_bluray.c"
grep -Fq ': bd_open_disc(bd, device_tmp, keyfile);' "$MPV_SOURCE/stream/stream_bluray.c"
source="$MPV_SOURCE/stream/bluray_network.h"
grep -Fq 'bd_open_files(bd, ctx, bd_network_open_dir, bd_network_open_file)' "$source"
grep -Fq 'bd_open_stream(bd, disc, bd_image_read_blocks)' "$source"
grep -Fq 'mp_cancel_test(ctx->parent->cancel)' "$source"
grep -Fq '"max_redirects", "0"' "$source"
grep -Fq '"protocol_whitelist", "http,https,tcp,tls"' "$source"
grep -Fq 'AVIO_SEEKABLE_NORMAL' "$source"
reader="$MPV_SOURCE/stream/network_disc.h"
grep -Fq 'avio_seek(disc->input, offset, SEEK_SET)' "$reader"
grep -Fq 'mp_cancel_test(disc->parent->cancel)' "$reader"
grep -Fq '"http_proxy", ""' "$reader"
grep -Fq '"max_redirects", "0"' "$reader"
grep -Fq '"protocol_whitelist", "http,tcp"' "$reader"
grep -Fq '"max_redirects"' "$FFMPEG_SOURCE/libavformat/http.c"
echo 'Network Blu-ray, DVD-Video and DVD-Audio source checks passed'
