cmake_minimum_required(VERSION 3.20)
project(dd_native_diagnostic LANGUAGES C CXX)

include(CTest)
set(MICROPYTHON_EMBED_DIR "${CMAKE_CURRENT_SOURCE_DIR}/out/generated/micropython_embed"
    CACHE PATH "Generated MicroPython embed package")
set(MICROPYTHON_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/out/vendor/micropython"
    CACHE PATH "Pinned MicroPython source")
if(NOT EXISTS "${MICROPYTHON_EMBED_DIR}/genhdr/qstrdefs.generated.h")
    message(FATAL_ERROR "Generate the pinned MicroPython embed package first; see README.md")
endif()

file(GLOB MP_CORE CONFIGURE_DEPENDS "${MICROPYTHON_EMBED_DIR}/py/*.c")
add_library(dd_vm STATIC
    ${MP_CORE}
    "${MICROPYTHON_EMBED_DIR}/shared/runtime/gchelper_generic.c"
    "${MICROPYTHON_SOURCE}/extmod/modre.c"
    "${MICROPYTHON_SOURCE}/extmod/modrandom.c"
    "${MICROPYTHON_SOURCE}/extmod/modjson.c"
    runtime/dd_vm.c
    runtime/dd_platform.c
    runtime/dd_source_fs.c)
if(NOT ANDROID)
    target_sources(dd_vm PRIVATE "${MICROPYTHON_EMBED_DIR}/port/mphalport.c")
endif()
set_target_properties(dd_vm PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_include_directories(dd_vm PUBLIC runtime PRIVATE
    "${MICROPYTHON_EMBED_DIR}" "${MICROPYTHON_EMBED_DIR}/port" "${MICROPYTHON_SOURCE}")
if(WIN32)
    target_include_directories(dd_vm PRIVATE runtime/win_compat)
    target_compile_definitions(dd_vm PRIVATE _CRT_SECURE_NO_WARNINGS)
    target_link_libraries(dd_vm PUBLIC bcrypt)
endif()

if(ANDROID)
    add_library(dd_native_android SHARED platform/android/jni/diagnostic.cpp
        platform/android/jni/output.c)
    target_link_libraries(dd_native_android PRIVATE dd_vm m)
endif()
target_compile_features(dd_vm PRIVATE c_std_99)

if(WIN32)
    add_executable(dd-native-diagnostic platform/windows/main.cpp)
    target_link_libraries(dd-native-diagnostic PRIVATE dd_vm)
    add_test(NAME vm_lifecycle COMMAND dd-native-diagnostic "${CMAKE_CURRENT_SOURCE_DIR}")
    set_tests_properties(vm_lifecycle PROPERTIES TIMEOUT 20)
    add_test(NAME missing_module COMMAND dd-native-diagnostic "${CMAKE_CURRENT_SOURCE_DIR}"
        "import _dd_missing_required_module")
    set_tests_properties(missing_module PROPERTIES WILL_FAIL TRUE TIMEOUT 20)
    add_test(NAME vm_memory_error COMMAND dd-native-diagnostic "${CMAKE_CURRENT_SOURCE_DIR}" --oom)
    set_tests_properties(vm_memory_error PROPERTIES TIMEOUT 20)
endif()
