cmake_minimum_required(VERSION 3.22)
project(nfs2_android_probe LANGUAGES CXX)

add_library(nfs2_android_probe SHARED probe.cpp x86_tiny_translator.cpp)

target_compile_features(nfs2_android_probe PRIVATE cxx_std_17)
target_compile_definitions(nfs2_android_probe PRIVATE VK_USE_PLATFORM_ANDROID_KHR)
target_compile_options(nfs2_android_probe PRIVATE
    -Wall
    -Wextra
    -Werror
)

find_library(VULKAN_LIBRARY vulkan REQUIRED)
find_library(ANDROID_LIBRARY android REQUIRED)
target_link_libraries(nfs2_android_probe PRIVATE ${VULKAN_LIBRARY} ${ANDROID_LIBRARY})
