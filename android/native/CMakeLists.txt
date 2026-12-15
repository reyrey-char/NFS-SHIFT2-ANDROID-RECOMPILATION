cmake_minimum_required(VERSION 3.22)
project(nfs2_android_probe LANGUAGES CXX)

add_library(nfs2_android_probe SHARED probe.cpp)

target_compile_features(nfs2_android_probe PRIVATE cxx_std_17)
target_compile_options(nfs2_android_probe PRIVATE
    -Wall
    -Wextra
    -Werror
)

# Keep this target deliberately small: it checks NDK compilation/linking only.
