cmake_minimum_required(VERSION 3.22)
project(nfs2_android_probe LANGUAGES CXX)

add_library(nfs2_android_probe SHARED probe.cpp x86_tiny_translator.cpp xmem_jni.cpp)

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

option(NFS2_ENABLE_GO_XMEM_DECODER "Link the Go XMem decoder C-shared library" OFF)
if(NFS2_ENABLE_GO_XMEM_DECODER)
    set(GO_XMEM_LIBRARY "${CMAKE_CURRENT_SOURCE_DIR}/../../app/src/main/jniLibs/arm64-v8a/libxmemlzx.so")
    if(NOT EXISTS "${GO_XMEM_LIBRARY}")
        message(FATAL_ERROR "Go XMem decoder not found at ${GO_XMEM_LIBRARY}; run scripts/build_android_xmem_decoder.sh first")
    endif()
    add_library(xmemlzx SHARED IMPORTED GLOBAL)
    set_target_properties(xmemlzx PROPERTIES IMPORTED_LOCATION "${GO_XMEM_LIBRARY}")
    target_compile_definitions(nfs2_android_probe PRIVATE NFS2_HAS_GO_XMEM_DECODER=1)
    target_link_libraries(nfs2_android_probe PRIVATE xmemlzx)
endif()
