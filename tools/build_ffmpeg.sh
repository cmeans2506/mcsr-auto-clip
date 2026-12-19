#!/usr/bin/env bash
# Run from a clean FFmpeg 8.0.1 source tree in Git Bash with LLVM-MinGW and make on PATH.
# Keep the three decoders for timestamp and keyframe detection when stream-copying MKV.
set -eu
bash ./configure \
    --disable-autodetect \
    --disable-everything \
    --disable-doc \
    --disable-debug \
    --disable-network \
    --disable-avdevice \
    --disable-ffplay \
    --enable-shared \
    --disable-static \
    --enable-small \
    --arch=x86_64 \
    --target-os=mingw32 \
    --cc=clang \
    --cxx=clang++ \
    --ar=llvm-ar \
    --nm=llvm-nm \
    --ranlib=llvm-ranlib \
    --strip=llvm-strip \
    --disable-swscale \
    --disable-swresample \
    --enable-decoder=h264,hevc,aac \
    --enable-protocol=file \
    --enable-demuxer=mov,matroska,flv,mpegts,concat \
    --enable-muxer=mp4,mov,matroska,flv,mpegts,webm \
    --enable-parser=h264,hevc,av1,vp9,aac,opus,mpegaudio,flac,ac3 \
    --enable-bsf=aac_adtstoasc,h264_mp4toannexb,hevc_mp4toannexb,extract_extradata,av1_frame_merge
make -j"${JOBS:-8}"
