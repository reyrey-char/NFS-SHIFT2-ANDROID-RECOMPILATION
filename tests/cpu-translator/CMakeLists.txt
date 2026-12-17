cmake_minimum_required(VERSION 3.22)
project(nfs2_x86_tiny_translator_tests LANGUAGES CXX)

enable_testing()

add_executable(x86_tiny_translator_tests
    test_x86_tiny_translator.cpp
    ../../android/native/x86_tiny_translator.cpp
)
target_include_directories(x86_tiny_translator_tests PRIVATE ../../android/native)
target_compile_features(x86_tiny_translator_tests PRIVATE cxx_std_17)
target_compile_options(x86_tiny_translator_tests PRIVATE -Wall -Wextra -Werror)
add_test(NAME x86_tiny_translator_tests COMMAND x86_tiny_translator_tests)
